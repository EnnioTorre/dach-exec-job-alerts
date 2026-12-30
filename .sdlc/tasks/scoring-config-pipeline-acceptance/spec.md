---
id: scoring-config-pipeline-acceptance
status: complete
created: 2026-12-30
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 9: Cross-process config-only acceptance

Depends on finalised S8 (#379). Value: business -> BAC-3/5/6/7. One PR, three
code/test files (`rank_jobs.py` comment, `test_scoring_config_pipeline.py`,
`test_ci_config_trigger.py`); no runtime behaviour change.

- `rank_jobs.py`: the stale "30%" language comment now says the score is
  configured.
- `test_all_scoring_surfaces_share_custom_config` (BAC-3): with a real-loader
  temp config in a child process, pool, rank and digest-validation score the
  same job identically (4.2; defaults would give 3.2) via one shared scorer.
- `test_invalid_config_stops_before_scoring_and_publication` (BAC-5): each of
  pool, rank, digest validation and publish exits non-zero at import with the
  file path and problem named, for invalid JSON, a negative weight, an unknown
  key and a weight total of 1.2; `test_failure_notify_watches_the_daily_workflow`
  guards the failure issue trigger.
- `test_real_config_is_valid_and_ci_triggered` (BAC-6): the shipped file loads,
  sits under the CI trigger glob, and an invalid edit raises an error naming
  the file.
- `test_valid_config_only_variants_pass_regression_suite` (BAC-7): the scorer,
  rank, pool and digest suites pass unedited under 20/30/50 weights and a 4.0
  German score. The full suite was also run manually with these variants.

No live HTTP, no digest publication, shipped JSON unchanged. The module
docstring of `scoring_config.py` still says "preparatory"; it is a fourth code
file, so it is left for a follow-up docs fix.
