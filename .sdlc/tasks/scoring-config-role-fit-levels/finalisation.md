# Story 7 implementation

Preparation #376 isolates explicit default-role fixtures in scorer/rank/pool
tests. Activation reads every role_fit value from the shared validated config;
title normalization, term lists, branch precedence and gates stay unchanged.

- Default full suite: 1092 passed.
- Engineering-leadership-only 4.5 JSON full suite: 1092 passed.
- All-role custom JSON full suite: 1092 passed (IT leadership 4.8, engineering
  leadership 4.5, IT IC 3, engineering IC 2.8, management-only 2, no-signal 1.5,
  excluded 1.2).
- Preparation: 221 targeted tests passed.
- Activation: 278 targeted scorer/rank/pool/digest tests passed.
- Ruff and diff checks passed.
- Tests cover all seven default outcomes, uppercase normalization, excluded
  precedence over engineering/management, independent per-key tuning and
  unchanged strict/relaxed gates.
- Real-loader subprocess asserts exact component and overall scores for all
  seven outcomes with default and custom JSON. Existing distance/language and
  digest subprocess goldens explicitly pin the role values they assume.
- Shipped JSON, role detection/gates, other axes, rounding/clamp and job-data
  schemas unchanged. No live HTTP or digest publication.
- Preparation: three test files, six code lines. Activation: three code/test
  files, 122 changed code/test/docs lines; SDLC excluded.

Review and merge remain pending. Keep activation draft until #376 merges;
retarget it to main and verify/rebase its diff before marking ready.
Never merge activation into the preparation branch. Verify main content after
merge, including tree/patch equivalence if squash-merging changes commit IDs.
S8 digest precision/edge-case completion remains next; PRD not accepted.
