---
id: evidence-role-gate-before-pool
spec: ./spec.md
status: pass
created: 2026-12-04
revision: 8e4c7e1
---

# Evidence Pack: Role gate before the pool (F2)

## Verdict

**Overall:** pass. 2 of 2 locally available checks passed: lint and tests.

## Checks that ran

| Check | Tool | Result | Detail |
|-------|------|--------|--------|
| Lint | ruff 0.17.4 (`ruff check`, same as `quality.yml`) | pass | 0 violations in `pool_jobs.py`, `test_pool_jobs.py` |
| Build | n/a (Python scripts, no build step) | n/a | |
| Tests | pytest (full suite, same as `tests.yml`) | pass | 509 passed, 0 failed, 0 skipped. That is 503 before, plus the 4 tests from the spec and 2 from review. |
| Mutation check | pytest with `_role_gate` removed from `main()`, bytecode cache off | pass | All 4 new tests failed, so they catch a missing gate. The change was then reverted and `__pycache__` deleted. |
| Mutation check (review fixes) | pytest, bytecode cache off | pass | Each of these fails at least one test: gate after scoring, no relaxed cap, no malformed guard, wrong default `pool_gate`, reversed kept order, wrong `scored` stat, strict-only gate. All reverted. |
| Real-data control | `test_pool_from_run_47029610844_fixture_…` | pass | Without the gate, both named rows (scores 3.2 / 3.3) miss a 10-row pool; with it, both are in a 5-row pool. |

## Not verified

| Lane | Why | Where it would be caught instead |
|------|-----|--------------------------------|
| Secret scan | `gitleaks` is not installed locally | CI `quality.yml` (gitleaks-action) on the PR |
| Coverage | The project enforces no threshold | Nowhere |
| Dependency CVE | No scan is wired up, and this change adds no dependencies | Nowhere |
| SAST | Not enabled on this repo | Nowhere |
| Live pool size / digest funnel | Needs a scheduled run | Manual UAT in the spec: check the `Role gate:` log line and `pool_gate` in the artifact |

## For the reviewer

- The pool now holds only role-relevant rows (about 129 instead of 200 on 2026-12-03 data). The AI pre-rank
  input and the digest's "reached ranking" count shrink by the same amount.
- The workflow comment at L142 ("score every scraped row") is left for a later story (3-file limit).
- Size: 277 changed lines across 3 counted files. That is over the 200-line limit, because the user asked to fix all review findings in this PR (deviation recorded in the spec).
