# Story 4 implementation

Two small dependent slices:
- #364 prepares default-weight fixtures in scorer/rank/pool tests and finalises
  merged Story 3 (#363, `6c70a82`). Production behavior unchanged.
- Activation replaces formula constants with the eagerly validated config and
  uses one shared formatter for both digest statements. Defaults, rounding and
  clamp are unchanged; no artifact schema or sub-score wiring changes.

Validation:
- Default full suite: 1038 passed.
- Temporary 20/30/50 config-only full-suite trial: 1038 passed.
- 207 targeted scorer/rank/digest cases passed before the final pool-fixture fix;
  17 pool cases passed separately.
- Ruff and diff checks passed.
- Real-loader subprocess proves custom JSON changes actual score and both texts.
- Golden defaults, role/distance ordering reversal, zero distance influence and
  fractional percentage rendering are covered.
- Shipped scoring.json unchanged; no live digest/test workflow run.

Story 4 is finalised on main:
- Preparation #364 merged as `51fb891`.
- #365 was merged into its old feature base rather than main. Post-merge
  verification detected that the production activation was missing.
- Recovery #366 cherry-picked the exact reviewed activation and merged into main
  as `d4adba1`. Its activation commit is verified as an ancestor of origin/main.
- Both original PRs passed comment-only review with zero blockers/warnings.
  Recovery CI passed; the owner supplied the required approval/merge.
- On merged main, all 224 targeted scorer/rank/pool/digest tests passed.

No branch-policy bypass was used. Future dependent PRs must be retargeted/rebased
onto main before merging; a merged PR state alone is not delivery evidence.
S5 distance wiring remains next; this story changes weights only.
