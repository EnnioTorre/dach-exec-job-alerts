---
id: scoring-config-language-scores
status: complete
created: 2026-12-29
parent: ../../prds/configurable-score-weights/plan.md
---

# Story 6: Configurable language scores

Depends on finalised S5 (#369/#371). Value: user -> BAC-12, tune language
preference without changing detection. Size S; INVEST I/V/E/S/T pass.

Two independently deployable slices preserve the three-code-file limit:
1. Prepare explicit default-language fixtures in scorer/rank/pool tests.
2. Read language scores from the shared validated config; add scorer tests,
   isolate digest golden-score assumptions, and reconcile related docs.

Keep the language_score(language_hint, company="") signature, whitespace/case
normalization and three-way mapping: exact normalized en/de, otherwise other.
The company argument remains ignored. Do not introduce locale-prefix matching
or change detection, role gates, role values, distance, weights or rounding/clamp.
Shipped JSON and job-data schemas remain unchanged.

CT/functional: test_language_defaults_and_other_mapping (BAC-1) covers en/de,
case/whitespace, other/empty/None and locale tags. Test custom scores for all
three outcomes including reversed preference and endpoints.
test_custom_german_score_changes_only_german_rows (BAC-12) compares component
and actual overall scores for identical rows, before/after changing de to 4.
Real-loader subprocess tests repeat that comparison with temporary JSON only.
Run the full suite with defaults, German-only 4.0, and a valid reversed-language
preference variant; no live HTTP or published digest.

Each PR <=200 changed code/test/docs lines and <=3 code/config/test files;
SDLC records excluded. Merge preparation first, then retarget/rebase activation
onto main before merging; verify main ancestry during finalisation.
