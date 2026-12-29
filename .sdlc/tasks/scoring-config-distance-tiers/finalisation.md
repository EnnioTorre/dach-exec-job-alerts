# Story 5 implementation

Preparation #368 isolates default-distance assertions in scorer/rank/pool tests.
Activation reads every distance tier, beyond and unknown value from the shared
validated config; coordinate resolution, <= boundaries, weights, rounding,
clamp and geocode outage behavior remain unchanged.

- Default full suite: 1055 passed.
- Distance-only custom JSON full suite: 1055 passed (25.5/100 km limits,
  scores 4.5/3, beyond 2 and unknown 3).
- 241 targeted scorer/rank/pool/digest tests passed.
- Real-loader subprocess proves configured bands and actual score_job output.
- Custom/default below/at/above boundaries, unknown/beyond, coordinate-first
  resolution and stale coordinates on unknown rows are covered.
- Shipped JSON unchanged; no live network/digest run.
- Directly related documentation reconciles configured unknown preference
  (defaults still farthest band) without claiming invented coordinates.
- Activation changes three code/test files; 119 code/test/docs lines.

Both slices need review/merge. Merge #368 first, then retarget/rebase activation
onto main before merging. Verify activation on main, not just a merged PR state.
S6 language-score wiring remains next.
