## Finalisation Summary

### Delivery

- Story 15 implementation PR #294 merged as `16d7bd0`.
- `scrape_jobs._cli` catches only `GeocodeUnavailable`, emits
  `GEOCODE_UNAVAILABLE: <message>` to stderr and exits 3. Other exceptions
  retain their existing behavior.
- The local exit-code constant matches rank's constant without a circular import.
- Location normalization/enrichment still propagate outages. Completed
  normalization lookups are saved in a `finally` block before an outage escapes;
  no new raw output is written by the failed pass.

### Review Outcome

- Review: 0 blockers and 1 warning (completed location lookups lost on outage).
- Warning fixed in `6213465` by persisting the cache in `finally`.
- A regression test checks cache saving, error propagation and no output file.
  It was verified to fail without the fix.
- No second automated review was run after the warning fix.

### Validation

- Focused tests, full local pytest, Ruff and `git diff --check` passed.
- CI passed on `6213465`: unit tests, secret scan and Ruff advisory.
- Implementation: 76 changed lines across two code/test files.

### Spec Deviations

- Cache persistence on an aborted normalization pass was added to address review.
- Additional tests cover non-geocode exceptions and cache persistence.

### Artifact Updates

- Story 15 spec marked complete; plan links this record and marks S15 merged.
- Story 16 specified: the loop must recognize scrape exit 3 without retrying.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
