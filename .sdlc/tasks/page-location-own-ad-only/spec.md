---
id: spec-page-location-own-ad-only
status: complete
created: 2026-12-18
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 11"
delivered:
  - "#281"
---

# Specification: Read location only from the job ad

## Context

The bounded page-location enrichment in `scrape_jobs.py` currently reads JSON-LD
`JobPosting.jobLocation` and then falls back to visible page elements. On pages with
related-job suggestions, the visible text can describe a different posting or city.
Separately, a job-search/category result can look like a detail page and supply a
location unrelated to an individual posting. Google-result titles and snippets are
also not evidence of the destination page's location.

Restrict enrichment to structured location data belonging to the actual job posting.
Do not increase page requests or alter the existing enrichment cap. The existing
normalization and ranking pipeline remains responsible for formatting and scoring
the selected location.

**Value (from the plan, unchanged):** user — job-ad pages give real locations instead
of "related jobs" text from other cities.

**BAC:** BAC-3, BAC-9, BAC-13, BAC-14, BAC-15.

**Complexity:** M.

**INVEST re-check:** I✓ — prerequisite Story 4 (#244) is merged; V(user), unchanged
from the plan; E✓ — the current page reader, `parse_google_jobs`, location enrichment,
and downstream pipeline order were inspected; S:M — one scraper module, its tests,
and one small offline fixture; T✓ — hermetic tests cover the accepted JSON-LD path,
suggestion/category rejection, search-result text rejection, and page-fetch bounds.
The three implementation/test files and fixture are expected to remain within the
team's per-PR limits.

## Dependencies

- **Blocked by:** none. Story 4 (`scrape-normalize-pass`, merged in #244) supplies
  the bounded `_enrich_locations` and downstream normalization flow.
- **Builds on:** the existing `extract_jsonld_jobs`, `normalize_jsonld`, and
  `_fetch_job_page_location` helpers in `scrape_jobs.py`.
- **Blocks:** Story 12, which adds LinkedIn guest-page header location and shares
  page parsing patterns.
- **Independently deployable:** Yes. A missing or untrusted page location leaves
  the current listing value untouched; the existing normalization path continues
  to produce the standard location fields.

## Architecture Approach

1. Make `_fetch_job_page_location(url)` use only `JobPosting.jobLocation.address`
   from JSON-LD. For a `PostalAddress`, read `addressLocality`, `addressRegion`, and
   `addressCountry` in that priority and return the most specific usable location
   without dropping known hierarchy. Preserve support for the JSON-LD `jobLocation`
   object/list forms already handled by the reader. A country-only result is not a
   recovered city/region and remains subject to the existing generic-location check.
2. Remove the visible-page fallback entirely, including the `data-at` and CSS class
   selectors (`job-location`, `job-ad-location`, `location`, `ort`, `standort`,
   `place`). Page text, related-job cards, suggestions, headings, and body prose
   must never be treated as this posting's location.
3. Add a shared search/category-result guard. In `_enrich_locations`, apply the
   guard to the available row metadata before calling `_fetch_job_page_location`;
   a result that is identifiable as a search/category listing must not trigger a
   destination fetch or change the row's location. In `parse_google_jobs`, apply
   the corresponding guard to the JSON-LD `JobPosting.jobLocation` path so a
   search/category page cannot contribute its location as if it were the ad.
   The guard must distinguish a known category/search title such as
   "Aktuelle Jobs und Stellenangebote in Tirol - Stepstone" from an actual job
   title; do not reject ordinary job titles merely because they contain words
   such as "jobs" or a place name.
4. Google organic-result titles and snippets are never location sources. Preserve
   the current empty location for organic-result rows if their actual destination
   page is not fetched. Do not parse place names from the result title/snippet.
5. Keep `SCRAPER_PAGE_LOCATION_ENRICH`, `SCRAPER_PAGE_LOCATION_ENRICH_MAX`,
   URL caching, target-row eligibility, and fetch retry settings unchanged. The
   change may skip an untrusted candidate fetch, but must never add a new fetch or
   raise the configured cap.
6. Preserve current behavior when JSON-LD is absent, malformed, country-only, or
   otherwise unusable: `_fetch_job_page_location` returns `None`, and
   `_enrich_locations` leaves the row unchanged. Do not catch unrelated parser
   programming errors broadly or introduce a live-network test.
7. Leave location normalization, scoring, out-of-geography policy, and ranking
   unchanged. `parse_google_jobs` is also reused by `scrape_extra.py`; verify its
   output shape there without changing second-pass orchestration.

## Files to Modify / Create

| File Path | Change Description | Purpose |
|-----------|--------------------|---------|
| `.github/scripts/scrape_jobs.py` | Restrict page location reads to the posting's JSON-LD; add and use the search/category guard in `_enrich_locations` and `parse_google_jobs` | Implement BAC-3/13/14/15 while preserving fetch caps |
| `.github/tests/test_scrape_jobs.py` | Add focused, hermetic location-reader, page/result guard, and fetch-count tests | Verify the acceptance paths and regression boundaries |
| `.github/tests/fixtures/toptal_location_suggestions.html` | Add a trimmed fixture with one country-only Toptal job ad and unrelated location suggestions | Prove visible suggestion text is ignored without live HTTP |

No workflow, `scrape_extra.py`, ranking, or normalization changes are required.

## Data and Contract Mappings

| Input | Accepted source | Result |
|---|---|---|
| Job detail page with one structured `PostalAddress` | Its JSON-LD `JobPosting.jobLocation.address` | Recover the posting's locality, region and country as supplied |
| Toptal ad with country-only structured location plus city-bearing related-job suggestions | The ad's JSON-LD country only | No city/region recovered from suggestions; preserve the country-only location |
| Search/category result (including a category title mentioning Tirol) | None | Do not fetch it for location enrichment and do not publish its category place as the job location |
| Google organic result with Affinidi/Berlin in title or snippet and no page fetch | None | Keep location empty until normal normalization; never infer Berlin from prose |
| Missing/malformed JSON-LD or a fetch miss | None | Leave the row's existing location unchanged |

`_fetch_job_page_location` returns a candidate location string or `None`.
`_enrich_locations` is the writer of that candidate into a job row, and
`_normalize_locations` later writes standardized `location`, `display`, `place`,
`region`, `country`, and `coords` before the first-pass `jobs_raw.json` is written.

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|---|---|---|---|---|
| `test_page_location_from_jsonld_job_location` | CT / Functional | A mocked detail page with one `PostalAddress` returns its locality/region/country, without relying on visible page text | A real posting location is missed or incompletely recovered | BAC-3 |
| `test_page_suggestion_text_ignored` | CT / Functional | The Toptal fixture has a country-only ad location and visible suggestions naming San Antonio and Oberbalbach; enrichment does not replace the ad's country-only location with either city | Related-job text is mistaken for the current posting's location | BAC-13 |
| `test_search_or_category_page_yields_no_location` | CT / Functional | A Tirol search/category result is rejected before page fetch in `_enrich_locations`; corresponding JSON-LD on a category/search result is not accepted by `parse_google_jobs` | A category page's place is published as the individual job location | BAC-14 |
| `test_search_result_title_does_not_set_location` | CT / Functional | A Google organic result with "Affinidi ... in Berlin" in its title/snippet yields an empty location when the destination page is not fetched | Search-result prose creates a false location and affects geography/ranking | BAC-15 |
| `test_page_location_adds_no_fetches` | CT / Non-Functional | With the same eligible rows and cap, page-location enrichment makes no more fetches than before; specific rows, cached URLs and guarded category results add none | The accuracy improvement silently increases requests or bypasses the fetch budget | BAC-9 |

Tests must mock `fetch`; no live job-board or search-engine requests are permitted.
Include a positive near-miss where a real job title contains a location or the word
"jobs" but is not classified as a category page.

## Blast Radius

- **Direct files:** `scrape_jobs.py`, `test_scrape_jobs.py`, and the trimmed Toptal fixture.
- **Producers/writers:** `parse_google_jobs` and `_enrich_locations` produce or replace
  `job["location"]`; `_normalize_locations` transforms it to the standard display and
  structured fields before the first-pass `jobs_raw.json` write.
- **Other producer path:** `scrape_extra.py` reuses `parse_google_jobs` for AI-suggested
  search sources and merges returned rows into `jobs_raw.json`; the parser guard must
  therefore apply there too, without changing second-pass merge behavior.
- **Downstream consumers:** `pool_jobs.py`, optional `ai_pre_rank_enrich.py`,
  `rank_jobs.py`, and final `ai_enrich.py` consume or may rewrite location data.
  Rank's existing renormalization is unchanged; this story does not claim that later
  AI or second-pass writers are themselves changed.
- **External calls:** no new fetch is introduced. Existing `SCRAPER_PAGE_LOCATION_ENRICH`
  and `SCRAPER_PAGE_LOCATION_ENRICH_MAX` remain authoritative.
- **Regression risk:** removing visible selectors may leave some postings with less
  specific location when their page lacks valid JSON-LD. This is intentional; unknown
  is safer than a location copied from another posting.

## Security Surface

- **New attack surface:** none; the same already-configured destination pages are fetched.
- **Untrusted input:** job-board/search HTML and JSON-LD. Treat all text as untrusted
  data; do not execute markup or derive location from unrelated text fields.
- **URL handling:** do not broaden accepted destination URLs or fetch unvalidated
  search-result URLs. Keep the existing fetch helper and URL handling.
- **Data sensitivity:** public job-ad location fields only.
- **Auth/authz changes:** none.

| What it must do | Verified by |
|---|---|
| Ignore visible suggestion text and retain the ad's own country-only location | `test_page_suggestion_text_ignored` |
| Reject category/search page location before any extra destination fetch | `test_search_or_category_page_yields_no_location` |
| Never infer a location from untrusted search-result title/snippet | `test_search_result_title_does_not_set_location` |

## Test Data Requirements

- **Fixtures:** mocked HTTP only; a trimmed Toptal HTML fixture contains the posting's
  country-only JSON-LD and unrelated visible location suggestions.
- **Positive data:** a single `JobPosting` with `addressLocality`, `addressRegion`,
  and `addressCountry`.
- **Negative/near-miss data:** category title mentioning Tirol, actual job title that
  contains a location, Google result prose mentioning Berlin, no JSON-LD, and the Toptal
  page's unrelated suggested cities.
- **Fetch data:** URLs for one eligible detail page, one guarded category/search result,
  and a repeated cached URL; assert exact mocked call counts.

## Out of Scope

- LinkedIn guest-page header extraction (Story 12).
- Reading a location from body prose, search snippets, page titles, visible location
  selectors, employer descriptions, or related-job cards.
- Changing source discovery, job URL validation policy, location normalization/geocoding,
  ranking, AI enrichment, the page-fetch cap, or workflow order.
- Changes to `scrape_extra.py` orchestration; it only benefits from the shared parser guard.
- Live network tests or new external providers.

## Delivery

- Implemented in PR #281, merged as `bb5bb6228fe51f8fc8ac48508e824b9c0bc1f058`.
- Review finding about selecting the first JSON-LD posting was fixed before merge:
  enrichment now requires exactly one structured posting matching the requested ad URL.
- Local full pytest, focused scraper tests, Ruff, and PR CI checks passed.
