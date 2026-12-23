"""
Score-and-pool stage: keep only the scraped rows that pass the role gate
(``rank_jobs.is_relevant`` or ``is_relevant_relaxed``), score them with the
shared deterministic scorer, then build a bounded candidate pool that guarantees each
under-represented family (linkedin / google) a minimum share drawn from its own
top-scored rows, filling the remainder strictly by global score.

Reads  /tmp/jobs/jobs_raw.json   (all deduped rows — the scrape cap was removed)
Writes /tmp/jobs/jobs_pool.json  (scored, pooled rows + pool-contribution counts)

The pool replaces the old order-based ``all_jobs[:200]`` cut (which dropped
LinkedIn/Google rows by source order before they were ever scored) with a
merit-based selection that never alters a row's score. See ADR-0003.

The role gate runs first so rows rank would drop anyway cannot take pool seats
from relevant leadership roles (F2). AI pre-rank never changes the fields the
gate reads and its verdicts can only reject, so the gate loses no valid row.

Fail-loud (ADR-0002): a Nominatim outage during scoring raises
``GeocodeUnavailable``; the run fails rather than shipping a poisoned pool. The
geocode cache is persisted first (``finally``) so a retry reuses resolved coords.
"""

import json
import os
from collections import Counter, defaultdict

from job_identity import deduplicate_jobs
from rank_jobs import is_relevant, is_relevant_relaxed
from scoring import (
    GeocodeUnavailable,
    _load_geocode_cache,
    _save_geocode_cache,
    score_job,
)
from scrape_jobs import _count_by, _source_family

# Coarse families the pool reasons about. ``board`` (karriere.at, StepStone,
# Arbeitnow, jobs.ch, …) is never starved, so only linkedin/google get a
# guaranteed minimum; board fills purely on merit.
_MIN_FAMILIES = ("linkedin", "google")
_GOOGLE_SOURCE_PREFIXES = ("google_", "bing_", "ddg_", "ecosia_")

_INPUT_PATH = "/tmp/jobs/jobs_raw.json"
_OUTPUT_PATH = "/tmp/jobs/jobs_pool.json"


def _pool_family(job: dict) -> str:
    """Coarse pool family: ``google`` (search-proxy source), ``linkedin``
    (destination host), else ``board``. Google must be detected from the
    source_name prefix first, because a google_proxy row resolves to its real
    job host (e.g. stepstone) in ``_source_family``."""
    name = (job.get("source_name") or "").lower()
    if name.startswith(_GOOGLE_SOURCE_PREFIXES):
        return "google"
    if _source_family(job) == "linkedin":
        return "linkedin"
    return "board"


def _target_size() -> int:
    raw = os.getenv("POOL_TARGET_SIZE") or "200"
    try:
        return max(0, int(raw))
    except ValueError:
        return 200


def _family_min() -> int:
    raw = os.getenv("POOL_FAMILY_MIN") or "20"
    try:
        return max(0, int(raw))
    except ValueError:
        return 20


def _score(row: dict) -> float:
    s = row.get("score")
    return float(s) if isinstance(s, (int, float)) else 0.0


def _gate_verdict(job: dict) -> str:
    """``"strict"``, ``"relaxed"`` (relaxed-only), ``""`` (fails) or
    ``"malformed"`` (a non-string field made a check raise; never aborts)."""
    try:
        if is_relevant(job):
            return "strict"
        return "relaxed" if is_relevant_relaxed(job) else ""
    except (AttributeError, TypeError):
        return "malformed"


def _role_gate(jobs: list[dict]) -> tuple[list[dict], set[int], dict[str, int]]:
    """Keep rows that pass the strict or relaxed role gate, in order. Returns
    ``(kept, relaxed_only_ids, counts)`` and logs how many were removed."""
    verdicts = [_gate_verdict(j) for j in jobs]
    kept = [j for j, v in zip(jobs, verdicts, strict=True) if v in ("strict", "relaxed")]
    relaxed_ids = {id(j) for j, v in zip(jobs, verdicts, strict=True) if v == "relaxed"}
    malformed = verdicts.count("malformed")
    counts = {"input": len(jobs), "kept": len(kept), "removed": len(jobs) - len(kept), "malformed": malformed}
    print(
        f"Role gate: kept {len(kept)} of {len(jobs)} rows (removed {counts['removed']}, "
        f"malformed {malformed})"
    )
    return kept, relaxed_ids, counts


def _cap_relaxed(jobs: list[dict], relaxed_ids: set[int], target: int) -> list[dict]:
    """Relaxed-only rows may only fill pool seats strict rows leave free, so
    they never displace a strict row (rank uses them as a shortfall fill only).
    Keeps the top-scored relaxed rows and the original row order."""
    relaxed = [j for j in jobs if id(j) in relaxed_ids]
    slots = max(0, target - (len(jobs) - len(relaxed)))
    if len(relaxed) <= slots:
        return jobs
    keep = {id(j) for j in sorted(relaxed, key=lambda j: -_score(j))[:slots]}
    return [j for j in jobs if id(j) not in relaxed_ids or id(j) in keep]


