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

Both slices need review/merge. Merge #364 first, then retarget/rebase activation
onto main before review/merge. Verify both changes on main when finalising.
S5 distance wiring remains next; this story changes weights only.
