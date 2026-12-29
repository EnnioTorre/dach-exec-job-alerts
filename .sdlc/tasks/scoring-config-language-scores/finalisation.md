# Story 6 implementation

Preparation #372 pins default-language regression fixtures in scorer/rank/pool
tests without changing runtime scoring. Activation reads en/de/other values
from the shared validated config and isolates digest golden-score assumptions.

- Default full suite: 1075 passed.
- German-only 4.0 JSON full suite: 1075 passed.
- Reversed language preference JSON full suite: 1075 passed
  (en 1, de 5, other 4.5).
- Preparation: 201 targeted tests passed; Ruff and diff checks passed.
- All 261 scorer/rank/pool/digest tests are included in each passing full run.
- Tests cover default and custom mapping, case/whitespace, empty/None, locale
  tags remaining other, ignored company and independently changed German scores.
- Real-loader subprocess cases prove exact overall scores from temporary
  default, German-only and reversed-language JSON configs.
- The original float computation order and round/clamp remain unchanged.
- Language detection, role gates, shipped JSON and artifact schemas unchanged.
- No dependencies added; no live HTTP or digest publication.
- Activation changes three code/test files and 87 code/test/docs lines;
  preparation changes three test files and three code lines (SDLC excluded).

Both slices need review/merge. Merge #372 first, then retarget/rebase activation
onto main before merging. Verify main ancestry, not only the PR merged state.
S7 role-fit numeric wiring remains next; the PRD is not accepted.
