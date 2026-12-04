## Finalisation Summary

### Correction Analysis

**Corrections identified:** 5

- **Build (example row):** the spec named "Head of Engineering and Maintenance" as a row that fails the gate.
  With the test helper's company "Acme Software GmbH" it gets an IT signal and passes, so the first test run
  failed. Prevention: run every example row named in a spec test against the real predicate before writing it
  into the spec, as was already done for the fixture rows.
- **Review, security (malformed rows):** the gate exposed `is_relevant`'s `.lower()` calls to raw rows. A
  non-string `application_url` would abort the pool stage. A build-task rule already says one malformed row must
  never abort a stage, but the spec moved an existing predicate to a rawer input without stating its
  malformed-input behaviour at the new call site. Fixed in 8e4c7e1 (`_gate_verdict`).
- **Review, gap-critic (strict vs relaxed):** the spec merged two filter tiers into one bounded pool. Rank uses
  relaxed rows only as a shortfall fill, but the pool let them compete with strict rows on score. Prevention:
  when two tiers are merged into one capped set, the spec must state how the downstream priority is preserved.
  Fixed in 8e4c7e1 (`_cap_relaxed`).
- **Review, test gaps:** these could change with every test still green:
  - the spec's key ordering claim, "gate before scoring, to save the geocode budget";
  - the per-family `pool_stats` counts;
  - the default `pool_gate`;
  - the order of the kept rows.

  The build-task rule "test `main()` orchestration and index-keyed stats" already existed and was not followed.
  Prevention: every "X runs before Y so that Z" claim in a spec gets its own falsifiable test row.
- **Review, scope (plan count):** the plan said 128 of 518 rows pass the gate; the real count is 129. The PRD
  replay counted strict passes only. One-off; nothing practical. Fixed in 8e4c7e1.

**Not a correction:** the second-pass re-rank reads a stale artifact. This is pre-existing on `main` and is
recorded in the plan under "Follow-ups found during delivery".

### Spec Deviations

3 intentional deviations, recorded in the spec frontmatter (`status: complete`, all `spec-update-needed: false`):
the example title, the review hardening (`_gate_verdict`, `_cap_relaxed`, 2 tests), and the PR size (277 lines,
on the user's instruction).

### Preventive Improvements

#### Deterministic Checks (1)

- **`pipeline-stage-survives-malformed-row`** (architecture test, pytest), priority medium.
  - The change: a parametrised test in `.github/tests/test_malformed_rows.py` that feeds rows with non-string
    `title` / `application_url`, `None` fields and bad `coords` to `pool_jobs.main()` and `rank_jobs.main()`
    (temp in/out paths, geocoding off), and asserts no exception and that the good rows survive.
  - Why: the "one malformed row never aborts a stage" rule is then machine-checked for every stage, not
    re-found in review.
  - Status: proposed, not applied (finalise-pr does not change code). `rank_jobs.main()` may need the same
    `_gate_verdict`-style guard to pass it.

#### Skill Customisation Signals (2)

- **specify-task (BEHAVIOUR):** the spec named an example row without running it through the real predicate,
  and moved an existing predicate to a rawer input without stating its malformed-input behaviour. It also
  merged strict and relaxed tiers into one capped set without saying how downstream priority is kept.
- **specify-task (BEHAVIOUR):** the spec's ordering claim ("gate before scoring, to save geocode budget") had no
  test row. Neither had the derived envelope stats.

#### Documentation Changes (0)

`docs/` (ADR-0003 amendment, building-blocks, architecture, overview, copilot-instructions) was reconciled in
#238.

### Artifact Updates

- **Docs:** No updates needed.
- **Plan:** S2 is marked merged (#238) in the Delivery Status table.
- **Spec:** `status: complete`, with 3 deviations recorded.
- **ADRs:** None new; ADR-0003 was amended in #238.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
