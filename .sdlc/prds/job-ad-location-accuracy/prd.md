---
id: prd-job-ad-location-accuracy
status: closed
created: 2026-11-12
updated: 2026-12-29
phase: closeout
author: "EnnioTorre"
---

# PRD: Accurate Job Location: Keep the Stated City, Read It from the Job Ad, Never Invent It

## Delivery closeout

All implementation stories are delivered on main. Story 18 and the regression
repair were finalised through #345; follow-up publication handling merged in
#351. See the [delivery plan](plan.md) for the successful published-digest audits.
The delivery backlog is closed. Story 9's country-aware state-alias follow-up
merged in #354. Story 17's main budget-400 warm-up succeeded in run `52492119034`,
published #357 and saved its main-scoped cache. Only the first subsequent
scheduled-run BAC-20 check remains an operational follow-up; delivery closure
does not report that future audit as complete.

## Problem / Opportunity

The [standardized-job-location](../standardized-job-location/prd.md) work gave every posting a
`place, region, country` location. The [it-leadership-search-yield](../it-leadership-search-yield/plan.md)
work let LinkedIn and Google rows reach ranking. The first digests after both
([#154](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/154), 2026-11-11) show that the location is
often **less specific than the job ad says, or plainly wrong**. This also skews the distance-from-Vienna score.

Evidence from run [43088662099](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43088662099)
(2026-11-11, 599 rows reached the pool stage):

| Digest #154 row | Job ad says | Digest shows | What happens |
|---|---|---|---|
| blackshark.ai, [Software Engineering Manager - Control Plane](https://at.linkedin.com/jobs/view/software-engineering-manager-control-plane-at-blackshark-ai-4471828567) | **Graz**, Steiermark, Österreich | `—, Steiermark, Österreich` | The city is in the listing but is discarded during normalization, because the region's centre is nearer Vienna than Graz. The same posting showed `Graz, Steiermark, Österreich` in [#109](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/109). |
| Impala Search, [Head of Engineering (CTO Scope)](https://de.linkedin.com/jobs/view/head-of-engineering-cto-scope-at-impala-search-4487616617) | **Hamburg**, Deutschland | `—, —, Deutschland` | City discarded. The row is **scored as 538 km from Vienna (the centre of Germany) instead of 743 km (Hamburg)**, so it ranks higher than it should. |
| Toptal, [Chief Technology Officer](https://at.linkedin.com/jobs/view/chief-technology-officer-at-toptal-4467422676); onhires, Hands-on CTO | Toptal: **`Österreich`** (country only) | `Oberbalbach, Baden-Württemberg, Deutschland` | The page-location step reads unrelated text from LinkedIn's public job page: suggestions such as "Chief Technology Officer in San Antonio, TX", which LinkedIn shows because the GitHub runner is hosted in the US. The trailing `TX` is then turned into a German village. This replaces the ad's real location. |
| Cache entries (persisted across runs) | `remote`, `Germany (hybrid)`, `bundesweit`, `Home-Office` | `Saarbrücken`, `Guntersblum`, `Berlin`, `Köln` | Non-place text is turned into specific, invented places. |
| Wien / Hamburg / Berlin rows | City-states | `Wien, —, Österreich`, `Hamburg, —, Deutschland` | Region shown as unknown although the city *is* the region. |

Across the run, **27 rows show an invented place**:
- 21 Oberbalbach (10 LinkedIn, 11 Google);
- 5 Saarbrücken (job boards, from `remote`);
- 1 Berlin (from `bundesweit`).

Two of them, Toptal and onhires, reached the ranked top 20.

Coverage gaps across all 599 rows:

| Source family | Rows | Place unknown | Region unknown | Of which city-states (region only) |
|---|---:|---:|---:|---:|
| LinkedIn | 203 | 77 | 113 | 50 |
| Google (search results) | 162 | 149 | 150 | 1 |
| Job boards | 234 | 34 | 111 | 82 |
| **Total** | **599** | **260 (43%)** | **374 (62%)** | **133** |

Further causes found while refining:
- **Search/category pages.** 53 of the 162 Google rows are search or category pages, not postings, for example
  "57 Jobangebote für Cto in Österreich" or "Jobs und Stellenangebote in Tirol - Stepstone". They have no job-ad
  location at all.
- **Lookup budget.** The per-run location-lookup budget (50) runs out. Places beyond it stay unknown, or the
  wrong part wins: `Niederhasli, Zürich, Schweiz` shows `Zürich`.
- **Failed lookups.** A failed lookup (e.g. a timeout for `Höxter`) is stored as "no such place" and stays
  unknown in every later run.

Content the run **already** fetches is larger than the 56 LinkedIn posting bodies that are kept:
- up to 60 LinkedIn job-posting pages;
- up to 40 page-location fetches for country-only or empty rows, including Google rows;
- up to 80 page fetches for language.

Consequences for the reader and the ranker:
- The digest hides the city the job ad clearly states, so the reader cannot judge relevance.
- Distance scoring is distorted in both directions. Hamburg, Genf and Salzburg postings look closer than they
  are, and invented places give postings a DACH score that the ad does not support.
- An invented place looks exactly like a real one. This breaks accepted
  [ADR-0002](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md): never invent a value,
  and record "unknown" as unknown.

### Bug fixes added 2026-12-03 (Vienna funnel analysis)

Added at the user's request after tracing all 518 rows of run
[47029610844](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47029610844) (2026-12-03). Only 2 of
57 Vienna-area postings reached the digest. Four bugs, delivered with this PRD:

| # | Bug | Evidence (run 47029610844) | Effect |
|---|---|---|---|
| F1 | **Unknown location scores like a nearby one.** An unknown distance scores 2.4, between the 450–700 km band (2.8) and the 700–900 km band (2.2). | After rank's re-normalization, 43 of 200 pool rows have no location. 22 of them pass the role filter and score **4.1**, including CTO postings in Denver, Chicago, Dublin and San Francisco. 3 reached the top 20. | Postings with no location outrank real DACH postings: Hamburg (4.0), and German Vienna postings once English-first ordering applies. |
| F2 | **The pool is cut before the role filter.** `pool_jobs.py` keeps the top 200 by score; the role filter runs only at rank. | 111 of the 200 pool places go to rows that then fail the filter. 39 rows that would pass are cut, e.g. "CTO bei WeGait — Wiener Neustadt" (≈50 km from Vienna) and "Leiter Fachbereich Software Engineering". | Relevant postings never reach ranking. |
| F3 | **karriere.at rows get the search-page link.** The parser takes the card's first link, which is sometimes the location link (`/jobs/wien`). | 4 rows share `https://www.karriere.at/jobs/wien`. The AI step marked "Technische Leitung (CTO)" (BOE) `url_quality=listing` and rejected it. | Wrong digest link; the posting is rejected; different postings collide on one URL. |
| F4 | **StepStone sources often return nothing, silently.** | `stepstone_at_cto` times out 3× on the runner. The brand-wide breaker (added on purpose in #186) then skips `stepstone_at_hoe` and `stepstone_de_hoe`. Intermittent: 11 of the last 14 successful runs got 0 rows; 3 got 25 rows per source. On the runner `.at` and `.de` succeed or fail together. The log only says "fetch failed". | Three configured DACH board sources contribute 0 rows on most days, and the reader is not told. |

## Value Propositions

### User Value
The digest shows the location the job ad actually states, down to the city, so the reader can judge each role
at a glance. A location shown is never invented.

### Technical Value
Distance-from-Vienna scoring works on the place the posting is really in. The same posting always gets the same,
correct location score. Out-of-geography postings are recognised as such instead of being disguised as DACH
places. A location-lookup outage fails the run instead of silently hiding cities forever.

## Goals

- When a listing or job ad states a full location (`city, region, country`), the digest shows that city, and
  distance is computed from that city, not from the region or country centre.
- When the listing lacks a city or region, but a job-ad page the pipeline **already fetches** states one place,
  that place is used. It gives at least the region and country, and the city when stated.
- No place is ever invented. Text that is not a place (`remote`, `Home-Office`, `bundesweit`,
  `Europäische Union`, `Germany (hybrid)`) and text that is not the posting's own location (page suggestions)
  is never shown or scored as a specific place. It is either recognised as out of geography or left as unknown.
- City-states show the city as their region: `Wien, Wien, Österreich`, `Berlin, Berlin, Deutschland`,
  `Hamburg, Hamburg, Deutschland`.
- **Target (user decision, 2026-11-12):** on a run comparable to 2026-11-11, **zero invented places** and
  **region unknown ≤ 40% of rows**, with no extra job-page fetches.
  - Projection: about 212 of 599 rows (≈35%) and place unknown about 220 of 599 (≈37%).
  - Baseline: 374 rows (62%) and 260 rows (43%).
  - See the Solution's projection table.
- **Bug fixes (2026-12-03):**
  - a posting with no known location is ranked as the farthest distance band, never above a known DACH posting of
    the same language and role fit (F1);
  - the pool holds only rows that pass the deterministic role filter (F2);
  - every karriere.at row links to its own posting (F3);
  - a blocked source is reported with the postings it collected before the block, and a timeboxed spike finds out
    whether StepStone can be reached reliably from the runner (F4).

## Constraints

- **No extra job-page fetches (user decision).** Location may only be read from content the pipeline already
  retrieves:
  - the LinkedIn job-posting endpoint (≤60 per run, `SCRAPER_LINKEDIN_LANG_ENRICH_MAX`);
  - the bounded job-page fetches for country-only or empty rows (`SCRAPER_PAGE_LOCATION_ENRICH_MAX`,
    default 40);
  - the bounded job-page fetches for language (`SCRAPER_PAGE_LANG_ENRICH_MAX`, default 80).

  The number of job-page requests per run must not increase. Location **lookups** (Nominatim) are not job-page
  fetches. They get their own budget (next constraint).
- **Location-lookup budget (user decision).** The scrape-stage lookups get their own knob, as `shared.md`
  requires: `LOCATION_GEOCODE_MAX` set explicitly in the scrape step, raised from the 50 fallback to **150
  per run**.
  - ADR-0001 / OSMF Nominatim policy still applies: ≤1 req/s and results cached across runs.
  - Ranking keeps its own `RANK_GEOCODE_MAX` / `POOL_GEOCODE_MAX`.
- **ADR-0002 for location lookups (user decision).** A location lookup that fails (timeout, connection error,
  HTTP 5xx/429) is retried with spacing, and the run fails if it still fails.
  - A failed lookup is **never** stored as "unknown".
  - A legitimate "no match" (`200` with no result) stays unknown.
  - Lookups disabled by the operator (`RANK_GEOCODE=false`) degrade to unknown.
  - The policy must hold end to end: the scrape stage, the validation loop (which today retries a failed scrape)
    and the workflow.
- **Search-result text is not a location source (user decision).** The Google/SearXNG result title and snippet
  are **not** used to set a location.
- Standard display format unchanged: `place, region, country` in German-market local form with the `—`
  placeholder, as defined by standardized-job-location.
- Ranking formula unchanged. Distance tiers are unchanged by this PRD, **except the unknown-distance score, which
  drops from 2.4 to 1.8, the farthest band (F1, user decision 2026-12-03)**. Sibling
  [configurable-score-weights](../configurable-score-weights/prd.md) may move them into config. Apart from F1, only
  the accuracy of the location input changes.
- Existing conventions: parsers never raise; tests mock all network (no live LinkedIn, boards or Nominatim);
  config is validated at load time and in CI; documented invariants are reconciled in the same PR.
- Team delivery model ([shared.md](../../custom-extensions/shared.md)): trunk-based, PRs ≤200 changed lines and
  ≤3 files, Conventional Commits.

## Anti-Goals

- **No fallback to the search query's location (user decision).** A posting found by a Graz-targeted search is not
  assumed to be in Graz. No location is taken from a search or category page ("Jobs in Tirol").
- **No location from search-result titles or snippets (user decision).**
- No new job-page fetches or raised fetch caps to recover locations.
- Not representing remote/hybrid postings. That stays out of scope as in standardized-job-location. This PRD only
  ensures such text is never turned into a place.
- Not extracting locations from free-text description phrases (`Standort:`, `based in`). Measured on the run:
  at most 1 of 9 matches was a usable single job place; the others named the company seat or several places.
- Not role classification, configurable ranking weights, or the AI-enrichment connection. These are sibling PRDs
  (see Consistency Notes). F2 moves the **existing** role filter earlier; it changes no filter rule.
- Not the language weight or the English-first ordering (a separate, proposed Vienna-first ranking PRD).

## Solution

**Fix how locations are resolved (delivered first), then reuse job-ad content the run already receives.** No
search-result text is used and no job-page fetch is added.

1. **Resolve a stated location as one place.**
   - `city, region, country` is treated as a single hierarchical location when the later parts contain the
     earlier one, so the most specific place wins. A later part contains an earlier one when its lookup is
     region- or country-level, or when it names the earlier place's region or country.
   - Choosing the place nearest Vienna applies only to **genuine alternatives**, e.g. `Thalheim bei Wels, Wien`.
2. **City-states.** When the lookup reports no region (Wien, Berlin, Hamburg), the city name is the region. Other
   places keep the region the lookup reports (Basel → `Basel-Stadt`).
3. **Never invent a place.**
   - Known non-place text is recognised and left unknown: `remote`, `hybrid`, `home-office`, `bundesweit`,
     `Europäische Union`/EU/EEA/EMEA/DACH.
   - A lookup result is accepted only if it really is the queried place: the returned name and type match, and it
     is an inhabited place or administrative area.
   - Non-DACH text is classified by a country-level check instead of being forced into AT/DE/CH/IT, so `London`
     or a US state code is out of geography, never a DACH town.
4. **Only the posting's own location from fetched pages.**
   - The existing ≤40 page-location fetches stop reading generic page elements (the cause of the `TX` rows).
   - For LinkedIn job URLs, those same fetches read the **job-posting header location** from the LinkedIn guest
     job-posting page instead of the public page.
   - That header is reused at no cost when the language step, or sibling it-role-classification's body fetch,
     already fetched that page.
   - For other pages, the location is read from JSON-LD `jobLocation`, reusing HTML the language step already
     fetched for the same URL rather than fetching it again.
   - Search and category pages are recognised and never yield a location.
5. **Header vs listing.**
   - A single place in the job-posting header wins over the listing.
   - If that place is out of geography but the job's own title lists several places including a DACH one (FINN:
     "Munich / Sao Paulo / Remote"), the listed places are treated as genuine alternatives. The posting is shown
     at the one nearest Vienna, not excluded.
   - **Only the job's own title counts** (decision 2026-11-12): the title on the job-ad page or on the LinkedIn
     listing card. The search-result (SERP) title never counts, consistent with decision 3.
   - For Google rows the rule therefore applies only when their job page is already fetched and its own title is
     read from that content (the page header carries the title alongside the location). Otherwise the rule does
     not apply.
6. **Failures are not unknowns (ADR-0002).**
   - Location lookups retry transient failures and then raise. Failed lookups are never cached.
   - The scrape stage exits with a distinct code, and the validation loop does not re-run a scrape that hit a
     lookup outage, mirroring the existing rank handling.
   - The persisted location cache gets a new version, so invented and failure-cached entries already stored
     (`tx`, `remote`, `höxter`, …) are discarded.
7. **Budget.** The scrape-stage lookup budget is an explicit knob set to 150 per run.
8. **One-off cache warm-up after the cache-version change** (decision 2026-11-12).
   - Once the cache-version change is merged, and before the next scheduled run, the operator starts one manual
     run (`workflow_dispatch`) with a one-off lookup budget, `LOCATION_GEOCODE_MAX` = **400**. This is supplied
     as a dispatch input that falls back to 150 when empty; scheduled runs always use 150.
   - Lookups stay spaced ≥1 s and are cached (OSMF policy).
   - Expected: **≈250 lookups, ≈4–5 minutes** extra. That is the ≈200 places the previous cache held, plus ≈25
     never looked up, plus a few country checks. At most 400 lookups, ≈7 minutes.
   - The run is a normal full run and publishes that day's digest.
   - The ≤40% target (BAC-20) applies from the **first scheduled run** after the warm-up.
9. **Bug fixes (2026-12-03).** Each fix is independent of the location work above and ships as its own small PR.
   - **F1 — Demote unknown distance.** `_distance_to_score(None)` returns 1.8, the farthest band, instead of 2.4.
     A posting whose location stays unknown then scores no higher than any known DACH posting with the same
     language and role fit.
     - The value moves into config with [configurable-score-weights](../configurable-score-weights/prd.md),
       whichever lands second.
     - Location recovery (Solution 1–5) keeps the number of unknown rows that this demotes small.
   - **F2 — Role filter before the pool.** `pool_jobs.py` keeps only rows that pass the deterministic role gate
     (the strict gate, or the relaxed gate rank uses as a shortfall fill) before building the pool. Per-family
     minimums, merit fill, pool size and the AI input bound are unchanged.
     - Rank still applies the full filter, including the AI verdicts.
     - Safe on evidence: in the 2026-12-03 run the AI step turned **no** row that failed the deterministic filter
       into a pass (0 of 200).
     - ADR-0003 is amended in the same PR (pool input = role-filtered rows).
   - **F3 — karriere.at posting link.** `parse_karriere_at` takes the card link that points to a posting
     (`/jobs/<id>`), not the first link. A card without a posting link is skipped. The parser never raises.
   - **F4 — Report blocked StepStone sources; investigate a repair.**
     - The brand-wide timeout breaker stays (user decision 2026-12-04). On the runner `.at` and `.de` fail
       together, so a per-host breaker would only add wasted timeouts.
     - Timeboxed spike: find out why StepStone reads time out on the GitHub runner (outside the runner `.at`
       returns `403 Access Denied` from Akamai) and whether a reliable route exists. Any repair is a follow-up
       story fed by the spike's findings.
     - These are the three existing, configured listing fetches; no job-page fetch is added.
     - **If a StepStone host stays blocked** (user decision 2026-12-04): keep the sources, and make the block
       visible. The run log and the source stats in `jobs_raw.json` mark the source as **blocked** (not just
       "fetch failed"). They name the host and the cause (timeout or HTTP 403), and give the number of postings
       the source collected in this run before the connection was blocked. The digest header lists each blocked
       source with that number.

**Scope:**
- Reuses:
  - `locations.py` (`normalize_location`, `_geocode_address`, persisted location cache), already used at scrape
    time and by rank's re-normalization of AI-rewritten rows, so fixes flow through pool, rank and digest;
  - the existing bounded fetches and their per-run caches;
  - the ADR-0002 retry/raise pattern and exit-code handling from `scoring.py`/`rank_jobs.py` (Story 12);
  - the Actions cache for `location_cache.json`.
- Requires new:
  - a containment-aware selection rule;
  - the city-state region rule;
  - a non-place recogniser and lookup-match validation;
  - an out-of-geography country check;
  - retry/raise and no-cache-on-failure in the location resolver, plus a scrape exit code;
  - location-cache versioning;
  - a LinkedIn job-posting header parser, shared with the language/body fetch;
  - a page-location reader limited to the posting's own location (JSON-LD or header) with a search-page guard;
  - the multi-place title rule (decision 4), reading the job's own title from already-fetched job-page content;
  - the `LOCATION_GEOCODE_MAX` scrape-step setting with a one-off `workflow_dispatch` override for the warm-up;
  - docs for the location rules;
  - bug fixes F1–F4: the unknown-distance value, a role-gate pass in the pool stage, the karriere.at posting-link
    choice, and a blocked-source report plus a StepStone reachability spike.
- Integration points:
  - `.github/scripts/locations.py`;
  - `.github/scripts/scrape_jobs.py` (`_fetch_job_page_location`, `_enrich_locations`,
    `_fetch_linkedin_job_language`, `main`);
  - `.github/scripts/test_scraper_loop.py`;
  - `.github/scripts/rank_jobs.py` (re-normalization path; outage mapping);
  - `.github/workflows/dach-exec-job-alerts.yml` (scrape env, cache version);
  - `.github/scripts/scoring.py` (`_distance_to_score`, F1); `.github/scripts/pool_jobs.py` (F2);
    `scrape_jobs.py` `parse_karriere_at`, `fetch` / `_TIMED_OUT_HOSTS` (report only) and the source stats (F3, F4);
    `.github/scripts/create_issue.py` digest header (blocked sources, F4);
  - `.github/tests/`;
  - `docs/` (building-blocks/scenarios location rules, ADR-0001 addressdetails note, ADR-0002 scope, ADR-0003
    pool input).

**External schemas/contracts:**
- [Nominatim Search API](https://nominatim.org/release-docs/latest/api/Search/): `addressdetails`, `layer`,
  `featureType`, structured `city`/`state`/`country`, `countrycodes`.
- [OSMF Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/).
- [schema.org JobPosting `jobLocation`](https://schema.org/JobPosting).
- The LinkedIn guest job-posting page `https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/<id>`: an unofficial
  HTML contract; the header location is in the top-card flavor bullet.

**Projection (run 43088662099, 599 rows):**

| Change | Region unknown | Place unknown | Basis |
|---|---:|---:|---|
| Baseline | 374 | 260 | Counted |
| City-states get their region | −133 | 0 | Counted |
| Stated city kept (containment rule) | −24 | −36 | Counted on 188/203 LinkedIn rows replayed |
| 27 invented places become honest unknown or country-only | +26 | +27 | Counted |
| Places beyond today's budget resolved (budget 150, cache warmed once) | −23 | −23 | Counted rows with un-looked-up parts; resolution assumed |
| Header from the existing ≤40 fetches for Google→LinkedIn rows | ≈−8 | ≈−8 | Assumed; see Consistency Notes |
| **Projected** | **≈212 (35%)** | **≈220 (37%)** | Target region ≤40% (≤239 rows): **met with ≈27 rows margin** |

Without the budget raise the region figure would be ≈243 (40.6%), i.e. **the target depends on decision 2**.
Search-result titles are excluded by decision 3. They would have recovered about 27 more Google rows.

**Rationale:**
- The counts show that resolver errors, not missing text, are the main cause. The resolver fix alone recovers 36
  stated cities, 133 regions and removes all 27 invented places, with no new requests.
- Re-targeting the existing page-location fetches turns them from the source of invented places (21 `TX` rows)
  into a source of real job-ad locations without adding requests.
- Bringing location lookups under ADR-0002 closes the "a timeout hides a city forever" gap. The same fail-loud
  path already exists for ranking.

**Estimated complexity:** L. About 7 small PRs, ordered:
1. resolver (containment and city-states);
2. non-place and validation;
3. ADR-0002 plus cache version plus budget knob (with the one-off warm-up override), traced through the workflow
   and the validation loop;
4. page-location hardening and the LinkedIn header;
5. the multi-place title rule;
6. reuse of HTML from the language step;
7. docs reconciled in-PR along the way.

Plus four independent bug-fix PRs (F1–F4, each S; F4 = blocked-source report plus a timeboxed spike), which can
ship before the location work.

## Business Acceptance Criteria

**BAC-1 — The stated city is kept:**
Given the blackshark.ai posting whose listing states `Graz, Steiermark, Österreich`,
When the daily digest is produced,
Then its Location reads `Graz, Steiermark, Österreich`, not `—, Steiermark, Österreich`.

**BAC-2 — Distance is measured from the stated city:**
Given the Impala Search posting listed in `Hamburg, Deutschland`,
When it is ranked,
Then its Location reads `Hamburg, Hamburg, Deutschland`, and its location score is the one for ≈743 km from Vienna,
not for ≈538 km (the centre of Germany).

**BAC-3 — Location read from a job-ad page the run already fetches:**
Given a posting whose listing gives no city or region, and whose job-ad page the run already fetches and states
exactly one place,
When the digest is produced,
Then its Location shows at least that place's region and country, plus the city when the page states one.

**BAC-4 — The job ad's single location wins over the listing:**
Given a posting whose listing location differs from the single place stated in its job-ad header,
When the digest is produced,
Then the job ad's place is shown and used for scoring.

**BAC-5 — Several places in job-ad text are not guessed between:**
Given a job ad whose text names more than one place (e.g. "offices in Vienna, Berlin and Zurich"),
When the location is determined,
Then that text does not set the location. The listing's location stands, or the unknown parts show `—`.

**BAC-6 — Non-place text is never shown as a place:**
Given a location such as `remote`, `Home-Office`, `bundesweit` or `Europäische Union`,
When the posting is processed,
Then no town or region is shown or scored for it (no `Saarbrücken`, `Köln`, `Berlin`), and its Location reads
`—, —, —`.

**BAC-7 — A recognisable country is kept from mixed text:**
Given the location `Germany (hybrid)`,
When the posting is processed,
Then its Location reads `—, —, Deutschland`, not `Guntersblum, Rheinland-Pfalz, Deutschland`.

**BAC-8 — City-states show their region:**
Given postings in Wien, Berlin or Hamburg,
When the digest is produced,
Then their Location reads `Wien, Wien, Österreich`, `Berlin, Berlin, Deutschland` and
`Hamburg, Hamburg, Deutschland`.

**BAC-9 — No extra job-page fetches:**
Given the same sources and fetch caps,
When a daily run executes after this change,
Then the number of job-page requests is no higher than before the change.

**BAC-10 — No regression for correct locations:**
Given postings whose location was already correct before this change (e.g. comstruct
`München, Bayern, Deutschland`, GetYourGuide `Zürich, Zürich, Schweiz`),
When the new logic runs,
Then their location and location score are unchanged, and the validation-loop minimums (`TEST_MIN_*`) are still
met.

**BAC-11 — Genuine alternative places still use the closest to Vienna:**
Given a listing that offers several separate places (e.g. `Thalheim bei Wels, Wien`),
When the location is determined,
Then `Wien, Wien, Österreich` is chosen. A single `city, region, country` location is never treated as a list of
alternatives.

**BAC-12 — Non-DACH locations are out of geography:**
Given a posting located in `London, England, Vereinigtes Königreich` or `Austin, TX`,
When it is processed,
Then it is excluded as out of geography and never shown as a DACH place.

**BAC-13 — Page text that is not the posting's location is ignored:**
Given a job page that also shows suggestions such as "Chief Technology Officer in San Antonio, TX",
When the posting's location is read from that page,
Then the suggestion text is not used. The Toptal "Chief Technology Officer" posting (job-ad header `Österreich`)
reads `—, —, Österreich`, not `Oberbalbach, …`.

**BAC-14 — No location from search or category pages:**
Given a result that is a job-search or category page (e.g. "Aktuelle Jobs und Stellenangebote in Tirol - Stepstone"),
When it is processed,
Then no location is derived from it, and its Location reads `—, —, —`.

**BAC-15 — Search-result text does not set the location:**
Given a Google result titled "Affinidi sucht Director of Engineering in Berlin, Berlin, Deutschland" whose job-ad
page the run does not fetch,
When the digest is produced,
Then its Location is not taken from that title and reads `—, —, —`.

**BAC-16 — One foreign place in the header, several places in the job's own title:**
Given a posting whose job-ad header names a single non-DACH place, and whose own title on the job-ad page or
LinkedIn listing card lists several places including a DACH one (e.g. "VP Engineering – Munich / Sao Paulo / Remote"),
When it is processed,
Then it is not excluded, and its Location is the listed DACH place closest to Vienna
(`München, Bayern, Deutschland`).

**BAC-17 — A failed lookup is retried, never remembered as unknown:**
Given the location service times out once for `Höxter` and then answers,
When the run processes that posting,
Then its Location reads `Höxter, Nordrhein-Westfalen, Deutschland`, and Höxter is not recorded as unknown for
later runs.

**BAC-18 — A location-service outage fails the run:**
Given the location service keeps failing after retries,
When the scrape or rank stage needs a lookup,
Then the run fails visibly and no digest is published, and the validation loop does not keep re-running the
scrape against the failing service.

**BAC-19 — AI-rewritten locations follow the same rules:**
Given the AI pre-rank step rewrites a posting's location (e.g. to `Remote` or `Graz, Styria, Austria`),
When the posting is ranked,
Then its Location follows the same rules: `—, —, —` for `Remote` and `Graz, Steiermark, Österreich` for the Graz text.

**BAC-20 — Measurable outcome:**
Given a scheduled run comparable to 2026-11-11 (same sources and caps), from the first scheduled run after the
one-off location-cache warm-up,
When the digest is produced,
Then no row shows an invented place, and region is unknown for at most 40% of rows.

**BAC-21 — A search-result title never decides between places:**
Given a Google result whose search-result title reads "FINN sucht VP Engineering – Munich / Sao Paulo / Remote",
and whose job-ad page the run has not already fetched,
When the posting is processed,
Then its Location is not set from that title (`—, —, —`), and it is not shown as `München, Bayern, Deutschland`.

**BAC-22 — Unknown location never outranks a known DACH location (F1):**
Given two English IT-leadership postings with the same role fit, one with no known location (e.g. "Chief
Technology Officer at EVONA — Denver, CO", Location `—, —, —`) and one in `Hamburg, Hamburg, Deutschland`,
When they are scored,
Then the unknown one scores 3.9 (not 4.1), and never above the Hamburg one (4.0).

**BAC-23 — The pool holds only role-relevant rows (F2):**
Given the scraped rows of run 47029610844 (2026-12-03),
When the pool is built,
Then every pool row passes the deterministic role gate (strict or relaxed), and "CTO bei WeGait — Wiener Neustadt"
and "Leiter Fachbereich Software Engineering m/w/d" are in the pool. Pool size, per-family minimums and the AI
input bound are unchanged.

**BAC-24 — Each karriere.at row links to its own posting (F3):**
Given a karriere.at listing card whose first link is a location link (`/jobs/wien`) and which also links to its
posting (`/jobs/<id>`),
When the card is parsed,
Then the row's link is `https://www.karriere.at/jobs/<id>`, no two different postings share a link, and a card with
no posting link yields no row.

**BAC-25 — Dropped (user decision 2026-12-04).** The brand-wide breaker stays; see Solution 9 F4.

**BAC-26 — StepStone sources return postings or are reported (F4):**
Given a scheduled run after the blocked-source report ships (and after any repair the spike leads to),
When the scrape completes,
Then `stepstone_de_hoe`, `stepstone_at_cto` and `stepstone_at_hoe` each contribute at least one posting, or a
source whose host blocked the connection is reported as in BAC-27.

**BAC-27 — A blocked source is reported, not silently empty (F4):**
Given `stepstone.at` blocks the connection (timeout on every attempt, or HTTP 403) after `stepstone_at_cto` has
collected N postings in this run (N may be 0),
When the scrape completes and the digest is produced,
Then the run log and the source stats in `jobs_raw.json` mark `stepstone_at_cto` and `stepstone_at_hoe` as
**blocked**, with the host, the cause and the number of postings collected before the block. The digest header
lists them, e.g. "Blocked: stepstone_at_cto (stepstone.at, timeout, N jobs collected before the block)". The N
postings are kept, and the run does not fail.

## Open Decisions

- [x] **"At least region and country" vs "no extra fetches".** Resolved 2026-11-12:
  - no extra job-page fetches;
  - location lookups get their own knob at 150 per run (decision 2);
  - search-result titles and snippets are **not** used (decision 3);
  - recovery comes from the resolver fix and from job-ad pages the run already fetches (LinkedIn header,
    JSON-LD, HTML already fetched for language).

  The target is "zero invented places and region unknown ≤ 40%" (decision 5). It is projected at ≈35%, which is
  met only with the budget raise.
- [x] **What counts as an explicit location statement.** Resolved:
  - the job-ad header location (LinkedIn job-posting top card) or JSON-LD `jobLocation` on a page the run
    already fetches;
  - not description phrases (measured: at most 1 of 9 usable);
  - not search-result text (decision 3).
- [x] **One hierarchical location vs alternative places.** Resolved by the containment rule (Solution 1). Later
  parts that contain the earlier place make one location; otherwise the parts are genuine alternatives. On the
  run's replayed LinkedIn rows the rule recovers 36 stated cities and keeps `Thalheim bei Wels, Wien` as
  alternatives.
- [x] **How non-place text is recognised.** Resolved: a non-place recogniser, plus lookup-match validation, plus
  a country-level out-of-geography check instead of forcing AT/DE/CH/IT (Solution 3).
- [x] **Is a city-state's region its own name?** Resolved: use the region the lookup reports. When it reports
  none (Wien, Berlin, Hamburg), use the city name. Basel → `Basel-Stadt` (confirmed). Bremen → "Bremen" (assumed;
  verify in the story spec).
- [x] **Header names one place, title lists several including a DACH one.** Resolved (decision 4): treat the
  listed places as genuine alternatives and take the one nearest Vienna; do not exclude (BAC-16).
- [x] **ADR-0002 for location lookups.** Resolved (decision 6): in this PRD. Retry, fail the run on an outage,
  never cache a failure; traced through the scrape stage, the validation loop and the workflow (BAC-17/18).
- [x] **Which "title" decision 4 may read.** Resolved 2026-11-12:
  - only the job's own title (job-ad page or LinkedIn listing card) counts;
  - the search-result title never does, consistent with decision 3;
  - Google rows get the rule only when their job page is already fetched and its own title is read from that
    content (BAC-16, BAC-21).
- [x] **First run after the cache version change.** Resolved 2026-11-12:
  - the operator warms the location cache once with a manual run and a one-off lookup budget of 400 (≥1 s
    spacing, OSMF policy; expected ≈250 lookups, ≈4–5 minutes; at most ≈7 minutes);
  - BAC-20 applies from the first scheduled run after the warm-up (Solution 8).
- [x] **Jobs with no known location (F1).** Resolved 2026-12-03 (user): demote the unknown-distance score to 1.8.
  The Google result title is **not** used to exclude non-DACH postings, so decision 3 stands unchanged.
  Confirmed 2026-12-04 (user): postings without a location are ranked accordingly, i.e. as the farthest band. This
  includes genuine DACH postings whose location stays unknown (accepted; see Risk Analysis).
- [x] **Failing StepStone sources (F4).** Resolved 2026-12-03 (user): repair, not remove. Refined 2026-12-04
  (user): keep the brand-wide breaker; ship the blocked-source report and a timeboxed repair spike.
- [x] **If `stepstone.at` stays unreachable from GitHub runners.** Resolved 2026-12-04 (user):
  - keep the sources;
  - report each blocked source clearly, with how many postings it collected before the block (Solution 9 F4,
    BAC-27).

## Dependencies

**Upstream:**
- OpenStreetMap Nominatim (public, no SLA; [ADR-0001](../../../docs/adrs/ADR-0001-nominatim-geocoding.md) usage
  rules).
- The LinkedIn guest job-posting page and its header markup (unofficial; may change).
- The GitHub Actions cache restoring `location_cache.json` (workflow cache step, `geocode-cache-` key prefix).
- The existing bounded fetches and their caps (`SCRAPER_LINKEDIN_LANG_ENRICH_MAX`,
  `SCRAPER_PAGE_LOCATION_ENRICH_MAX`, `SCRAPER_PAGE_LANG_ENRICH_MAX`).

**Downstream:**
- Pool stage (`pool_jobs.py`) and ranking (`rank_jobs.py`) consume the structured coords.
  - Location scores change: Hamburg, Genf and Salzburg rows score lower, and invented-place rows lose their DACH
    score.
  - More rows are correctly dropped as out of geography. `TEST_MIN_*` must still hold (BAC-10).
- The digest (`create_issue.py`) shows the new locations. Expect Top-15 reordering.
- **Sibling PRDs:**
  - [it-role-classification](../it-role-classification/prd.md) allows a bounded extra LinkedIn job-posting body
    fetch for German-marker titles under the existing cap of 60.
    - Those pages carry the header location, so this PRD's header parser can read them. They are that PRD's
      fetches, not this PRD's.
    - Both PRDs change `scrape_jobs.py` around `_fetch_linkedin_job_language`. Sequence the stories, ship the
      header parser as a shared helper, and rebase dependent branches after each merge (shared.md).
  - [configurable-score-weights](../configurable-score-weights/prd.md) moves the distance-to-score tiers into
    config. BAC-2's expected score must be read from the configured tiers. Sequence with this PRD's ranking
    regression checks. Its baseline "unknown distance → 2.4" becomes 1.8 once F1 lands (BAC-22).
  - [ai-enrichment-reliability](../ai-enrichment-reliability/prd.md) moves AI to a Copilot-in-Actions path. The AI
    pre-rank can still rewrite `location`. Rank's re-normalization must apply this PRD's rules (BAC-19).
- Predecessors:
  - [standardized-job-location](../standardized-job-location/prd.md): its BAC-5 ("closest to Vienna") is narrowed
    to genuine alternatives (BAC-11).
  - `precise-location-ranking`: distance scoring is unchanged.

**Cross-repo / deployment:**
- **No other repository is involved.** Tests run in this repo's `tests.yml` (pytest, all network mocked).
- Changes in this repo's workflow `dach-exec-job-alerts.yml`:
  - set `LOCATION_GEOCODE_MAX: "150"` on the scrape step;
  - add a `workflow_dispatch` input that overrides it for the one-off warm-up run (empty → 150);
  - **operator action (owner: repo maintainer):** after the cache-version PR merges, start one manual run with the
    budget at 400 before the next scheduled run;
  - version the location cache (cache key or in-file version) so stored invented and failure entries are dropped;
  - make sure a scrape-stage lookup outage fails the job;
  - `test_scraper_loop.py` must stop retrying a scrape that exited for a lookup outage (today it retries any
    non-zero scrape exit).
- No secrets or feature flags.
- Docs reconciled in-PR:
  - `docs/building-blocks.md` / `docs/scenarios.md` (location rules, today undocumented);
  - the [ADR-0001](../../../docs/adrs/ADR-0001-nominatim-geocoding.md) addressdetails bullet (country restriction,
    budget);
  - the [ADR-0002](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md) "Scope of application"
    (add location lookups);
  - the [ADR-0003](../../../docs/adrs/ADR-0003-merit-based-ranking-pipeline.md) pool input (role-filtered rows, F2).

## Risk Analysis

| Risk | Likelihood (L/M/H) | Impact (L/M/H) | Mitigation |
|------|---------------------|-----------------|------------|
| Target margin is thin (≈35% vs ≤40%) and depends on the budget raise and a warm cache | M | M | Explicit 150 knob. Measure on the first scheduled run after the warm-up. |
| The cache version change empties the cache, and the first run(s) leave many rows unknown | H | M | One-off warm-up run with a 400 budget before the next scheduled run (Solution 8). Ship the version change together with the budget knob and the dispatch override. |
| The warm-up is forgotten, or runs out of budget (more than 400 distinct places) | L | M | Document it as an operator step in the PR. The digest still ships with honest unknowns, and later runs fill the cache at 150 per run. |
| The warm-up's ≈250 back-to-back lookups strain the public Nominatim service | L | L | ≥1 s spacing, a one-off run, results cached across runs; within the OSMF policy. |
| Without the forced AT/DE/CH/IT restriction, bare ambiguous names resolve abroad and are wrongly excluded (`Linz`, `Bergheim`, `Thüringen`) | M | H | Resolve places within DACH and use the unrestricted check only to classify countries. Require a validated name match. Use tests with ambiguous-name fixtures from the run. |
| Fail-loud location lookups add a new way for the daily run to fail (no digest that day) | M | M | Bounded retries with spacing. A distinct exit code that the validation loop does not retry. Same pattern as rank (Story 12). |
| LinkedIn changes the job-posting header markup or rate-limits the guest page | M | M | The parser never raises (it leaves the location unknown). Request count unchanged. Fixture-based tests. |
| The existing ≤40 page-location fetches reach few Google→LinkedIn rows, so the header gain (≈8) is smaller than projected | M | L | The target is met even without it (≈220 rows, 36.7%). Measure the header yield on the first run. |
| Sibling stories edit the same `scrape_jobs.py` code (header/body fetch) | M | M | Shared header helper. Sequence the stories. Rebase dependent branches after base merges. |
| Top-15 reordering surprises the reader (Hamburg/Genf down, invented-place rows gone) | H | L | Expected and correct. Mention it in the PR description. |
| The multi-place title rule (BAC-16) misreads a non-place title fragment as a place | L | M | Applies only when the header place is out of geography and the job's own title comes from fetched content. Listed parts must pass lookup validation. |
| Google rows with a multi-place title but no fetched job page get no location | M | L | Accepted (decision 2026-11-12). They show `—, —, —` (BAC-21) and score neutral. |
| F1 demotes genuine DACH postings whose location stays unknown (e.g. WeGait, Wiener Neustadt, named only in the Google title) | M | M | Accepted by design (user, 2026-12-04): a posting without a location ranks as the farthest band. Location recovery (Solution 1–5) shrinks the unknown set. With F2, demoted rows still reach ranking. |
| F2 drops a row the AI step would have rescued | L | M | Measured 0 of 200 rescues on 2026-12-03. The relaxed gate is kept in the pool filter so rank's shortfall fill still has input. |
| F2 shrinks the pool below the validation-loop minimums (`TEST_MIN_*`) | L | M | 129 of 518 rows (128 strict + 1 relaxed-only) passed the deterministic gate on 2026-12-03, still above `RANK_TARGET_COUNT` (20). Check the minimums in the story. |
| StepStone blocks GitHub runner IPs and cannot be repaired | M | L | Accepted. The block is reported in the log, the stats and the digest, with the postings collected before it (BAC-27). The spike records whether any route works. |

## References

_User input (verbal) plus examples named by the user:_

- [Digest #154 (2026-11-11): location examples, user-referenced](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/154)
- [LinkedIn job ad: blackshark.ai, Software Engineering Manager - Control Plane (Graz), user-referenced](https://at.linkedin.com/jobs/view/software-engineering-manager-control-plane-at-blackshark-ai-4471828567)

_Evidence and context gathered:_

- [LinkedIn job ad: Impala Search, Head of Engineering (CTO Scope) (Hamburg)](https://de.linkedin.com/jobs/view/head-of-engineering-cto-scope-at-impala-search-4487616617)
- [LinkedIn job ad: Toptal, Chief Technology Officer (header location `Österreich`)](https://at.linkedin.com/jobs/view/chief-technology-officer-at-toptal-4467422676)
- [Workflow run 43088662099 (2026-11-11) artifacts](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43088662099)
- [Workflow run 47029610844 (2026-12-03) artifacts: Vienna funnel analysis behind F1–F4](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47029610844)
- [ADR-0003: Merit-based ranking pipeline](../../../docs/adrs/ADR-0003-merit-based-ranking-pipeline.md)
- [Digest #109 (2026-11-06): the same blackshark posting shown as `Graz, Steiermark, Österreich`](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/109)
- [Predecessor PRD: standardized-job-location](../standardized-job-location/prd.md) and [plan](../standardized-job-location/plan.md)
- [Predecessor plan: it-leadership-search-yield](../it-leadership-search-yield/plan.md) (attached by the user)
- [Predecessor PRD: precise-location-ranking](../precise-location-ranking/prd.md)
- [Sibling PRD: it-role-classification](../it-role-classification/prd.md)
- [Sibling PRD: configurable-score-weights](../configurable-score-weights/prd.md)
- [Sibling PRD: ai-enrichment-reliability](../ai-enrichment-reliability/prd.md)
- [ADR-0001: Nominatim geocoding](../../../docs/adrs/ADR-0001-nominatim-geocoding.md)
- [ADR-0002: No synthetic fallback for external resources](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md)
- [OpenStreetMap Nominatim: Search API docs](https://nominatim.org/release-docs/latest/api/Search/)
- [OSMF Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/)
- [schema.org JobPosting](https://schema.org/JobPosting)
- [Team conventions (shared.md)](../../custom-extensions/shared.md)

## Consistency Notes

**Resolver**
- **Confirmed (code, `locations.py:299-301` on `main`):** each comma part is looked up separately, and the in-geo
  candidate nearest Vienna wins.
  - Distances from the run's `location_cache.json`: Steiermark 140 km vs Graz 145; Deutschland 538 vs Hamburg 743;
    Österreich 181 vs Salzburg 252; Schweiz 631 vs Genf 803.
  - This is the root cause of BAC-1/BAC-2, not missing text. Graz and Steiermark fall in the same distance band,
    so blackshark's score is unchanged; only its display is wrong.
- **Confirmed (code, `locations.py:165`):** lookups use `countrycodes=at,de,ch,it`, which Nominatim documents as a
  hard filter.
  - The run's cache holds 9 clearly invented records out of 165 resolved ones (manual review): `tx`, `wy`,
    `remote`, `home-office`, `bundesweit`, `saudi-arabien`, `tiroler straße 20`, `germany  (hybrid)`, `finto hq`.
  - 27 rows in the run won with one of them (counted by matching row coords to cache entries).
- **Confirmed (cache):** `wien`, `berlin` and `hamburg` resolve with no region; `basel` → `Basel-Stadt`.
  **Assumed:** Bremen reports region "Bremen".

**The `TX` rows**
- **Confirmed (code, `scrape_jobs.py:1849-1919`, `:1892`):** the page-location step also fetches public LinkedIn
  job pages and falls back to any element whose class contains `location|ort|standort|place`.
- **Confirmed (cache and run log):** it stored strings like `chief technology officer in san antonio` and
  `engineering manager in cheyenne`. The runner reports `Region: southcentralus`.
- **Assumed (strongly supported):** these are LinkedIn's location-based suggestions for the US-hosted runner.
- **Confirmed (LinkedIn guest page, 2026-11-12):** Toptal's header reads `Österreich`.
- **Confirmed (replay):** in 9 replay-matched LinkedIn rows the real card was `Österreich`/`Deutschland` and the
  artifact showed Oberbalbach.
- **Correction to the draft:** the `TX` rows are not non-DACH postings.

**Failed lookups and budget**
- **Confirmed (code, `locations.py:171-187,216`):** in the location resolver, a non-200 or transport error returns
  "no result", and that is cached.
- **Confirmed (workflow `:39-46`):** the cache persists across runs.
- **Confirmed (run log):** `address geocode failed for 'Höxter': Read timed out`, and the cache holds
  `höxter: null`.
- **Correction to the draft:** only `scoring.py` follows ADR-0002 today, and ADR-0002's scope lists only
  `scoring.py`.
- **Confirmed (code, `locations.py:116-123,205-206`; workflow scrape step):** the lookup budget falls back to 50 per
  run, because the scrape step sets no knob. Places over budget are not cached and stay unknown.
- **Confirmed (replay):** 23 of the 32 remaining unknown-city LinkedIn rows had parts never looked up, and 3 rows
  showed `Zürich` instead of Niederhasli, Greifensee and Regensdorf.

**Replay method**
- **Confirmed (replay, 2026-11-12):**
  - re-ran the 31 LinkedIn guest searches from `sources.json@b50b327`: 30 succeeded and 1 was rate-limited;
  - 188 of 203 LinkedIn rows matched by job ID;
  - offline normalization reproduced the artifact for 179/188 (the other 9 are the `TX` rows);
  - the containment rule, run offline against the run's cache, recovers the city for 36 of 68 unknown-city rows,
    24 of them also gaining a region.
- **Confirmed:** `locations.py` is unchanged between the run's commit `b50b327` and `main`.

**Coverage**
- **Confirmed (artifacts):** 133 of the 374 region-unknown rows are city-states (Wien 70, Berlin 54, Hamburg 9).
- **Confirmed (artifacts):** 53 of 162 Google rows are search or category pages (counted by title pattern), and all
  40 Stepstone-via-Google rows are among them.

**Already-fetched content (correction to the draft's "Google 0 / Boards 0")**
- **Confirmed (code, `scrape_jobs.py:1691-1695`, `:2084`):** Google rows pointing to LinkedIn can use the shared
  60 LinkedIn fetches. In this run at most 4 did, because the LinkedIn sources run first and 56 LinkedIn rows kept
  a body.
- **Confirmed (artifacts):** at least 13 Google rows received a value from the ≤40 page-location fetches (11 `tx`,
  Wien, Bergheim).
- **Confirmed (code, `:1787-1834`):** the language step fetches up to 80 pages.
- **Confirmed (artifacts):** search-result rows store `location: ""`; the snippet is used only for language and is
  not kept (`scrape_jobs.py:584,630,675,1265`).

**Projection basis**
- **Assumed:** the header gain (≈8 rows). On a sample of 27 reachable Google→LinkedIn postings (2026-11-12), 12
  headers named a DACH city and 4 a non-DACH place. That rate is applied to the ≥13 Google rows the existing fetches
  reached. The exact share of the 40 fetches that reaches Google→LinkedIn rows depends on row order and is not
  counted.
- **Assumed:** the 23 over-budget rows resolve once the budget is 150 and the cache is warm.
- **Confirmed:** description phrases are low value. Of the 19 kept-body rows with an unknown place, 9 match
  `Standort|Arbeitsort|based in|located in`, and at most 1 names a single job place.
- **Confirmed (counted, now excluded by decision 3):** search-result titles would have recovered about 27 Google
  rows (24 DACH cities and 4 non-DACH among 36 regex matches, 4 of them false).

**Ranking and validation-loop paths**
- **Confirmed (code, `rank_jobs.py:217-229,324`; `scoring.py:249-262`):**
  - AI-rewritten rows are re-normalized through the same resolver;
  - out-of-geography rows are dropped before ranking;
  - scoring uses the row's coords.

  Resolver fixes therefore reach pool, rank and digest. BAC-19 relies on this.
- **Confirmed (code, `test_scraper_loop.py:165-173`):** the validation loop retries any failed scrape. Only rank's
  outage exit code (`EXIT_GEOCODE_UNAVAILABLE = 3`) aborts without retry, so BAC-18 needs the scrape path wired the
  same way.

**Earlier decisions and interactions**
- **Conflict (resolved with the user):** standardized-job-location BAC-5 ("multi-location postings use the place
  closest to Vienna") was implemented as "every comma part is an alternative". This PRD narrows it to genuine
  alternatives (BAC-11).
- **User decisions:**
  - 2026-11-12, start: no fallback to the search query's location; no extra job-page fetches; the job ad's single
    location wins; text naming several places is not used; at least region and country; city-states in scope.
  - 2026-11-12, refine: Solution "resolver fix + already-received job-ad content, resolver first"; location-lookup
    budget is its own knob at 150; **search-result text is not a location source**; multi-place title → nearest
    Vienna, no exclusion; target zero invented and region unknown ≤40%; ADR-0002 applies to location lookups in
    this PRD.
  - 2026-11-12, refine (follow-up):
    - the multi-place title rule reads only the job's own title, never the search-result title;
    - the location cache is warmed once with a one-off budget of 400 after the cache-version change;
    - the target applies from the first scheduled run after the warm-up.
- **Business-flow impact (docs/scenarios.md, Scenario 2):**
  - location scores change for postings whose city is now kept: Hamburg, Genf and Salzburg rows score lower;
  - invented-place rows lose their invented score;
  - expect Top-15 reordering. BAC-10 protects already-correct rows.
- **Split from the original request (user agreed 2026-11-12):** each of these is its own PRD and not in scope here.
  - (B) excluding non-IT roles: [it-role-classification](../it-role-classification/prd.md). Its bounded body fetch
    under the LinkedIn cap of 60 also yields header locations this PRD can read (Dependencies).
  - (C) configurable ranking weights and tiers: [configurable-score-weights](../configurable-score-weights/prd.md).
  - (D) the AI-enrichment connection error: [ai-enrichment-reliability](../ai-enrichment-reliability/prd.md). AI is
    moving to a Copilot-in-Actions path. AI location rewrites must pass this PRD's rules (BAC-19).
- **Confirmed (run artifact):** the location cache before the change held 200 places (165 resolved, 35 with no
  result).
- **Assumed (estimate):** the warm-up needs ≈250 lookups, i.e. those ≈200 places plus about 25 never looked up
  (LinkedIn replay) and a few country checks. At ≥1 s spacing that is ≈4–5 minutes. The 400 budget leaves headroom.
- **Confirmed (workflow on `main`):** the workflow already has a `workflow_dispatch` trigger with no inputs, so the
  one-off override needs a new dispatch input.

**Bug fixes F1–F4 (added 2026-12-03, run 47029610844)**
- **Confirmed (code, `scoring.py:_distance_to_score`):** unknown distance → 2.4; >900 km → 1.8.
  - English, management + IT signal: unknown = 0.35·2.4 + 0.35·5 + 0.30·5 = 4.1, and 3.9 with 1.8.
  - Hamburg (≈743 km, 2.2) = 4.0.
- **Confirmed (offline replay of rank's re-normalization with the run's `location_cache.json`):**
  - 43 of 200 pool rows keep no location; 22 of them pass the strict role filter;
  - 9 of the 22 name a non-DACH place only in the Google result title;
  - 3 unknown-location rows are in the run's top 20.
- **Confirmed (`rank_jobs._row_out_of_geo`):** an unknown country is kept, never treated as out of geography.
- **Confirmed (replay of `rank_jobs.is_relevant` on `jobs_raw.json` / `jobs_pool.json`):**
  - 89 of 200 pool rows pass the deterministic strict gate, and 39 of the 318 rows cut before the pool would pass;
  - 128 of 518 rows pass in total.
- **Confirmed (`jobs_pool.json` vs `jobs_raw_ai.json`):** the AI verdicts turned 0 failing rows into passes and
  8 passing rows into rejects.
- **Confirmed (code, `scrape_jobs.py:parse_karriere_at`):** `card.find("a", href=True)` takes the first link.
- **Confirmed (`jobs_raw.json`):** 4 `karriere_at_cto` rows share `https://www.karriere.at/jobs/wien`, and 74 of
  77 karriere rows have distinct links.
- **Confirmed (`jobs_raw_ai.json`):** BOE "Technische Leitung (CTO)" has `ai_url_quality=listing` and
  `ai_relevance=reject`.
- **Confirmed (run log):** `stepstone.at` "Read timed out (25 s)" on 3 attempts, then "stepstone: all 3 attempts
  timed out; skipping its remaining fetches this run". The breaker is keyed by brand (`_TIMED_OUT_HOSTS`), so
  `stepstone_de_hoe` is skipped too.
- **Confirmed (run logs, 2026-12-04):** StepStone is intermittent, not dead. Of the last 14 successful runs, 3
  (2026-11-27, 2026-11-30, 2026-12-01 08:10) got 25 rows from each of the three sources; the other 11 got 0. In
  every run `.at` and `.de` succeed or fail together. The same "fetch failed" appears on 2026-06-30.
- **Confirmed (`git log`, #186):** the brand-wide breaker and the test
  `test_all_attempts_timed_out_skips_brand_across_tlds` were added on purpose.
- **Confirmed (probe from the corporate network, not the runner, 2026-12-03):**
  - `stepstone.at/jobs/cto` → `403 Access Denied` (Akamai);
  - `stepstone.de/jobs/head-of-engineering` → 200, and `parse_stepstone` reads 25 postings.
- **Assumed:** StepStone blocks or tarpits GitHub runner IPs at times. To be answered by the F4 spike.

## Revision History

| Date | Trigger | Changes |
|------|---------|---------|
| 2026-12-04 | factual correction | Claimed: StepStone has failed every run since 2026-06-30, and a per-host breaker would recover `stepstone.de`. Actually, 3 of the last 14 successful runs got 25 rows per StepStone source, and on the runner `.at` and `.de` succeed or fail together; the brand-wide breaker was added on purpose in #186 (source: workflow run logs and `git log`, 2026-12-04). User decision in `plan-prd`: keep the brand-wide breaker; F4 = blocked-source report (BAC-27) plus a timeboxed repair spike. BAC-25 dropped; BAC-26 reworded; Solution 9 F4, Scope, Goals and Risk updated. |
