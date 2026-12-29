---
id: scoring-config-weighted-formula
status: in_progress
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 4: Configured formula and truthful digest weights

Depends on S3 (#363, `6c70a82`). Value: user, tune ranking balance with JSON only
(BAC-1/2/9) and see the actual weights (BAC-4). INVEST I/V/E/S/T pass; size M.

Two required PR slices:
1. Prepare explicit default-weight fixtures in scorer/rank/pool tests,
   covering the current behavior only; finalise S3.
2. Wire scoring.py, create_issue.py and test_create_issue.py atomically, with
   directly related documentation reconciliation. Retarget/rebase after slice 1
   merges. Both slices must pass independently.

Use the eager validated scoring_config module; every score reads its loaded
weights. Preserve existing sub-score functions, rounding and [1,5] clamp.
Do not renormalize. A zero component contributes no score, while geocoding
budgets/behavior remain unchanged.

A shared scorer helper formats loaded weights for both digest header and caption.
Whole percentages have no decimals; fractional percentages use decimal arithmetic
without rounding to a different weight. Defaults keep the existing visible text.
Do not change artifact schemas or load separate weights in publication.

Tests exercise actual score_job with default golden scores, custom ordering
reversal, a zero distance component and both rendered digest statements.
Use temporary non-default JSON and an isolated subprocess to prove eager
configuration affects actual scoring and text without a Python file change.
CT/functional targets BAC-1/2/4/9. Preserve full-suite behavior and run a valid
20/30/50 config variant. No live test digest or changed production weights.

The pool fixture is required too: a custom-weight full-suite trial exposed two
existing tests that depend on the default score/order. The preparation slice
therefore touches test_scoring.py, test_rank_jobs.py and test_pool_jobs.py.

Each PR <=200 changed implementation/test/docs lines, <=3 code files.
Distance/language/role numeric wiring remains S5-S7.
