---
id: spec-linkedin-page-header-location
status: complete
created: 2026-12-23
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 18"
---

# Specification: LinkedIn posting-header location for search-discovered ads

## Closeout

The Story 18 implementation merged in #302. The combined regression repair
passed [run 51389244453](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/51389244453);
the audit of [digest #339](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/339)
is recorded in the [delivery plan](../../prds/job-ad-location-accuracy/plan.md).
The original Imagetwin posting showed `Wien, Wien, Österreich` in
[digest #333](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/333).
That earlier digest is evidence for Imagetwin, not the combined acceptance run.

## Context

User report: the Imagetwin posting
<https://at.linkedin.com/jobs/view/head-of-engineering-hands-on-fullstack-at-imagetwin-4501149663>
has a visible posting-header location `Wien, Wien, Österreich`, but appears without
a location in the digest. The company link is not location evidence.

Story 12 reads the header for `linkedin_api` rows. The generic destination-page
reader used by search-discovered rows reads only URL-matched JSON-LD, so a visible
LinkedIn header is ignored when that structured data is absent or unmatched.
This gap is verified in code; the exact cause for the reported row is not yet
confirmed because live LinkedIn access returned HTTP 429.

**Value:** user - retain the posting's explicitly stated city instead of unknown
location and distance.

**BAC:** BAC-3, BAC-9, BAC-13, BAC-14, BAC-15.
**Complexity:** M.
**Dependencies:** Stories 11-15 (merged); no dependency on Stories 16 or 17.
**Independently deployable:** Yes.
**INVEST:** I - existing header helper and HTML cache; V - stated city preserved;
E - generic reader and LinkedIn parser inspected; S - one scraper and its tests;
T - offline regression fixtures and request-count assertions.

## Architecture Approach

1. Extend the generic destination-page location path to reuse
   `_parse_linkedin_header_location` on verified LinkedIn job-detail pages,
   irrespective of the row's source type. Reuse `_PAGE_HTML_CACHE`,
   `_PAGE_LOCATION_CACHE`, and the existing location-stage fetch cap.
2. Validate the parsed hostname against LinkedIn-owned domains and the path
   against `/jobs/view/<id>` or `/jobs/view/<slug>-<id>` before accepting a header.
   Reject lookalike hosts, company pages, search/category pages and recommendation
   cards. A header must belong to the requested posting, not another job.
3. Prefer a valid single-place posting header to JSON-LD for this LinkedIn path;
   absent or ambiguous headers retain the existing own-posting JSON-LD fallback.
   Do not relax the shared JSON-LD URL-matching guards for other providers.
4. Keep `_enrich_locations`' existing scope: recover empty or country-only
   locations; leave rows with a specific location unchanged. Use the existing
   location normalizer for display, coordinates and distance; never infer Wien
   from a company URL, body prose, search-result title or this fixture's job ID.
5. No unbounded retries or extra fetch on an HTML-cache hit. Preserve disabled
   enrichment, fetch-failure and exhausted-cap behavior. Geocoding outages must
   still propagate to scrape exit 3; legitimate misses stay unknown.

## Files to Modify

| File | Change |
|---|---|
| `.github/scripts/scrape_jobs.py` | Wire the existing LinkedIn header reader into generic page-location enrichment with own-ad validation |
| `.github/tests/test_scrape_jobs.py` | Offline regression, negative cases, cache and cap tests |

Stay within the 200-line / three-code-file limit. No ranking, source registry,
provider credentials, geocoding budget or workflow changes.

## Verification Criteria

| Test | Type | Required assertions | BAC |
|---|---|---|---|
| `test_search_discovered_linkedin_header_location` | CT / Functional | An empty-location search row for the Imagetwin slug URL, with mocked own-page HTML and no JSON-LD, becomes `Wien, Wien, Österreich` after enrichment and normalization; mocked lookup supplies Vienna coordinates | BAC-3 |
| `test_linkedin_header_reuses_language_stage_html` | CT / Non-Functional | Real language-stage reader caches the page; generic location enrichment consumes it; exactly one mocked fetch across both stages | BAC-9 |
| `test_linkedin_page_header_requires_own_ad` | CT / Functional | Numeric and slug job URLs accepted; company/search pages, lookalike hosts, mismatched posting identity and recommendation-only headers rejected | BAC-13, BAC-14 |
| `test_linkedin_header_fallback_and_specific_location` | CT / Functional | Valid header preferred to conflicting JSON-LD; missing/ambiguous header retains valid own-ad JSON-LD fallback; existing specific listing location unchanged | BAC-3 |
| `test_linkedin_page_location_respects_caps_and_failures` | CT / Non-Functional | Disabled stage fetches nothing; uncached capped page fetches nothing; cached page adds no request; empty/blocked fetch yields no invented location | BAC-9 |
| `test_linkedin_search_title_and_company_never_set_location` | CT / Functional | Title/body/company link mentioning Wien with no own header or valid JSON-LD leaves the location unknown | BAC-13, BAC-15 |

All HTTP and geocoding must be mocked. The sample fixture represents the reported
header, not a claim that the live page was successfully captured. During
implementation, trace the actual digest row/source if available to distinguish
extraction failure from fetch blocking or exhausted geocoding budget.

## Security Surface and Blast Radius

Untrusted HTML and URLs are parsed only. Header acceptance must not allow
arbitrary hosts or unrelated page content to provide location evidence. No new
fetch destinations, credentials or network bypasses. Generic non-LinkedIn
JSON-LD behavior and LinkedIn API-card behavior must remain unchanged.

## Out of Scope

- Bypassing LinkedIn HTTP 429, changing provider strategies or fetch budgets.
- Story 16 no-retry wiring and Story 17 budget/warm-up.
- Filling locations from company headquarters or search-title guesses.
