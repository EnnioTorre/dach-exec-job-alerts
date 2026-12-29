---
id: scoring-config-language-role-validation
status: complete
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 3: Complete language and role validation

Depends on S2 (#362, `2debfb9`). Value: enabler for S6/S7 and BAC-12/14/15.
Size M; INVEST I/V/E/S/T pass; N follows parent PRD outcomes.

Extend only scoring_config.py and test_scoring_config.py.
Every language and role score must be a finite non-boolean number in [1, 5].
Language scores have no ordering constraint: German may exceed English,
and equal preferences are valid. Each IT/engineering leadership level must
strictly exceed each IT/engineering IC level. Excluded must be <= every role.
Management-only and no-signal have no other ordering requirement.
Errors name the config path and offending fields, including both conflicting
role levels. Existing exact key-set checks cover missing/unknown keys.

Tests exercise every numeric field with out-of-range, boolean, nonnumeric,
non-finite and huge values; all four leadership/IC pairs for equal/higher ICs;
each excluded comparison; valid language reversal/equality and score endpoints;
and eager-import failure. Use explicit temporary configs, never permanently
pin the editable shipped config. CT/functional tests map to BAC-12/14/15;
eager failure to BAC-5. Preserve production scorer and default config.
Run targeted loader/scorer tests, Ruff and diff checks; <=200 lines, <=3 files.
