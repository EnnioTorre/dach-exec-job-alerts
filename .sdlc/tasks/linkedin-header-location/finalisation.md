## Finalisation Summary

### Delivery

- Story 12 implementation PR #284 merged at `ebcbebb3cada0fb151d0683ffe434350f0dd3d8a`.
- LinkedIn's top-card flavor location is parsed and retained alongside existing
  guest-page body/criteria data; it overrides the card location only when it is
  unambiguous.
- The parser runs during the existing language/classification fetch, preserving
  both budgets and adding no requests.

### Review Outcome

Review identified that alternative places separated by middle dot or bullet could
pass the initial ambiguity guard. Follow-up fixes added those separators, ampersand,
and NFKC normalization, with tests for regular and compatibility-form ampersands.
Ambiguous headers leave the search-card location unchanged.

### Validation

- Focused scraper tests and the full local pytest suite passed.
- Ruff and `git diff --check` passed.
- PR CI passed: unit tests, secret scan, and Ruff advisory check.
- Implementation stayed within the repository's 200-line and three-code-file limits.

### Spec Deviations

- None outstanding.

### Artifact Updates

- **Plan:** Story 12 marked merged with PR #284 and this finalisation record linked.
- **Spec:** marked complete with PR #284 recorded.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
