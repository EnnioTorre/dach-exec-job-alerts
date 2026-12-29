---
id: scoring-config-distance-validation
status: complete
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 2: Validate distance configuration

Value: enabler for S5/BAC-10. Depends on merged S1 (#361, `6fe6896`).
Size M; INVEST I/V/E/S/T pass, N governed by parent PRD BACs.

Extend `scoring_config.py` and `test_scoring_config.py` only.
Distance tiers must be nonempty. Each max_km is a finite numeric non-boolean,
positive and strictly increasing. Tier scores are finite non-booleans in [1, 5],
nonincreasing with distance. Beyond and unknown are finite non-booleans in [1, 5].
Beyond must not exceed the final tier score. Unknown has no ordering constraint.
Fractional distance limits and equal adjacent scores are valid.
Errors name the file and offending tier/field; eager import fails on bad distance.
Do not change defaults, production scoring, classification or geocoding.
Language and role policies remain S3; actual distance-score wiring remains S5.

CT/functional named tests cover BAC-11/15 ordering, numeric/range/type failures,
terminal scores, positive fractional limits, inclusive score endpoints and
unknown freedom. Eager-import regression covers BAC-5. Run existing scorer tests
to preserve production behavior, Ruff and diff checks. PR <=200 changed lines
and <=3 code/config/test files; SDLC trail excluded.
