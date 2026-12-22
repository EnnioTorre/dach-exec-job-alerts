## Finalisation Summary

### Delivery

- Story 14 implementation PR #289 merged as `ad0efb2`.
- When a row's header resolves to a foreign country, `_normalize_locations` now reads the
  places listed in the job's **own** title (`_own_title_places`) and resolves them with
  `normalize_location`. The result is used only if it lands in geography; otherwise the
  header result is kept.
- Own titles come only from the LinkedIn card title (`own_title` on the row) or from the
  single URL-matched JSON-LD posting of a page the run already fetched. The latter is read
  from `_PAGE_HTML_CACHE` by `_fetched_own_title`, so pages fetched by either the language
  or the location stage are covered with no extra request.
- Story 11's guards moved into a shared `_own_jsonld_posting` helper (search/category
  pages, exactly one URL match, title guard). Search-result titles and body text never count.

### Review Outcome

- Round 1: one blocker (own title captured only by the location stage, missing rows whose
  page the language stage had fetched) and three test warnings. All fixed.
- Round 2: 0 blockers, 3 warnings, all fixed: BAC-21 unset-location test, in-geography
  header test, and keeping geographic parentheticals such as `(Oder)` (only audience
  markers like `(m/w/d)` are stripped).

### Validation

- Full local pytest, Ruff and `git diff --check` passed; PR CI passed (unit tests, secret scan, Ruff advisory).
- PR stayed at 200 changed lines across two code/test files.

### Spec Deviations

- `_PAGE_OWN_TITLE_CACHE` (spec point 2) was dropped in favour of reading the shared HTML
  cache at normalise time; the spec was updated to match.
- The two-posting guard has no dedicated test in this PR (shared Story 11 code), to stay
  within the size limit.
- Optional trailing-slash normalisation of the cache key was not added.

### Artifact Updates

- **Plan:** Story 14 marked merged with PR #289 and this record linked; Story 15 marked specified.
- **Spec:** marked complete.
- **Open:** BAC-20 is checked after the warm-up on the first scheduled run.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
