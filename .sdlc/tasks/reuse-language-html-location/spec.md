---
id: spec-reuse-language-html-location
status: specified
created: 2026-12-18
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 13"
---

# Specification: Reuse fetched page HTML for location enrichment

## Context

Generic job-page language enrichment and location enrichment currently keep
separate per-URL caches. When both stages need the same posting page, the scraper
can fetch that URL twice: language enrichment runs in a board parser, while
location enrichment runs later after deduplication.

Use one per-run cache for fetched page HTML so the later stage can extract the
posting's JSON-LD location from the already-downloaded document. This should make
the same URL fetch at most once while preserving each stage's eligibility,
disable switch, and request cap for URLs not already fetched.

**Value (from the plan, unchanged):** user — more postings get a location from
their own ad at no extra request cost.

**BAC:** BAC-3, BAC-9.

**Complexity:** S.

**INVEST re-check:** I✓ — prerequisite Story 12 (#284) is merged; V(user), unchanged
from the plan; E✓ — both per-URL caches, their independent caps, and pipeline
ordering were inspected; S:S — one scraper module and focused tests, no new
fixture required; T✓ — hermetic tests cover shared-HTML location extraction and
the exact one-fetch guarantee.

## Dependencies

- **Blocked by:** none. Story 12 (#284) is merged.
- **Builds on:** `_fetch_job_page_language`, `_fetch_job_page_location`, their
  per-run caches and caps, and Story 11's JSON-LD URL-matched location reader.
- **Blocks:** Story 14, which uses own-title evidence from fetched posting pages.
- **Independently deployable:** Yes. A cache miss continues to use the current
  bounded fetch behavior; a cached page only avoids duplicate work.

## Architecture Approach

1. Introduce a shared per-run page-HTML cache keyed by the exact URL used for
   `fetch`. It stores the fetched response text, including an empty result for a
   failed request so another stage does not immediately retry the same URL.
2. Both `_fetch_job_page_language` and `_fetch_job_page_location` consult this
   cache before making a request. A cached response is parsed by the requesting
   stage using its existing language or location extraction rules.
3. Only a cache miss may call `fetch`. Before that call, the requesting stage
   continues to honor its existing enabled flag, eligibility, cap, and retry
   settings. Cache hits consume no additional fetch budget.
4. If language enrichment is disabled or its cap is exhausted, it must not fetch
   or populate the shared cache; a later eligible location-enrichment call may
   still fetch under its own existing cap. The converse applies when location
   enrichment is disabled or its cap is exhausted.
5. Cache fetched HTML once, even when it is empty, so a failed network attempt
   cannot trigger a duplicate request from the other stage in the same run.
   Preserve each stage's existing result-cache behavior and failure return value.
6. Preserve `_is_search_or_category_result`, JSON-LD posting-URL matching,
   normalization, row shape, both environment switches, retries, and configured
   cap values. No additional external request may be introduced.
7. Keep the shared cache process-local and transient; do not persist fetched HTML
   or add fields to job rows or output files.

## Files to Modify / Create

| File Path | Change Description | Purpose |
|---|---|---|
| `.github/scripts/scrape_jobs.py` | Add a shared per-run HTML cache and use it in the language and location page readers | Reuse existing responses and prevent duplicate requests |
| `.github/tests/test_scrape_jobs.py` | Add focused mocked tests for location extraction from cached language HTML and one-fetch behavior | Verify BAC-3 and BAC-9 |

No fixture, workflow, source configuration, ranking, or normalization changes are required.

## Data and Contract Mappings

| Scenario | Fetch source and budget | Result |
|---|---|---|
| Language reader fetches a URL, then location reader requests it | One language-stage fetch; location reads cached HTML | Location reader applies Story 11's JSON-LD match and returns the posting location |
| Location reader fetches a URL, then language reader requests it | One location-stage fetch; language reads cached HTML | Language reader applies its existing language detection |
| URL absent from shared cache and caller is enabled/eligible/within cap | Caller performs its existing fetch | Response is cached and parsed by that stage |
| Caller is disabled, ineligible, or past its cap | No fetch and no cache entry created by that skipped call | Other stage may still fetch under its own existing rules |
| Shared fetch fails | Empty result cached for this run | Both stages return their existing no-result behavior; no second request |

The shared cache stores raw HTML only. `_PAGE_LANG_CACHE` and
`_PAGE_LOCATION_CACHE` remain result caches for their respective derived values.

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|---|---|---|---|---|
| `test_location_read_from_language_step_html` | CT / Functional | A page fetched and cached by language enrichment supplies the matched JSON-LD location to location enrichment without another `fetch` | Duplicate fetch or failure to reuse the existing posting page | BAC-3 |
| `test_no_second_fetch_for_language_step_url` | CT / Non-Functional | Calling both readers for the same eligible URL makes exactly one mocked HTTP request and respects existing cache-hit behavior | Request volume increases when both stages need one URL | BAC-9 |

Tests must mock `fetch`; no live HTTP is permitted. Also cover an empty/failed
cached fetch so the second reader does not retry the same URL, and retain existing
tests proving disabled/capped stages do not fetch.

## Blast Radius

- **Direct files:** `scrape_jobs.py` and `test_scrape_jobs.py`.
- **Producers/consumers:** the language and location readers share raw page HTML;
  their existing result caches and output contracts remain separate.
- **External calls:** requests can only stay the same or decrease. Existing
  `SCRAPER_PAGE_LANG_ENRICH_MAX` and `SCRAPER_PAGE_LOCATION_ENRICH_MAX` remain
  authoritative on cache misses.
- **Regression risk:** exact-URL cache keys will not reuse responses across URL
  variants. This is deliberate to avoid conflating distinct resources.

## Security Surface

- **New attack surface:** none; the same already-configured URLs are fetched.
- **Untrusted input:** fetched job-page HTML remains data parsed by existing
  helpers and is never executed.
- **Data retention:** HTML remains in memory for the current process only.
- **URL handling/auth:** unchanged.

## Out of Scope

- Changing fetch caps, eligibility, retries, or stage enablement.
- Cross-run or persistent caching of HTML.
- Changing language detection, location parsing, search/category guards,
  URL-matching behavior, normalization, geocoding, or ranking.
