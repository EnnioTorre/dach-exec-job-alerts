## Finalisation Summary

### Delivery

- Story 17 implementation PR #300 merged as `be512197`.
- The initial scrape and validation-loop scrape now receive a location lookup
  budget of 150 by default. An optional string dispatch input
  `location_geocode_max` supports a one-off warm-up at 400.
- Rank budgets remain 60; page-fetch caps, cache paths, action and keys are unchanged.
- `docs/scenarios.md` documents the maintainer warm-up procedure, cache-save
  verification and first scheduled-run acceptance check.

### Review Outcome

- User reviewed and merged #300. No automated `/review-pr` was run.
- No outstanding review findings were reported.

### Validation

- All 21 targeted workflow/loop cases and the full local pytest suite passed.
- Offline tests cover default/override wiring, child-process inheritance,
  lookup-budget exhaustion, page-fetch caps, cached reuse and disabled enrichment.
- Ruff and `git diff --check` passed.
- CI passed on `568e80c`: unit tests, Ruff advisory and secret scan.
- Implementation: 115 added lines across three files.

### Spec Deviations

- The existing location budget reader silently falls back to 50 for invalid
  nonnumeric input. That pre-existing behavior was preserved and clarified in
  the implementation PR; the spec incorrectly implied otherwise.
- Supply decimal integer values. No new input-validation policy was introduced.

### Operational Warm-up Complete; Scheduled Acceptance Pending

- Run `52328809488` was launched on main with `location_geocode_max=400`.
  Both the initial and validation-loop scrape received 400 and passed.
- Attempt 1 failed at final own-ad verification after LinkedIn HTTP 429 retries.
  Attempt 2 passed that fetch but failed to resolve the own-ad label `Frankfurt`.
  Both attempts skipped post-job cache saving; neither satisfies warm-up acceptance.
- The short `Frankfurt` label now uses the canonical `Frankfurt am Main` lookup,
  matching Nominatim's verified city name and reusing its existing positive cache
  instead of the stale negative short-name entry. Explicit `Frankfurt (Oder)` is
  unchanged. Coordinates and region still require actual geocoder evidence.
- Repair-branch verification run `52488742288` succeeded with budget 400,
  published digest #356 and saved `geocode-cache-52488742288`.
  Its Top 15 has 15 distinct posting identities and zero unknown regions.
  This proves the repair, not BAC-20: branch-scoped caches are not a main warm-up,
  and the first subsequent scheduled-run audit remains outstanding.
- PR #355 merged as `50f00a3`, fixing the short Frankfurt label without weakening
  own-ad verification.
- Main warm-up run `52492119034` succeeded with `location_geocode_max=400`,
  published digest #357 and saved `geocode-cache-52492119034` in the successful
  post-job cache step. Both initial scrape and validation-loop scrape used 400.
  The digest contains 15 distinct posting identities, zero unknown regions,
  and no row with both city and region unknown.
- The one-off warm-up is complete. No default was changed: subsequent scheduled
  runs retain budget 150.
- BAC-20 (`uat_location_target_after_warmup`) remains unverified until the first
  scheduled run after successful warm-up supplies actual run/digest evidence.
- Increasing the geocode budget does not repair a missing LinkedIn header.

### Artifact Updates and Next Story

- Story 17 spec marked complete and the plan links this finalisation.
- Story 18 is already specified and its documentation is merged (#296).
  It is the next implementation target: recover LinkedIn posting-header
  locations for search-discovered ads, including the reported Imagetwin example.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
