## Finalisation Summary

### Delivery

- PR #267 merged first at `064c0e90324269fe192bf670639a2da93102fe5c`, adding the version-2 location-cache envelope and version/migration tests.
- PR #264 then merged at `16275fa872f1cd4e991498cf26b82a7cd441b279`, adding fail-loud retries, `GeocodeUnavailable` propagation, no-cache-on-failure behavior, ADR scope, and resolver/rank integration coverage.
- The superseded test-only PR #265 was closed after its tests were moved into the behavior PR; cache envelope tests remained with cache code in #267.

### Review Outcome

PR #264 review found no blockers and two warnings:

1. **Stale resolver comment:** the module comment incorrectly stated that every failure returns `None`. Updated to distinguish persistent failures from unknown/miss behavior before merge.
2. **Acceptance coverage split:** the initial follow-up placed tests in a separate test-only PR, contrary to the team convention that tests ship with the behavior they verify. Retry/response classification, legitimate-miss, budget-skip, and rank exit-code coverage were moved into #264. Cache-version behavior and its tests shipped together in #267. The final stack remained within the 200-changed-line limit per PR.

Both warnings were addressed. CI passed for both merged PRs: unit tests, Ruff, and secret scan. The full local pytest suite and targeted Ruff checks passed after the final changes.

### Spec Deviations

- None outstanding. The implementation uses the existing rank CLI mapping and keeps scrape-loop exit-code orchestration in later Stories 15 and 16, as specified.

### Artifact Updates

- **Plan:** Story 10 delivery status updated to merged.
- **Spec:** marked complete with the delivery PRs recorded.
- **ADR:** ADR-0002 scope includes address-details location lookups.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
