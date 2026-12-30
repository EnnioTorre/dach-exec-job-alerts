---
id: scoring-config-digest-weights
status: complete
created: 2026-12-30
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 8: Digest weight precision and custom-weight regressions

Depends on finalised S7 (#376/#377). Value: user -> BAC-4/9, the digest
formula text matches the weights actually used. Size S; INVEST I/V/E/S/T pass.

S4 already renders both digest statements through `ranking_weights_text`, and
tests cover the defaults, 20/30/50, zero and 33.3% weights. This story adds only
the missing precision edge cases as one test-only PR: 100/0/0, exact binary
fractions (12.5, 37.5), sub-percent values (0.05, 0.001), floats that are
inexact in binary (0.1) and the custom distance label. No runtime change is
expected; if a case fails, fix the formatter in `scoring.py` in the same PR.

CT/functional: `test_weights_text_precision_edges` (BAC-4/9). Existing digest
header/caption and golden-order tests stay unchanged. Shipped JSON, scoring and
digest layout are unchanged. No live HTTP or digest publication.
