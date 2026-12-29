---
id: scoring-config-role-fit-levels
status: complete
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 7: Configurable role-fit outcome values

Depends on finalised S6 (#374/#375). Value: user -> BAC-13, tune role-fit
strength without changing classification. Size M; INVEST I/V/E/S/T pass.

Two small slices: first pin scorer/rank/pool regression fixtures to explicit
default role values; then activate scoring.py with scorer/digest regressions.
Each PR <=200 changed code/test/docs lines and <=3 code/test files, excluding
SDLC records. Keep activation draft until preparation merges; retarget to main
and check/rebase its diff before marking ready.

Replace only numeric outcome returns with validated role_fit values:
it_leadership, engineering_leadership, it_ic, engineering_ic, management_only,
no_signal and excluded. Keep the signature, title normalization, term lists,
branch precedence and role gates unchanged. Excluded and no_signal must remain
separate keys even though both default to 1. Do not change JSON defaults,
distance/language, weights, rounding/clamping or output schemas.

CT/functional: test_all_role_outcomes_default_golden (BAC-1) covers all seven
outcomes, mixed case and excluded-term precedence.
test_custom_engineering_leadership_level (BAC-13) proves changing that value
alone changes only that outcome and its actual overall score.
Parametrized per-key changes prove every outcome is wired independently,
including excluded vs no_signal, with relevance gates unchanged.
Real-loader subprocess tests use temporary JSON and assert exact component and
overall scores for defaults and changed role levels. Existing S3 validation
enforces ranges, leadership > both IC levels, and excluded <= every level.
Run full suites with defaults, engineering-leadership-only 4.5 and a valid
all-role variant. No live HTTP or digest publication.
