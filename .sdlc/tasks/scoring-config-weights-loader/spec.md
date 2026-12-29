---
id: scoring-config-weights-loader
status: complete
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 1: Scoring config contract and weight validation

Value: enabler for S4/BAC-2. Size M. INVEST: I/V/E/S/T pass;
N is governed by the parent PRD's outcome-based BACs.

## Contract

Add only `scoring_config.py`, `scoring.json`, `test_scoring_config.py`.
Use the exact four sections and nested key sets in the delivery plan.
Distance tiers must be a list of objects with `max_km` and `score`.
Ship all current default values, but do not wire production scoring.

`SCORING_CONFIG` overrides the path at import; `SCORING_CONFIG_PATH` exposes it.
`load_scoring_config(path)` returns a config dict and `SCORING_CONFIG` loads eagerly.
Missing/unreadable files, invalid JSON, duplicate keys at any depth, wrong object
shapes, and missing/unknown keys raise a path-prefixed `ValueError`.
Weights are finite non-negative numbers, not booleans, with sum 1 +/- 0.001.
Do not renormalize. Invalid totals report actual and required total.

S2 owns distance numeric/range/order policies; S3 owns language/role values and
ordering. Those policies are deliberately not activated in this preparatory slice.
Production scoring remains hard-coded until complete validation and S4 activation.

## Validation

CT/functional: valid/default/custom/zero weights (BAC-8/9); bad numeric types,
finite values, negative weights, total and file/shape/JSON errors (BAC-5/8).
Use isolated temporary configs, not default-value assertions on the editable
shipped file. Verify eager environment override in an isolated Python process.
Run relevant loader/scorer tests, Ruff and diff checks; <=200 changed code lines
and <=3 implementation/config/test files. No HTTP calls or live workflow required.
