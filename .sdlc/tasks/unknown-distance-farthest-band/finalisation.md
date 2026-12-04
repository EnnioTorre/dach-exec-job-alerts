## Finalisation Summary

### Correction Analysis

**Corrections identified:** 2

- **Review follow-up (3110df0):** the BAC-22 test only checked the rounded Hamburg total (4.0). A 2.0 tier would
  still round to 4.0, so the 2.2 tier wasn't really tested. Also, the documented path where the Vienna origin
  can't be found (`origin None → 1.8`) had no test. 3110df0 added a direct tier assertion and
  `test_unresolved_origin_scores_farthest_band`. Prevention: the spec's test rows should pin the sub-score that
  decides the ordering, and give each documented route to the changed value its own test.
- **Session (build-task regression check):** the check changed `scoring.py` and restored it within the same
  second, so Python's cache (`__pycache__/scoring.cpython-312.pyc`) kept the 2.4 bytecode. A later pytest run
  used the old code until the cache was deleted. Committed code and CI were not affected. Prevention: don't let
  tests write or reuse a bytecode cache.

### Spec Deviations

One intentional addition: an extra test and an extra assertion, added in review. Behaviour is unchanged. Recorded
in the spec frontmatter (`status: complete`, `spec-update-needed: false`).

### Preventive Improvements

#### Deterministic Checks (1)

- **`no-bytecode-in-tests`** (custom check, in `conftest.py`), priority medium.
  - The change: set `sys.dont_write_bytecode = True` at the top of `.github/tests/conftest.py`, before
    `SCRIPTS_DIR` is put on `sys.path`.
  - Why: no `.pyc` is written for the scripts during tests, so a sub-second edit-and-restore can't leave stale
    bytecode behind. pytest's own assertion rewriting for test files is unaffected.
  - Status: proposed, not applied, because finalise-pr does not change test code. Can be done as a small
    follow-up.

#### Skill Customisation Signals (2)

- **specify-task (BEHAVIOUR):** the BAC-22 acceptance test asserted only a rounded total score, which didn't pin
  the sub-score that decides the ordering. The unresolved-origin route to the new value had no test row either.
- **build-task (BEHAVIOUR):** the regression check (change, then restore within one second) left a stale
  bytecode cache. Run such checks with `PYTHONDONTWRITEBYTECODE=1`, or clear `__pycache__` after them.

#### Documentation Changes (0)

`docs/` was already reconciled in #235 (building-blocks, ADR-0001, ADR-0002, copilot-instructions).

### Artifact Updates

- **Docs:** No updates needed.
- **Plan:** a Delivery Status table was added to the job-ad-location-accuracy plan, with S1 merged (#235).
- **Spec:** `status: complete`, with the deviation recorded.
- **ADRs:** None identified. F1 changes a value, not an architectural decision, and ADR-0002's decision is
  unchanged.
- **Sibling PRD:** the configurable-score-weights draft was corrected locally (2.4 → 1.8). It is untracked, so
  it is not part of this commit.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
