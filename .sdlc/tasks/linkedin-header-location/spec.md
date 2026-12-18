---
id: spec-linkedin-header-location
status: complete
created: 2026-12-18
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 12"
delivered:
  - "#284"
---

# Specification: Read LinkedIn location from the job-ad header

## Context

LinkedIn search cards can show a generic country while the guest job-posting page
has a more specific location in its top-card flavor bullet. The existing bounded
guest-page fetch in `_fetch_linkedin_job_language` already reads the posting body
and criteria, but discards the header location. Fetching the page again only for
location would violate the request budget.

Extract the location from that same fetched page and let a single usable ad-header
place replace the card location. Preserve the existing fetch conditions and caps;
missing or ambiguous header data must leave the card value unchanged.

**Value (from the plan, unchanged):** user — LinkedIn postings show the city from
the ad itself, which is more accurate than the search card.

**BAC:** BAC-3, BAC-4, BAC-9.

**Complexity:** M.

**INVEST re-check:** I✓ — prerequisite Story 11 (#281) is merged; V(user), unchanged
from the plan; E✓ — the LinkedIn guest-page fetch, body/criteria caches, both
budget paths, and card parser were inspected; S:M — one scraper module, tests, and
one small offline fixture; T✓ — hermetic tests cover parsing, override/fallback,
and fetch-count behavior.

## Dependencies

- **Blocked by:** none. Story 11 (#281) is merged.
- **Builds on:** `_fetch_linkedin_job_language`, its `lang` and `classify` budgets,
  the per-job-ID LinkedIn caches, and `parse_linkedin_guest_api`.
- **Blocks:** Story 13, which reuses fetched page HTML for location extraction.
- **Independently deployable:** Yes. A missing or unparseable header retains the
  search-card location and the existing enrichment behavior.
- **Sibling coordination:** expose the location parser as a reusable helper for
  the it-role-classification work; rebase that implementation branch after this
  story merges.

## Architecture Approach

1. Add a focused helper that reads the job-ad location from the LinkedIn guest
   posting page's top-card flavor bullet. Do not derive a location from the body,
   related-job suggestions, page title, or other arbitrary text.
2. Invoke the helper while `_fetch_linkedin_job_language` already has the guest
   page HTML. Retain the parsed location per job ID alongside the existing body
   and criteria caches. The helper is shared/reusable and does not fetch.
3. Capture the location regardless of whether the current call uses the `lang`
   budget or the German-marker `classify` budget. A cache hit must not fetch again.
4. In `parse_linkedin_guest_api`, replace the card location only when the header
   supplies one unambiguous place. If parsing fails, is empty, or yields multiple
   alternatives, preserve the card's original location.
5. Do not change which rows trigger the guest-page request, either budget/counter,
   retry behavior, cache key, or maximum fetch count. Enrichment disabled,
   exhausted budgets, a blocked/failed fetch, and expired postings must not cause
   an additional request.
6. Preserve current row shape and transient-data behavior. The extracted value
   feeds the existing location normalization and ranking path; do not add fields
   to persisted output or change normalization/geocoding.
7. Keep parsing resilient: malformed or unfamiliar guest-page markup yields no
   header location and never raises from the location helper.

## Files to Modify / Create

| File Path | Change Description | Purpose |
|---|---|---|
| `.github/scripts/scrape_jobs.py` | Add reusable guest-header location extraction; cache it during the existing fetch; use it to override a card location only when unambiguous | Implement BAC-3/4 without extra requests |
| `.github/tests/test_scrape_jobs.py` | Add focused mocked tests for helper parsing, override/fallback, both budget paths, and fetch counts | Verify behavior and cap preservation |
| `.github/tests/fixtures/linkedin_guest_location.html` | Add a trimmed guest posting page with one top-card location and unrelated body/suggestion locations | Exercise extraction offline |

No workflow, source configuration, ranking, or normalization changes are required.

## Data and Contract Mappings

| Input | Accepted source | Result |
|---|---|---|
| LinkedIn guest posting page with one top-card place | Top-card flavor bullet | Use that place instead of the card location |
| Guest page with missing/unknown top-card markup | None | Retain card location |
| Guest page whose location text expresses alternatives or cannot be parsed as one place | None | Retain card location; do not choose arbitrarily |
| Guest page with a valid header and different locations in body/suggestions | Top-card flavor bullet only | Ignore body and suggestion locations |
| Enrichment disabled, cap exhausted, cache hit, or fetch failure | No new request | Preserve existing location and fetch behavior |

`_fetch_linkedin_job_language` owns the existing network fetch and caches the
parsed header per LinkedIn job ID. `parse_linkedin_guest_api` applies that cached
candidate to the output row. Existing downstream location normalization remains
authoritative for display fields and coordinates.

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|---|---|---|---|---|
| `test_linkedin_header_location_parsed` | CT / Functional | The offline guest-page fixture yields the single location from the top-card flavor bullet, not body/suggestion text | Missing or unrelated page text is used as the ad location | BAC-3 |
| `test_header_single_place_overrides_listing` | CT / Functional | A parsed single header place replaces a different location on the search card | A less specific or incorrect card location wins | BAC-4 |
| `test_unparseable_header_keeps_listing_location` | CT / Non-Functional | Empty, malformed, or multiple-place header data leaves the card location unchanged | The parser invents or arbitrarily selects a place | BAC-4 |
| `test_linkedin_header_adds_no_fetches` | CT / Non-Functional | Header capture shares the existing request for both `lang` and `classify` budget paths; disabled/enforced-cap cases add no fetch | Location enrichment increases request count or bypasses a cap | BAC-9 |

All HTTP calls must be mocked. Include a cache-hit assertion so a repeated job ID
does not issue another request.

## Blast Radius

- **Direct files:** `scrape_jobs.py`, `test_scrape_jobs.py`, and one trimmed guest-page fixture.
- **Producer:** `_fetch_linkedin_job_language` populates transient per-job-ID data;
  `parse_linkedin_guest_api` selects the output location.
- **Downstream consumers:** the existing normalization, scoring, and ranking
  pipeline receives the selected location without contract changes.
- **External calls:** no new fetch is introduced. Existing `SCRAPER_LINKEDIN_LANG_ENRICH`,
  `SCRAPER_LINKEDIN_LANG_ENRICH_MAX`, and `SCRAPER_LINKEDIN_CLASSIFY_MAX` remain authoritative.
- **Regression risk:** malformed/unrecognized markup keeps the listing location,
  preferring existing behavior over an unsupported extraction.

## Security Surface

- **New attack surface:** none; use the existing configured guest-page request.
- **Untrusted input:** guest-page HTML. Parse text as data only; never interpret or
  execute page content.
- **URL handling:** no changes to job-ID extraction, endpoint construction, or fetch policy.
- **Data sensitivity:** public job-ad location only.
- **Auth/authz changes:** none.

## Out of Scope

- Additional LinkedIn page requests or changes to existing caps/retries.
- Extracting locations from descriptions, related-job cards, search-result prose,
  or general page text.
- Choosing among several alternative places.
- Changes to location normalization, geocoding, ranking, or persisted schema.

## Delivery

- Implemented in PR #284, merged as `ebcbebb3cada0fb151d0683ffe434350f0dd3d8a`.
- Review follow-ups expanded ambiguity detection to slash, semicolon, pipe,
  middle-dot, bullet, `and`/`or`, and ampersand separators. NFKC normalization
  also catches compatibility forms such as fullwidth ampersand.
- Local full pytest, focused scraper tests, Ruff, and PR CI checks passed.
