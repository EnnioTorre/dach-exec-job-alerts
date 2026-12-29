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


def _number(value: object, label: str, path: str) -> None:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or isinstance(value, float) and not math.isfinite(value)):
        raise ValueError(f"{path}: {label} must be a finite number (not boolean)")


def _score(value: object, label: str, path: str) -> None:
    _number(value, label, path)
    if not 1 <= value <= 5:
        raise ValueError(f"{path}: {label} must be within [1, 5]")


def _validate_distance(distance: dict, path: str) -> None:
    tiers = distance["tiers"]
    if not tiers:
        raise ValueError(f"{path}: distance.tiers must contain at least one tier")
    previous_limit, previous_score = 0, 5
    for index, tier in enumerate(tiers):
        label = f"distance.tiers[{index}]"
        limit, score = tier["max_km"], tier["score"]
        _number(limit, f"{label}.max_km", path)
        _score(score, f"{label}.score", path)
        if limit <= previous_limit:
            raise ValueError(f"{path}: {label}.max_km must be positive and strictly increasing")
        if score > previous_score:
            raise ValueError(f"{path}: {label}.score must not increase with distance")
        previous_limit, previous_score = limit, score
    for key in ("beyond", "unknown"):
        _score(distance[key], f"distance.{key}", path)
    if distance["beyond"] > previous_score:
        raise ValueError(f"{path}: distance.beyond must be <= distance.tiers[{len(tiers) - 1}].score")


def _validate_language_role(cfg: dict, path: str) -> None:
    for section in ("language", "role_fit"):
        for key, value in cfg[section].items():
            _score(value, f"{section}.{key}", path)
    roles = cfg["role_fit"]
    for key, value in roles.items():
        if roles["excluded"] > value:
            raise ValueError(f"{path}: role_fit.excluded must be <= role_fit.{key}")
    for leader in ("it_leadership", "engineering_leadership"):
        for contributor in ("it_ic", "engineering_ic"):
            if roles[leader] <= roles[contributor]:
                raise ValueError(f"{path}: role_fit.{leader} must be > role_fit.{contributor}")


def load_scoring_config(path: str = SCORING_CONFIG_PATH) -> dict:
    """Load the complete scoring contract; invalid values raise path-prefixed errors."""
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
    _validate_distance(cfg["distance"], path)
    _validate_language_role(cfg, path)
    return cfg


SCORING_CONFIG = load_scoring_config()
