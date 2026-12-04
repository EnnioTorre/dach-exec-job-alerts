## Source of truth

- **Ticket:** none (the spec is the source of truth)
- **Spec:** `.sdlc/tasks/unknown-distance-farthest-band/spec.md`
- **Plan:** `.sdlc/prds/job-ad-location-accuracy/plan.md` (Story 1, BAC-22)

## Changes

- `scoring._distance_to_score`: an unknown distance (`None`) now returns `1.8`, the >900 km band, instead of `2.4`.
  A Nominatim outage still fails the run (ADR-0002).
- `test_scoring.py`:
  - The six unknown-distance asserts changed from 2.4 to 1.8, and those tests were renamed from `*_neutral*` to `*_farthest_band*`.
  - The `Office Assistant` formula pin changed from 1.6 to 1.4.
  - New `test_unknown_distance_scores_farthest_band` and `test_unknown_location_never_outranks_hamburg` (unknown 3.9 < Hamburg 4.0).
- Docs: "unknown (neutral)" became "unknown (scored as the farthest band)" in `building-blocks.md`, ADR-0001, ADR-0002
  (Consequences line only, decision unchanged) and `.github/copilot-instructions.md`.

## Verification

**Evidence pack:** `.sdlc/tasks/unknown-distance-farthest-band/evidence.md` (revision `3110df0`)

| Check | Result |
|---|---|
| Lint | pass (ruff) |
| Build | n/a (no build step) |
| Tests | 503 passed, 0 failed |
| Coverage | no threshold enforced |
| Dependency CVE scan | **not wired** |
| Secret scan | **not run locally** (gitleaks runs in CI `quality.yml`) |

**Not verified:**

- Secret scan: left to CI.
- Coverage: no threshold is enforced.
- Dependency CVE and SAST: not wired.
- Live digest ordering: manual UAT on the next scheduled run.

## Deviations from the spec

- Added `test_unresolved_origin_scores_farthest_band` and a direct Hamburg tier check, following review on #235. These are extra tests; behaviour is unchanged.

## Review notes

- Rows with no known location sink about 0.2 in score. In the merit pool they are cut more often; this is intended.
- The "neutral" comments in `test_pool_jobs.py` and `test_rank_jobs.py` were left out on purpose (3-code-file limit).
- Sibling PRD configurable-score-weights still lists "unknown → 2.4" as its baseline. It must carry 1.8.
