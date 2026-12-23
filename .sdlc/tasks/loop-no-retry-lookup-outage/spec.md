---
id: spec-loop-no-retry-lookup-outage
status: specified
created: 2026-12-23
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 16"
---

# Specification: Validation loop does not retry a lookup outage

## Context and Value

Story 15 (#294) is merged. The scrape CLI now exits 3 for
`GeocodeUnavailable`. `test_scraper_loop.main` already aborts on a rank
subprocess's exit 3, but retries every nonzero scrape exit. That repeats requests
to an unavailable Nominatim service.

**Value:** user - fail fast without re-hammering the public location service.
**BAC:** BAC-18 (loop).
**Complexity:** S.
**Dependencies:** Story 15 (merged).
**Independently deployable:** Yes.
**INVEST:** I - prerequisite merged; V - fail-fast behavior; E - scrape and rank
branches and workflow inspected; S - loop script and tests; T - mocked subprocess
results, exact call-count assertions and workflow gating verification.

## Architecture Approach

1. Immediately after logging the scrape subprocess output, check
   `rc == EXIT_GEOCODE_UNAVAILABLE` before the generic `rc != 0` retry branch.
   Log that scrape hit a geolocation outage and is aborting without retry;
   return the same code (3).
2. Reuse the constant already imported from `rank_jobs`. Story 15 tests enforce
   equality of scrape and rank codes. Do not add another constant.
3. Preserve retries for other scrape failures, existing rank-outage handling,
   validation thresholds, successful-output fast path and SSL fallback behavior.
4. Keep the existing CLI `raise SystemExit(main())`. The workflow's validation
   step is not `continue-on-error`; downstream publication must stay gated on
   successful validation. No workflow change is expected.

## Files to Modify

| File | Change |
|---|---|
| `.github/scripts/test_scraper_loop.py` | Abort immediately on scrape exit 3; update module documentation |
| `.github/tests/test_scraper_loop_validate.py` | Regression and workflow-gating assertions |

Within 200 changed lines and three code/test files. No changes to scraping,
ranking, geocoding, source registry, credentials or budgets.

## Contracts

| Subprocess result | Required outcome |
|---|---|
| Scrape exits 3 on first attempt | Return 3 after exactly one scrape call; no rank or validation call; no further attempt |
| Scrape succeeds, later retry exits 3 | Stop at that attempt; no subsequent rank or retry |
| Other nonzero scrape exit | Preserve retry count; later successful scrape can proceed to rank and validation |
| Rank exits 3 | Preserve immediate abort |
| Existing artifacts already validate | Preserve read-only success fast path |

A stale artifact must not turn a failed re-scrape into a successful pass.
The existing already-valid-artifact fast path is intentionally unchanged.

## Verification Criteria

| Test | Type | Required assertions | BAC |
|---|---|---|---|
| `test_loop_does_not_retry_scrape_location_outage` | CT / Functional | With attempts >1 and missing/invalid artifacts, mocked scrape returns 3; main returns 3, exactly one scrape call, no rank/validate-after-scrape calls, explicit abort message | BAC-18 |
| `test_loop_still_retries_other_scrape_failures` | CT / Functional | A generic scrape error followed by success proceeds to rank and validation; persistent generic failures exhaust configured attempts and return 1 | BAC-18 |
| `test_location_outage_fails_run_no_digest` | SIT / Acceptance | Drive the loop CLI with mocked scrape exit 3 and stale invalid artifacts; SystemExit is 3 and no rank follows. Inspect workflow structure to verify validation fails the job and publication has no unconditional/continue-on-error bypass | BAC-18 |

Reuse existing rank-outage and fast-path tests. Include an outage on a later
attempt to verify that earlier progress cannot mask it. Mock all subprocesses,
HTTP and artifact paths; do not launch live scraping or publish a real issue.
The SIT is an offline loop-entrypoint/workflow-contract check, not a live Actions run.

## Security Surface and Blast Radius

No new network or credential surface. The change reduces retry traffic.
Only the loop's scrape-outage branch changes. Errors remain explicit and nonzero;
no fabricated data or success fallback is introduced.

## Out of Scope

- Story 17 lookup budget and cache warm-up input.
- LinkedIn header recovery follow-up (Story 18, docs PR #296).
- Changing the valid-artifact fast path or other retry policies.
