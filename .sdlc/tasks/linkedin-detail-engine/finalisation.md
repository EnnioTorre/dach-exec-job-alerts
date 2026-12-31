# Story 4 finalisation

## Delivery

- Scheduled per-search-page detail batching (S4a): #393 merged as `b959912`.
- Backwards-compatible test-isolation prerequisite: #396 merged as `c5b363e`.
- Provider-origin detail migration and review repairs (S4b): #395 merged into main as
  `7404f2377d5d6fdea3149c2f4b9cc41686ea38e2`. Final branch head: `02f9906`.
- Numeric, slugged and locale-specific LinkedIn posting requests use the engine for language,
  location and company-page enrichment. Non-LinkedIn destination behavior is preserved.
- Detail-helper legacy retries and its search-breaker shortcut are removed. Terminal reports
  are shared by posting ID across consumers; failed work does not restart its attempt budget.
- HTTP 404/410 update removed-posting bookkeeping, including removals discovered during location
  enrichment. HTTP 403 is not treated as proof of expiry.
- Cached HTML can supply metadata without another fetch slot, including exhausted language caps.

## Review journey and prevention

The initial self-review of #395 found three blockers: cross-stage retry-budget restarts,
lost removed-posting bookkeeping and reverse-order cache reuse at exhausted capacity.
All three were repaired and covered by offline regression tests before the human merge.
No subsequent automated passing review was recorded; do not describe the merge as an automated
approval or claim that existing review threads were resolved.

The preventive checks are committed tests, not another runtime mechanism:

- Exercise the same posting through different consumers and locale aliases, then assert the
  total HTTP request count remains within the original work item's budget.
- Assert removed rows are filtered, not merely that transport reports are permanent; distinguish
  403 from 404/410 and cover removal discovered by location enrichment.
- Exercise reverse location-to-language reuse with the language fetch cap set to zero.
- Reset run-local report state in mocked batch tests so test order cannot hide cache behavior.

Test isolation was split into independently green #396 to preserve the three-code-file limit.
After its merge, #395 was rebased and retargeted to main before merging.

## Validation

- Final local full suite after rebase: 1,185 offline tests passed.
- Ruff and git diff --check passed.
- Final #395 CI: unit tests, advisory Ruff and secret scan passed.
- Revised #395: exactly 200 changed code/test lines across three files; SDLC records excluded.
- No live LinkedIn requests were used for implementation or verification.

## Boundaries and downstream records

S4a/S4b are delivered, not the entire PRD. Per-page batching and synchronous provider calls do not
implement global cross-source scheduling or persistent cooldown across independent engine runs.
Stories 5/6 own source/search scheduling; Story 7 owns final evidence top-up and hard failure,
including removal of the temporary #385/#386 publication workaround. Plan revision R1 in #394
assigns mandatory broader legacy retirement to Story 10 before final acceptance.

The LinkedIn access-policy decision remains unresolved; offline validation does not authorize
automated access. No new story is started by this finalisation.

The open specification PR #392 is already marked revision-needed. The revised plan PR #394
remains open. Their branches are not overwritten here; reconcile both with these merged outcomes
before claiming full Story 4 contract or PRD acceptance.

See [implementation](implementation.md) for the delivered behavior and
[plan](../../prds/resilient-fetch-engine/plan.md) for execution status.