def score_all(jobs: list[dict]) -> list[dict]:
    """Score every (role-gated) row in place (adds ``score`` + ``pool_family``). No row is
    dropped by arrival order. Propagates ``GeocodeUnavailable`` (fail-loud)."""
    for job in jobs:
        job["score"] = score_job(job)
        job["pool_family"] = _pool_family(job)
    return jobs


def build_pool(jobs: list[dict], target: int, fam_min: int) -> tuple[list[dict], dict[int, str]]:
    """Select the pool from pre-scored rows. Returns ``(pool, phase_by_index)``
    where phase is ``"min"`` (per-family guarantee) or ``"merit"`` (global fill).

    Deterministic: ties break by original row order (stable), so runs reproduce.
    ``board`` is exempt from the minimum; an empty/short family simply yields
    fewer than ``fam_min`` rows and its slots are reclaimed by the merit fill.
    """
    indexed = list(enumerate(jobs))
    by_family: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for i, row in indexed:
        by_family[row.get("pool_family", "board")].append((i, row))

    phase_by_index: dict[int, str] = {}
    order: list[int] = []

    # Phase 1 — per-family minimum from each family's OWN top-scored rows (BAC-7).
    for family in _MIN_FAMILIES:
        ranked = sorted(by_family.get(family, []), key=lambda t: (-_score(t[1]), t[0]))
        for i, _row in ranked[:fam_min]:
            if i not in phase_by_index:
                phase_by_index[i] = "min"
                order.append(i)

    # Phase 2 — fill the remainder strictly by global score (BAC-7).
    remainder = sorted(
        (t for t in indexed if t[0] not in phase_by_index),
        key=lambda t: (-_score(t[1]), t[0]),
    )
    for i, _row in remainder[: max(0, target - len(order))]:
        phase_by_index[i] = "merit"
        order.append(i)

    index_to_row = dict(indexed)
    pool = [index_to_row[i] for i in order]
    return pool, phase_by_index


def _pool_stats(jobs: list[dict], phase_by_index: dict[int, str]) -> dict[str, dict[str, int]]:
    scored = Counter(j.get("pool_family", "board") for j in jobs)
    min_filled: Counter = Counter()
    merit_filled: Counter = Counter()
    for i, phase in phase_by_index.items():
        family = jobs[i].get("pool_family", "board")
        (min_filled if phase == "min" else merit_filled)[family] += 1
    families = set(scored) | set(min_filled) | set(merit_filled)
    return {
        family: {
            "scored": scored.get(family, 0),
            "min_filled": min_filled.get(family, 0),
            "merit_filled": merit_filled.get(family, 0),
            "contributed": min_filled.get(family, 0) + merit_filled.get(family, 0),
        }
        for family in sorted(families)
    }


def _build_envelope(raw: dict, jobs: list[dict], gate: dict[str, int] | None = None) -> dict:
    target, fam_min = _target_size(), _family_min()
    pool, phase_by_index = build_pool(jobs, target, fam_min)
    return {
        "date": raw.get("date"),
        "stats": raw.get("stats", {}),
        "family_stats": raw.get("family_stats", {}),
        "deduped_source_stats": raw.get("deduped_source_stats", {}),
        "jobs": pool,
        "pool_contribution": {
            "by_source": _count_by(pool, lambda j: j.get("source_name", "unknown")),
            "by_family": _count_by(pool, lambda j: j.get("pool_family", "board")),
        },
        "pool_stats": _pool_stats(jobs, phase_by_index),
        "pool_target_size": target,
        "pool_family_min": fam_min,
        "pool_gate": gate or {"input": len(jobs), "kept": len(jobs), "removed": 0, "malformed": 0, "relaxed_dropped": 0},
    }


def main() -> None:
    # Share the persistent geocode cache with the final rank (and warm it).
    _load_geocode_cache()
    try:
        with open(_INPUT_PATH, encoding="utf-8") as f:
            raw = json.load(f)
        raw_jobs = raw.get("jobs", [])
        jobs, relaxed_ids, gate = _role_gate(raw_jobs)
        jobs = deduplicate_jobs(jobs)
        print(f"Scoring {len(jobs)} rows for the pool")
        score_all(jobs)  # fail-loud: GeocodeUnavailable propagates past the finally
        capped = _cap_relaxed(jobs, relaxed_ids, _target_size())
        gate["relaxed_dropped"] = len(jobs) - len(capped)
        jobs = capped
        envelope = _build_envelope(raw, jobs, gate)
        os.makedirs(os.path.dirname(_OUTPUT_PATH) or ".", exist_ok=True)
        with open(_OUTPUT_PATH, "w", encoding="utf-8") as f:
            json.dump(envelope, f, indent=2, ensure_ascii=False)
        print(
            f"Wrote {_OUTPUT_PATH}: {len(envelope['jobs'])} pooled "
            f"(target {envelope['pool_target_size']}, family-min {envelope['pool_family_min']}); "
            f"contribution {envelope['pool_contribution']['by_family']}"
        )
    except GeocodeUnavailable as exc:
        # A Nominatim outage must fail the run, not ship a poisoned pool (ADR-0002).
        print(f"pool stage failed: geocoding unavailable — {exc}")
        raise
    finally:
        _save_geocode_cache()


if __name__ == "__main__":
    main()
