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

Story 5 is finalised on main:
- Preparation #368 merged as `f1157c8`.
- Activation #369 was retargeted/rebased onto main after preparation merged.
  Range-diff confirmed the reviewed patch was unchanged at rebased head `e3f1c82`.
- #369 merged into main as `13b76e9`; the activation head is verified as an
  ancestor of origin/main.
- Both slices passed comment-only review with zero blockers/warnings.
  Rebased activation CI passed before the owner merged it.
- On merged main, all 241 targeted scorer/rank/pool/digest tests passed.

S6 language-score wiring remains next.
