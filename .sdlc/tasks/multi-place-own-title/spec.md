---
id: spec-multi-place-own-title
status: specified
created: 2026-12-18
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 14"
---

# Specification: Several places in the job's own title

## Context

`_normalize_locations` in `.github/scripts/scrape_jobs.py` reads only `location`.
When the job-ad header names one non-DACH place (for example `São Paulo, Brasilien`)
but the posting's **own** title lists several places
(`VP Engineering – Munich / Sao Paulo / Remote`), the row resolves to the foreign
place and `rank_jobs.py` excludes it as out of geography.

This story treats the places in the own title as genuine alternatives, so
`normalize_location` picks the DACH place closest to Vienna and the row stays in the
digest. It builds on Story 11 (JSON-LD own-ad data) and Story 13 (shared page HTML).

**Value (from the plan, unchanged):** user — the example posting stays in the digest as
`München, Bayern, Deutschland` instead of being dropped as Brazil.

**BAC:** BAC-5, BAC-16, BAC-21. (BAC-20 is checked after the warm-up, outside this PR.)

**Complexity:** M.

**INVEST re-check:** I✓ — Stories 11–13 are merged, and Story 7's containment rule is
in `main`; V(user) unchanged; E✓ — `_normalize_locations`, `normalize_location`
(already picks the in-geography candidate closest to Vienna) and the LinkedIn card
builder were inspected; S:M — one scraper module and its tests, no `locations.py`
change; T✓ — all cases are offline with mocked lookups.

## Dependencies

- **Blocked by:** none. Stories 11, 12, 13 and 7 are merged.
- **Builds on:** `_PAGE_HTML_CACHE` and the URL-matched JSON-LD posting reader in
  `_fetch_job_page_location`; `normalize_location` alternative selection.
- **Blocks:** Story 15.
- **Independently deployable:** Yes. Rows without an own title behave as today.

## Architecture Approach

1. Add a helper `_own_title_places(title)` that returns a comma-separated place list or
   `""`. It takes the segment after the last ` – `, ` - ` or ` | ` separator, splits it on
   `/`, drops empty parts and non-place tokens (`Remote`, `Hybrid`, `m/w/d` markers,
   `(all genders)` and similar), and returns a list only when **two or more** parts remain.
2. Record the own title on the row as a transient field `own_title` (never written to
   the output, like `body_text`), and only from these sources:
   - the card title of `linkedin_api` rows;
   - the title of the single URL-matched JSON-LD posting that
     `_fetch_job_page_location` already reads, stored in a per-run `_PAGE_OWN_TITLE_CACHE`
     keyed by URL. No extra request: the HTML comes from `_PAGE_HTML_CACHE` or the existing
     capped fetch.
   - The `title` of a `google_proxy` / `search_proxy` row is never an own title, and no
     page is fetched for it by this story.
3. In `_normalize_locations`, normalize `location` as today. Only when that result is out of
   geography (`_is_out_of_geo`) and the row has an own-title place list, call
   `normalize_location` on the own-title list. Use that result only if it resolves to an
   in-geography place; otherwise keep the header result. Lookup validation, budget, the
   cache and the fail-loud behaviour are all inherited from `normalize_location`.
4. Places named only in body text never set the location (BAC-5); `body_text` is not read.
5. Pop `own_title` before output so row shape and files are unchanged.

## Files to Modify / Create

| File Path | Change Description | Purpose |
|---|---|---|
| `.github/scripts/scrape_jobs.py` | Add `_own_title_places`, the own-title capture for LinkedIn and fetched-page rows, and the override in `_normalize_locations` | Keep multi-place postings in the digest |
| `.github/tests/test_scrape_jobs.py` | Mocked tests for the three CTs below | Verify BAC-5, BAC-16, BAC-21 |

No fixture, `locations.py`, ranking, workflow or source change. Keep the PR within the
200-line / 3-file limit; if the capture for fetched pages pushes past it, ship the LinkedIn
card path first and the fetched-page path as a follow-up story.

## Data and Contract Mappings

| Scenario | Own title source | Result |
|---|---|---|
| Header foreign, LinkedIn card title `VP Engineering – Munich / Sao Paulo / Remote` | LinkedIn card title | `München, Bayern, Deutschland` |
| Header foreign, fetched page JSON-LD title lists several places incl. a DACH one | Matched JSON-LD posting title | Closest DACH place |
| Header foreign, only the Google result title lists places, page not fetched | none | Location unchanged (`—, —, —` per BAC-21 when it has none) |
| Header already DACH | any | Unchanged; the rule does not run |
| Own title has one place, or no DACH place resolves | any | Header result kept |
| Places appear only in body text | none | Unchanged (BAC-5) |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|---|---|---|---|---|
| `test_own_title_places_override_foreign_header` | CT / Functional | Foreign header plus a LinkedIn own title listing Munich / Sao Paulo / Remote yields `München, Bayern, Deutschland` | A valid DACH role is excluded as Brazil | BAC-16 |
| `test_body_text_places_do_not_set_location` | CT / Functional | Places in `body_text` never change the location | Guessing between places in ad text | BAC-5 |
| `test_search_result_title_never_decides_between_places` | CT / Functional | A `google_proxy` row title `FINN sucht VP Engineering – Munich / Sao Paulo / Remote` with no fetched page keeps its location unset | Search-result titles deciding a place | BAC-21 |

Also test `_own_title_places` on single-place, `Remote`-only and German `(m/w/d)` titles.
Tests mock `normalize_location` lookups; no live HTTP or geocoding is permitted.

## Blast Radius

- **Direct files:** `scrape_jobs.py` and `test_scrape_jobs.py`.
- **Producers/consumers:** only rows with a foreign header and a multi-place own title
  change; `rank_jobs.py` then sees an in-geography place instead of excluding the row.
- **External calls:** no new page fetches. The extra `normalize_location` call counts
  against the existing location lookup budget and only runs for such rows.
- **Regression risk:** a non-place fragment read as a place. Mitigated by the token filter
  and by `normalize_location` lookup-match validation; an unresolved list keeps the header.

## Security Surface

- **New attack surface:** none; no new URL, request or credential.
- **Untrusted input:** titles are scraped text, only split and passed to the existing
  validated lookup; never executed or interpolated into shell or queries.
- **Data retention:** `own_title` is transient and removed before output.

## Out of Scope

- Changing `normalize_location`, `locations.py`, geocoding, ranking or caps.
- Reading places from body text or search-result titles.
- Fetching new pages to find an own title.
- BAC-20 verification (`uat_location_target_after_warmup`), which runs after the
  warm-up on the first scheduled run.
