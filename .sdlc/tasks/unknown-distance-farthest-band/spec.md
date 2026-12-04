---
id: spec-unknown-distance-farthest-band
status: complete
created: 2026-12-04
deviations:
  - description: "Added test_unresolved_origin_scores_farthest_band and a direct 700-900 km tier assertion in test_unknown_location_never_outranks_hamburg"
    reason: "Review on #235: the composite 4.0 did not pin the 2.2 tier, and the unresolved-origin path the spec documents was untested"
    spec-update-needed: false
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 1"
---

# Specification: Unknown distance scores as the farthest band (F1)

## Context

The Vienna funnel analysis (2026-12-03) found postings with no known location, often from abroad, ranked above
known German postings. The cause is that `_distance_to_score` in `.github/scripts/scoring.py` gives an unknown
distance (`None`) a score of `2.4`. That is higher than the scores for 700–900 km (`2.2`) and for more than 900 km (`1.8`). So a
posting the scorer knows nothing about beats a known Hamburg posting.

PRD [job-ad-location-accuracy](../../prds/job-ad-location-accuracy/prd.md) fix F1 decides that unknown
distance scores as the farthest band (`1.8`). This story is that one value change, plus the tests and docs that
still describe unknown as "neutral". Later stories (S7–S14) recover more locations so fewer rows hit this case.

**Value:** user — the reader no longer sees postings with no known location (often abroad) ranked above known
DACH postings.

**INVEST (re-checked):** I✓ V(user) E✓ S:S T✓. It depends on nothing, and nothing depends on it.

## Dependencies

- **Blocked by:** none.
- **Blocks:** none in the plan graph.
- **Sibling PRD:** [configurable-score-weights](../../prds/configurable-score-weights/prd.md) moves the distance
  tiers into config, and its baseline still says "unknown → 2.4". Whichever lands second must carry `1.8` as the
  unknown value.

## Architecture Approach

This is a one-value change in a pure function. When the distance is `None`, `_distance_to_score` returns `1.8`.
That is the same value as the `> 900 km` band. Unknown means "treat as farthest", not "average".

The following paths stay as they are:

- **Geocoding:** a failed Nominatim lookup still raises `GeocodeUnavailable` and fails the run (ADR-0002). Only
  the cases that already produce `None` score differently: a legitimate miss, an empty or placeholder location,
  `RANK_GEOCODE=false`, an exhausted budget, or an unresolved origin.
- **Formula and weights:** `score_job` is unchanged.
- **Other scoring:** no new env var, no config, no ADR.

```mermaid
flowchart LR
  L[location string] --> G{_geocode}
  G -- coords --> D[haversine km] --> T[tier 5.0 … 1.8]
  G -- None: miss / empty / disabled / budget / no origin --> U["unknown → 1.8 (was 2.4)"]
  G -- outage --> X[GeocodeUnavailable → run fails]
```

## Files to Modify

| File Path | Change Description | Target Function/Component |
|-----------|-------------------|---------------------------|
| `.github/scripts/scoring.py` | In the `d is None` branch, return `1.8` instead of `2.4`. Change "neutral" to "farthest band" in the module docstring (L10), the cache comment (L57) and the docstring (L252). | `_distance_to_score`, `_location_distance_score`, module docstring |
| `.github/tests/test_scoring.py` | Change the six unknown-distance assertions from `2.4` to `1.8` (L68, L71, L75, L81, L211, L257). Rename `*_neutral*` tests to `*_farthest_band*` and update their comments (L74, L79, L210, L256, L337). Change the `Office Assistant` pin in `test_scorer_formula_is_deterministic_given_coords` from `1.6` to `1.4`. Add the two new tests. | `TestViennaDistanceScore`, `TestGeocoding`, `TestScorerGuards` |
| `docs/building-blocks.md` | L99: "neutral on miss/disabled" → "unknown (farthest band) on miss/disabled". | `_geocode` row |
| `docs/adrs/ADR-0001-nominatim-geocoding.md` | L37, L58, L68: "*unknown* (neutral)" → "*unknown* (scored as the farthest band)". This is a wording update; the decision is unchanged. | Consequences / notes |
| `docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md` | L68 only: "(neutral)" → "(scored as the farthest band)". | Consequences |
| `.github/copilot-instructions.md` | L43: "leaves the distance *unknown* (neutral)" → "… *unknown* (scored as the farthest band, 1.8)". | Conventions → Ranking |

**Keep as-is.** These lines use "neutral" to mean a *fabricated stand-in on a failed lookup*, which is still
forbidden, so they stay unchanged:

- `docs/patterns.md` L85
- `docs/architecture.md` L79
- ADR-0002 L15, L19 and L32

**Size.** About 60 changed lines across 2 code files (`scoring.py`, `test_scoring.py`) plus 4 docs. That is
within the limits of 200 lines and 3 code files.

## Key Patterns to Follow

