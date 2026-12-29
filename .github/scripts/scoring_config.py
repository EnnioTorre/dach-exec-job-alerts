"""Preparatory scoring config loader; production scoring is not wired yet."""

import json
import math
import os
from decimal import Decimal

SCORING_CONFIG_PATH = os.getenv(
    "SCORING_CONFIG", os.path.join(os.path.dirname(__file__), "..", "config", "scoring.json")
)
_SECTION_KEYS = {
    "weights": {"location", "language", "it_relevance"},
    "distance": {"tiers", "beyond", "unknown"},
    "language": {"en", "de", "other"},
    "role_fit": {"it_leadership", "engineering_leadership", "it_ic", "engineering_ic",
                 "management_only", "no_signal", "excluded"},
}


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _keys(value: object, expected: set[str], label: str, path: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{path}: {label} must be a JSON object")
    missing, unexpected = sorted(expected - value.keys()), sorted(value.keys() - expected)
    if missing or unexpected:
        raise ValueError(f"{path}: {label}: missing keys {missing}; unexpected keys {unexpected}")


def load_scoring_config(path: str = SCORING_CONFIG_PATH) -> dict:
    """Validate section structure and weights; sub-score policies follow in S2/S3."""
    try:
        with open(path, encoding="utf-8") as stream:
            cfg = json.load(stream, object_pairs_hook=_unique_object)
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: cannot load scoring config: {exc}") from exc
    _keys(cfg, set(_SECTION_KEYS), "config", path)
    for section, keys in _SECTION_KEYS.items():
        _keys(cfg[section], keys, section, path)
    tiers = cfg["distance"]["tiers"]
    if not isinstance(tiers, list):
        raise ValueError(f"{path}: distance.tiers must be a list")
    for index, tier in enumerate(tiers):
        _keys(tier, {"max_km", "score"}, f"distance.tiers[{index}]", path)
    for key, value in cfg["weights"].items():
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or value < 0 or isinstance(value, float) and not math.isfinite(value)):
            raise ValueError(f"{path}: weights.{key} must be a finite non-negative number")
    total = sum(Decimal(str(value)) for value in cfg["weights"].values())
    if abs(total - Decimal("1")) > Decimal("0.001"):
        raise ValueError(f"{path}: weights total {total:.6g}; must be 1.00 +/- 0.001")
    return cfg


SCORING_CONFIG = load_scoring_config()
