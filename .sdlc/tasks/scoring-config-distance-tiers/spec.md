---
id: scoring-config-distance-tiers
status: in_progress
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 5: Configurable distance scoring

Depends on finalised S4 (#366/#367). Value: user -> BAC-10, tune proximity
without changing geocoding. Size M; INVEST I/V/E/S/T pass.

Two slices preserve the three-code-file limit:
1. Prepare explicit default-distance fixtures in scorer/rank/pool tests,
   covering current behavior only.
2. Wire scoring.py, add scorer regressions and isolate the digest subprocess's
   explicit default-distance assumption. Reconcile directly related docs.

Read every tier, beyond and unknown value from the eagerly validated config.
Keep <= inclusive limits, coordinate-first distance resolution, blank/unknown
handling, geocode cache/budgets, retries and outage behavior unchanged.
Do not change default config, weights, language/role functions or output schemas.

Test custom fractional boundaries immediately below/at/above each tier,
beyond-last and independently tuned unknown, default golden boundaries and
overall score using actual score_job. Test coordinate-first resolution uses the
configured band and unknown place/region ignores stale coordinates.
Run a real-loader subprocess with temporary changed distance JSON, and the full
suite under default and distance-only variant configs. No live HTTP/digest.

CT/functional: configured-distance boundaries (BAC-1/10), unknown/beyond
(BAC-10), unchanged geocode/cache/outage regressions. Config policies already
validated in S2. Each PR <=200 changed code/test/docs lines and <=3 code files.
Merge preparation first, then retarget/rebase activation before merge.