| Pattern | Reference Implementation |
|---------|------------------------|
| Direct `vienna_distance_score(...) == x` asserts with geocoding off (autouse) | `.github/tests/test_scoring.py:TestViennaDistanceScore` |
| Score from supplied `coords` with the origin seeded from the cache | `.github/tests/test_scoring.py:TestScorerGuards.test_scorer_formula_is_deterministic_given_coords` |
| Geocoding off and Vienna origin seeded from the cache | `.github/tests/test_scoring.py:_geocoding_off_by_default` (autouse) |

## Existing Code to Reuse

| Existing Asset | Location | How to Reuse | Why Not Create New |
|---------------|----------|--------------|-------------------|
| `_distance_to_score` | `.github/scripts/scoring.py` | Edit the `None` branch in place | It is the only place that maps distance to a score |
| `score_job` | `.github/scripts/scoring.py` | Call it in the BAC-22 test with `coords` for Hamburg and with no location | It is the real ranking formula |
| `_geocoding_off_by_default` autouse fixture | `.github/tests/test_scoring.py` | Already seeds the Vienna origin in the cache, so Hamburg `coords` get a real distance with no network | Every test gets it for free |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_unknown_distance_scores_farthest_band` | Functional | `_distance_to_score(None) == 1.8` and it equals `_distance_to_score(1000)` | Unknown (often foreign) postings outrank DACH ones | BAC-22 |
| `test_unknown_location_never_outranks_hamburg` | Acceptance | `score_job` for an English "Chief Technology Officer": with no location the score is `3.9`; with `coords=(53.5511, 9.9937)` (Hamburg, about 743 km, distance score `2.2`) it is `4.0`. Assert unknown < Hamburg. | Reader sees Denver above Hamburg | BAC-22 |

These existing tests are updated, not new:

- The six `== 2.4` asserts in the renamed `*_farthest_band` tests now assert `1.8`.
- The `Office Assistant` pin changes from `1.6` to `1.4`.
  - Before: 0.35·2.4 + 0.35·1.2 + 0.30·1.0 = 1.56, which rounds to 1.6.
  - After: 0.35·1.8 + 0.35·1.2 + 0.30·1.0 = 1.35, which rounds to 1.4.

The current baseline is 500 passed. After this story it should be 502 passed: 500 plus the 2 new tests, with no
failures.

### System / Integration Tests (ST · SIT)

None. It is a pure-function change, and the existing `rank_jobs` and `pool_jobs` tests run through it.

### Acceptance Verification (UAT)

Manual and optional. In the next scheduled digest, no posting with an empty, `—` or foreign-only location should
appear above a resolved German posting that has the same title quality and language.

## Blast Radius

- **Files directly modified:** `scoring.py`, `test_scoring.py`, `docs/building-blocks.md`, ADR-0001, ADR-0002
  (one line), `.github/copilot-instructions.md`.
- **Dependent systems affected:**
  - **`pool_jobs.build_pool`** (merit pool): unknown-location rows score 0.21 lower, about 0.2 after rounding.
    They will fall out of the 200-row pool more often. F2 (S2) shrinks the pool to role-passing rows, which
    limits this.
  - **`rank_jobs` ordering and the digest Top-15:** unknown-location rows sink below known DACH rows that have
    the same language and focus. That is the intended outcome.
  - **Origin unresolved, geocoding off or budget used up:** every row is `None`. All of them shift down by the
    same amount, and the relative order is unchanged.
  - **Thresholds:** no code filters on an absolute score, so no row is dropped by this change alone. Verified by
    a search; no score threshold exists in `.github/scripts/`.
  - **configurable-score-weights PRD:** its baseline value changes; see Dependencies.
- **Regression risk:**
  - The only failing tests are the seven listed above, which are updated here. A probe on 2026-12-04 with the
    value set to 1.8 failed exactly those.
  - The comments in `test_pool_jobs.py` L147 and `test_rank_jobs.py` L905/L910 still say "neutral". They are
    comments and messages only, and those tests still pass. They are left alone to stay within the 3-code-file
    limit.

## Test Data Requirements

- **Fixtures needed:** none new.
- **Seed data:** the autouse fixture already seeds the Vienna origin. Hamburg coords are `(53.5511, 9.9937)`.
- **Edge case data:**
  - An English "Chief Technology Officer" row with no `location` field and no `coords`. With geocoding off it
    reaches `None` without any network call and scores `3.9`; this was checked.
  - `_distance_to_score(1000)` as the reference value for the farthest band.

## Out of Scope

- F2 (role gate before the pool): Story 2.
- F3 (karriere.at row links): Story 3.
- F4 (blocked-source report and StepStone spike): Stories 4–6.
- Recovering more locations so fewer rows are unknown: Stories 7–14.
- Location-lookup outage handling and budget: Stories 15–17.
- Making distance tiers configurable: configurable-score-weights PRD.
- Rewording the "neutral" comments in `test_pool_jobs.py` and `test_rank_jobs.py`. This can be a follow-up or go
  with any later story that already touches those files.
