## Finalisation Summary

### Delivery

- Story 11 implementation PR #281 merged at `bb5bb6228fe51f8fc8ac48508e824b9c0bc1f058`.
- Page location enrichment now reads only the current ad's JSON-LD address and
  rejects search/category results without increasing the fetch budget.
- Added offline coverage for unrelated visible suggestions, search-result prose,
  category guards, fetch counts, and matching/ambiguous JSON-LD postings.

### Review Outcome

The PR review identified that selecting the first JSON-LD `JobPosting` could use a
related posting's location. Before merge, the reader was changed to match the
requested URL against `url`/`sameAs` and fail closed unless exactly one posting
matches. Regression coverage verifies a matching posting behind an unrelated
entry and rejects duplicate matches.

### Validation

- Focused scraper tests and the full local pytest suite passed.
- Ruff and `git diff --check` passed.
- PR CI passed: unit tests, secret scan, and Ruff advisory check.
- The implementation PR stayed within the repository's 200-line and three-code-file
  limits.

### Spec Deviations

- None outstanding.

### Artifact Updates

- **Plan:** Story 11 marked merged with PR #281 and this finalisation record linked.
- **Spec:** marked complete with PR #281 recorded.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
