---
id: evidence-unknown-distance-farthest-band
spec: ./spec.md
status: pass
created: 2026-12-04
revision: 3110df0
---

# Evidence Pack: Unknown distance scores as the farthest band (F1)

## Verdict

**Overall:** pass. 2 of 2 locally available checks passed: lint and tests.

## Checks that ran

| Check | Tool | Result | Detail |
|-------|------|--------|--------|
| Lint | ruff 0.17.4 (`ruff check`, same as `quality.yml`) | pass | 0 violations in `scoring.py`, `test_scoring.py` |
| Build | n/a (Python scripts, no build step) | n/a | |
| Tests | pytest (full suite, same as `tests.yml`) | pass | 503 passed, 0 failed, 0 skipped. That is 500 before, plus the 2 tests from the spec and 1 added in review. |
| Mutation check | pytest with `return 2.4` temporarily restored | pass | 8 farthest-band tests failed against the old value, so the tests catch a regression. The change was then reverted. |
| Mutation check (review follow-up) | pytest, bytecode cache off | pass | Hamburg band 2.2 → 2.0 fails `test_unknown_location_never_outranks_hamburg`. Restoring 2.4 fails `test_unresolved_origin_scores_farthest_band`. Both changes reverted. |

## Not verified

| Lane | Why | Where it would be caught instead |
|------|-----|--------------------------------|
| Secret scan | `gitleaks` is not installed locally | CI `quality.yml` (gitleaks-action) on the PR; it passed on #235 |
| Coverage | The project enforces no threshold | Nowhere |
| Dependency CVE | No scan is wired up, and this change adds no dependencies | Nowhere |
| SAST | Not enabled on this repo | Nowhere |
| Live digest ordering | Needs a scheduled run | Manual UAT in the spec: check the next digest |

## For the reviewer

- Rows with no known location now score about 0.2 lower, so they drop out of the 200-row merit pool more often.
  This is intended (BAC-22). Story 2's role gate offsets it.
- The "neutral" comments in `test_pool_jobs.py` and `test_rank_jobs.py` were deliberately left out to stay
  within the 3-code-file limit (see the spec's Out of Scope).
