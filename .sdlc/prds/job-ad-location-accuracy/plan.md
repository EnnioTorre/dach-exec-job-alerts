---
id: plan-job-ad-location-accuracy
status: closed
created: 2026-12-04
parent: ./prd.md
prd: ./prd.md
---

# Plan: Accurate Job Location: Keep the Stated City, Read It from the Job Ad, Never Invent It

## Publication regression repair closeout

### Finalised on main (2026-12-28)

Integration #345 merged as `4f36c63`. Story 18 and the publication regression
repair are delivered; the feature freeze has ended. Follow-up fixes #351,
#349 and #348 also merged on December 28.

The combined revision `2993348` passed
[Action 52312727744](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/52312727744)
and published [digest #352](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/352).
Its 15 rows had 15 distinct posting identities, no double-unknown city/region,
Journi once, and no reported Hofer posting. EU-only evidence was excluded rather
than treated as an unresolved city. All 780 combined tests and Ruff passed.

The PRD delivery backlog is closed; operational acceptance is carried forward:
Story 17's main budget-400 warm-up completed in run `52492119034`, publishing
digest #357 and saving `geocode-cache-52492119034` after the job. Its first
subsequent scheduled-run BAC-20 audit remains outstanding. Story 9's US postal
state-alias and German-language response follow-up merged in #354 as `a5de785`;
the historical finite-state-alias delivery caveat is resolved.

The separate IT leadership discovery story #347 is finalised in
[its closeout](../../tasks/it-leadership-title-coverage/finalisation.md).
AGRANA was not returned in the live acceptance run. A later targeted Vienna
search found it; a dedicated discovery slot is a future change, not delivered
by this closeout.

### Verified combined acceptance

The combined code head `c871fe0975573b2f3148ee389ea7760815304e0e`
passed [Action 51389244453](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/51389244453)
and published [digest #339](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/339).
The actual published table was audited, not merely the ranked artifact:

- 15 rows and 15 stable posting identities; Journi appears exactly once.
- No reported Hofer space-engineering role or known expired posting metadata.
- Every published row passes the role and DACH/South Tyrol geography gates.
- No published row has both place and region unknown. IDV has verified South
  Tyrol province evidence without an invented city.
- jobs.ch recovers Bern; the earlier unknown Camunda row recovers St. Pölten.
- Country-only Toptal uses score 3.9 and does not enter the published Top 15.
- Published rows cover 15 source names, including non-Karriere sources.

All 736 offline tests, Ruff and GitHub tests/lint/secret checks passed.
The dependent repairs and acceptance documentation have been consolidated
into one integration branch. Merging this closeout into `main` completes
Story 18 and ends the delivery freeze for these four regressions.

The publication boundary must collapse stable posting identities, propagate
known closed/expired evidence across duplicates, exclude removed own ads, and
fail on blocked or ambiguous own-ad evidence. Only approved HTTPS job boards are
fetched, without redirects or insecure TLS fallback. Own structured/header/body
workplace evidence is resolved before formatting the verified rows. Country-only
or absent own-ad evidence clears unverified upstream city, region, and coordinates.
For verified LinkedIn cards, the numeric posting ID identifies the unique
JSON-LD record across locale, slug, and tracking URL variants so its expiry
still applies. Final count, source diversity and
non-Karriere coverage thresholds remain mandatory after exclusions.

Own-ad HTML fetched with verified TLS and without redirects is shared only within
the current Action attempt, under the runner temporary directory. Evidence older
than two hours must be fetched again. LinkedIn uses its own guest posting endpoint
and verifies the top-card title link's posting ID when no canonical is present.
Remaining HTTP 429 responses receive one bounded Retry-After-aware retry; an
exhausted retry still fails publication rather than certifying unknown evidence.

Location cache format v3 preserves Nominatim's verified administrative name for
own-query matching without turning a county into a city. Existing v2 positive
records are retained; old negative entries are retried because they may predate
administrative-name matching. The Bolzano/Bozen province therefore resolves to
the existing South Tyrol exception with its city still unknown.

Country-only rows with both place and region unknown always use the farthest
distance band, even if an older cache contains a country centroid. The shared
scorer must not re-geocode their country string after final evidence clears
coordinates.

For future regressions, audit the actual published issue rather than CI or the
ranked artifact alone. Keep old test digests unchanged as historical evidence.

## Roadmap Overview

The [regression repair plan](regression-fix-plan.md) records the defects that
triggered the December 23 delivery freeze. The combined published-digest audit
passed; the closeout above records the evidence and merge condition.

This plan delivers the PRD in **18 stories** across four tracks:
- **Track A — bug fixes F1–F4** (S1–S6), small and independent, ship first. F4 is a blocked-source report plus a
  timeboxed StepStone spike (user decision 2026-12-04; BAC-25 dropped).
- **Track B — the location resolver** in `locations.py` (S7–S10): keep the stated city, city-state regions,
  non-place text, country-level out-of-geography, and ADR-0002 fail-loud lookups with a versioned cache.
- **Track C — location from the job ad** in `scrape_jobs.py` (S11–S14): read only the posting's own location
  (JSON-LD / LinkedIn header) from pages the run already fetches, and the multi-place own-title rule.
  S18 follows up with LinkedIn posting headers for search-discovered ads.
- **Track D — fail-loud wiring and budget** (S15–S17): scrape exit code, validation-loop no-retry, and the
  `LOCATION_GEOCODE_MAX=150` knob with a one-off warm-up input.

Size: 7 S, 10 M, 0 L, plus 1 spike. Total ≈ L–XL. Every PR stays within `shared.md` limits (≤200 lines, ≤3 code
files including tests). There are no feature flags; each story is backward-compatible on merge. Stories that share
`locations.py` or `scrape_jobs.py` are sequenced.

After S10 and S17 merge, the operator runs the one-off warm-up (budget 400). BAC-20 is checked on the first
scheduled run after the warm-up and after S14 merges.

## Dependency Graph

```mermaid
graph LR
    S1[S1: Unknown distance = farthest band]
    S2[S2: Role gate before pool]
    S3[S3: karriere.at posting link] --> S4[S4: Record blocked sources]
    S4 --> S5[S5: Digest lists blocked sources]
    S6[S6: StepStone reachability spike]
    S7[S7: Containment + city-states] --> S8[S8: Non-place text + match validation]
    S8 --> S9[S9: Country-level out-of-geography]
    S9 --> S10[S10: Fail-loud lookups + cache version]
    S4 --> S11[S11: Page location from own ad only]
    S11 --> S12[S12: LinkedIn header location]
    S12 --> S13[S13: Reuse language-step HTML]
    S13 --> S14[S14: Multi-place own-title rule]
    S7 --> S14
    S10 --> S15[S15: Scrape exit code on lookup outage]
    S14 --> S15
    S15 --> S16[S16: Validation loop does not retry]
    S10 --> S17[S17: Location budget knob + warm-up input]
    S15 --> S18[S18: LinkedIn page-header location]
```

## Stories

### Story 1: Unknown distance scores as the farthest band (F1)

- **Slug:** `unknown-distance-farthest-band`
- **Description:** In `.github/scripts/scoring.py` `_distance_to_score`, an unknown distance (`None`) returns
  `1.8` (the >900 km band) instead of `2.4`, and update the "neutral" docstrings in `scoring.py`. Update every
  test in `.github/tests/test_scoring.py` that pins `2.4` for an unknown or missed place to `1.8`
  (`test_empty_location_returns_neutral_default`, `test_unresolvable_location_returns_neutral_default`,
  `test_no_static_table_city_without_geolocation_is_neutral`, and the legitimate-miss and Bregenz cases). Add a
  full `score_job` comparison for BAC-22 (unknown vs Hamburg). Reconcile docs that call an unknown distance
  "neutral" (`docs/building-blocks.md`, `docs/patterns.md`, `docs/architecture.md`, ADR-0001,
  `.github/copilot-instructions.md`, and the ADR-0002 wording): unknown now means "farthest band". ADR-0002's
  decision is unchanged: a failed lookup still fails the run.
- **Business Acceptance Criteria covered:** BAC-22
- **Complexity:** S
- **Dependencies:** None
- **Independently deployable:** Yes
- **Value:** user — the reader no longer sees postings with no known location (often abroad) ranked above known
  DACH postings.
- **INVEST:** I✓ V(user) E✓ S:S T✓
- **Test names:**
  - `test_unknown_distance_scores_farthest_band` (CT / Functional) → BAC-22
  - `test_unknown_location_never_outranks_hamburg` (CT / Acceptance; `score_job`: unknown 3.9 < Hamburg 4.0) →
    BAC-22

### Story 2: Role gate before the pool (F2)

- **Slug:** `role-gate-before-pool`
- **Description:** In `.github/scripts/pool_jobs.py`, keep only rows that pass `rank_jobs.is_relevant` or
  `rank_jobs.is_relevant_relaxed` before `build_pool`.
  - At pool time the AI fields (`ai_relevance`, `ai_url_quality`) are absent, so the gate is the **deterministic**
    one the PRD names. Rank still applies its full filter afterwards, including the AI verdicts, geography and
    language.
  - The configured pool target (`POOL_TARGET_SIZE=200`), per-family minimum (`POOL_FAMILY_MIN=20`), merit fill and
    the AI input bound are unchanged. The pool now holds **fewer rows when fewer pass the gate** (129 of 518 on
    2026-12-03). This stays above `RANK_TARGET_COUNT` (20); check the `TEST_MIN_*` minimums in the spec.
  - Log how many rows the gate removed.
  - `rank_jobs` has no cycle with `pool_jobs` (both already import `scoring` and `scrape_jobs`); check that
    importing it has no import-time side effects.
  - Amend ADR-0003 (pool input = role-filtered rows) and the pool description in `docs/building-blocks.md` in the
    same PR.
- **Business Acceptance Criteria covered:** BAC-23
- **Complexity:** M
- **Dependencies:** None
- **Independently deployable:** Yes
- **Value:** user — relevant leadership roles such as "CTO bei WeGait — Wiener Neustadt" are no longer cut
  before ranking by irrelevant rows.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_pool_contains_only_role_relevant_rows` (CT / Functional) → BAC-23
  - `test_pool_keeps_relaxed_gate_rows_for_shortfall` (CT / Functional; a relaxed-only row stays in the pool) →
    BAC-23
  - `test_pool_size_and_family_min_unchanged_after_gate` (CT / Non-Functional; config unchanged, pool ≤ target) →
    BAC-23
  - `test_pool_from_run_47029610844_fixture_keeps_wegait_and_leiter_fachbereich` (SIT / Acceptance; trimmed
    fixture from the run's `jobs_raw.json` under `.github/tests/fixtures/`) → BAC-23

### Story 3: karriere.at row links to its own posting (F3)

- **Slug:** `karriere-posting-link`
- **Description:** In `.github/scripts/scrape_jobs.py` `parse_karriere_at`, take the card link whose path is a
  posting (`/jobs/<numeric id>`), not the first link. Skip a card with no posting link. Never raise.
- **Business Acceptance Criteria covered:** BAC-24
- **Complexity:** S
- **Dependencies:** None
- **Independently deployable:** Yes
- **Value:** user — each karriere.at row opens its own job ad; distinct postings are no longer merged by dedup or
  rejected as "listing" links.
- **INVEST:** I✓ V(user) E✓ S:S T✓
- **Test names:**
  - `test_parse_karriere_at_prefers_posting_link_over_location_link` (CT / Functional) → BAC-24
  - `test_parse_karriere_at_skips_card_without_posting_link` (CT / Functional) → BAC-24
  - `test_parse_karriere_at_distinct_postings_have_distinct_links` (CT / Functional) → BAC-24
  - `test_parse_karriere_at_keeps_active_card_fields` (CT / Functional) → BAC-24
  - `TestParseKarriereAtHrefEdgeCases` (CT / Functional, parametrised) → BAC-24

### Story 4: Record blocked sources in the log and `jobs_raw.json` (F4)

- **Slug:** `blocked-source-record`
- **Description:** In `.github/scripts/scrape_jobs.py`, keep the brand-wide breaker (`_TIMED_OUT_HOSTS`) unchanged.
  - Record why a fetch failed as blocked: `timeout` (every attempt timed out, which also trips the breaker, as
    today) or `HTTP 403` (403 on every attempt; recorded for that source only, the breaker is **not** extended to
    403).
  - In `main`, when a source's fetch fails for one of these reasons, or is skipped by the breaker, log
    `BLOCKED <source>: <host>, <cause>, <N> jobs collected before the block` instead of "SKIP … fetch failed".
  - Write `blocked_sources` next to `stats` in `jobs_raw.json`:
    `{<source>: {"host", "cause", "collected_before_block"}}`. This is the "source stats" record that BAC-27
    asks for. `stats[<source>]` stays an int, because `create_issue.py` sums the values and
    `test_scraper_loop.py` requires ints.
  - N is the number of rows the source parsed in this run before the failing fetch. Each StepStone source has one
    URL today, so N is 0 for them; the field still reports it explicitly, so the reader sees "0 collected" rather
    than silence.
  - Keep any collected rows, and do not fail the run. Update the error table in `docs/scenarios.md`.
- **Business Acceptance Criteria covered:** BAC-27 (log and stats), BAC-26 (report path)
- **Complexity:** M
- **Dependencies:** Story 3 (same file, `scrape_jobs.py`)
- **Independently deployable:** Yes
- **Value:** user — the operator sees that StepStone was blocked, and how much it delivered, instead of a silent 0.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_all_attempts_timed_out_skips_brand_across_tlds` (CT / Functional, existing, must still pass) → BAC-27
  - `test_timed_out_source_recorded_as_blocked_with_cause` (CT / Functional) → BAC-27
  - `test_brand_skipped_source_recorded_as_blocked` (CT / Functional) → BAC-27
  - `test_http_403_after_retries_recorded_as_blocked` (CT / Functional) → BAC-27
  - `test_mixed_or_single_failure_not_recorded_as_blocked` (CT / Functional) → BAC-27
  - `test_successful_fetch_clears_stale_block_cause` (CT / Functional) → BAC-27
  - `test_blocked_sources_written_to_jobs_raw_and_run_succeeds` (SIT / Functional) → BAC-27, BAC-26
  - `test_blocked_source_keeps_rows_collected_before_block` (SIT / Functional) → BAC-27
  - `test_html_fallback_block_not_reported` (SIT / Functional) → BAC-27
  - `test_skipped_fallback_with_stale_cause_not_reported` (SIT / Functional) → BAC-27
  - `test_no_block_writes_empty_blocked_sources` (SIT / Functional) → BAC-27
  - `test_strict_mode_still_exits_on_blocked_source` (SIT / Functional) → BAC-27

### Story 5: Digest header lists blocked sources (F4)

- **Slug:** `blocked-source-digest`
- **Description:** In `.github/scripts/create_issue.py`:
  - `load_data` today reads only `jobs_enriched.json`/`jobs_ranked.json`. Make it also copy `blocked_sources`
    from `/tmp/jobs/jobs_raw.json` (path in a module constant that tests monkeypatch) into the data dict. The raw
    file holds the latest scrape: a validation-loop re-scrape rewrites it, and `scrape_extra.py` keeps unknown keys.
  - `format_body` adds one header line per entry, e.g.
    `Blocked: stepstone_at_cto (stepstone.at, timeout, N jobs collected before the block)`. Add no line when the
    key is missing or empty.
  - A missing or unreadable raw file must not break the digest.
  - From the #244 review: escape `host` for Markdown when rendering (Story 4 already records `hostname` only, no
    userinfo or port). A source skipped by the brand breaker is recorded as `timeout` with its own host, although
    no request went to that host; the line may say so (e.g. "skipped after stepstone.at timed out") if Story 4's
    record is extended, otherwise keep the wording neutral.
- **Business Acceptance Criteria covered:** BAC-27 (digest), BAC-26
- **Complexity:** S
- **Dependencies:** Story 4
- **Independently deployable:** Yes
- **Value:** user — the digest reader knows which boards were blocked that day and that results may be thin
  because of it.
- **INVEST:** I✓ V(user) E✓ S:S T✓
- **Test names:**
  - `test_digest_header_lists_blocked_sources` (CT / Functional) → BAC-27
  - `test_digest_header_omits_blocked_line_when_none` (CT / Functional) → BAC-27
  - `test_digest_survives_missing_raw_file` (CT / Non-Functional) → BAC-27
  - `test_digest_survives_malformed_raw_metadata` (CT / Non-Functional) → BAC-27
  - `test_digest_malformed_records_warn_and_render_no_lines` (CT / Functional) → BAC-27
  - `test_digest_header_escapes_untrusted_fields` (CT / Functional) → BAC-27
  - `test_no_jobs_digest_includes_blocked_sources` (CT / Functional) → BAC-27
  - `uat_stepstone_sources_contribute_or_are_reported` (UAT / Acceptance; first scheduled run after merge) →
    BAC-26

### Story 6: StepStone reachability from the runner (spike)

- **Slug:** `stepstone-reachability`
- **Description:** Timeboxed investigation; the deliverable is a findings file, not code. The probe PR may be
  closed unmerged.
  - **Questions:**
    1. On the GitHub runner, what does StepStone return for the three configured URLs: timeout, 403 or 200?
       Does this vary by time of day (3 of the last 14 runs succeeded)?
    2. Does a **legitimate** route return StepStone postings reliably? The search-based sources
       `google_stepstone_at` / `google_stepstone_de` (`google_proxy`, `site:stepstone.*/jobs`) already exist: how
       many rows do they deliver, and do they cover what the three direct sources miss? Other candidates: a shorter
       timeout, or different standard request headers. Check `robots.txt` and the terms first. Do not try to get
       around an anti-bot block.
    3. Is the cost of the current 3 × 25 s timeouts acceptable, or should the attempts be shorter?
  - **Timebox:** 4 hours, and at most 3 manual `workflow_dispatch` probe runs on a throwaway branch.
  - **Findings:** `.sdlc/tasks/stepstone-reachability/findings.md`
  - **Consumers:** a follow-up repair story, added through `revise-plan` only if a legitimate route works. If
    none works, BAC-26 is met through the report from Stories 4–5, and the PRD risk "cannot be repaired"
    stands.
- **Business Acceptance Criteria covered:** BAC-26 (input to the decision)
- **Complexity:** spike
- **Dependencies:** None
- **Independently deployable:** N/A (no shipped code)
- **Value:** enabler → follow-up StepStone repair story, BAC-26
- **INVEST:** spike — exempt V/E/S; I✓ T✓ (findings answer each question)
- **Test names:**
  - `spike_findings_answer_questions_1_to_3` (UAT / Acceptance; review of `findings.md`) → BAC-26

### Story 7: Keep the stated city; city-states get their region

- **Slug:** `resolver-containment-city-states`
- **Description:** In `.github/scripts/locations.py` `normalize_location`, add the containment rule.
  - When the later parts contain the earlier place (e.g. `Graz, Steiermark, Österreich`), treat the parts as one
    hierarchical location and keep the first (most specific) place that resolves.
  - Otherwise, the parts are genuine alternatives, and the in-geography place closest to Vienna wins, as today
    (`Thalheim bei Wels, Wien` → Wien).
  - City-states: when the lookup reports no `state`/`region` (today `_to_german_market` then returns `—`), use
    the city name as the region (Wien, Berlin, Hamburg; Basel → `Basel-Stadt` as reported; check Bremen).

  No new lookups beyond the parts already resolved. Document the location rules in `docs/building-blocks.md`.
  Note in the docs that standardized-job-location BAC-5 now applies only to genuine alternatives.
- **Business Acceptance Criteria covered:** BAC-1, BAC-2, BAC-8, BAC-10, BAC-11
- **Complexity:** M
- **Dependencies:** None
- **Independently deployable:** Yes
- **Value:** user — postings show and score from the city the employer stated (Graz, Hamburg), not a country
  centre.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_hierarchical_location_keeps_stated_city` (CT / Functional) → BAC-1
  - `test_distance_measured_from_stated_city_hamburg` (CT / Functional; ≈743 km → 2.2 with today's tiers; read
    the expected value from the tiers if configurable-score-weights lands first) → BAC-2
  - `test_city_state_region_is_city_name` (CT / Functional) → BAC-8
  - `test_genuine_alternatives_pick_closest_to_vienna` (CT / Functional) → BAC-11
  - `test_already_correct_locations_unchanged` (CT / Functional; comstruct München, GetYourGuide Zürich) → BAC-10

### Story 8: Non-place text is never a place; lookup matches are validated

- **Slug:** `non-place-and-match-validation`
- **Description:** In `.github/scripts/locations.py`:
  - add a non-place recogniser (`remote`, `Home-Office`, `bundesweit`, `Europäische Union`, `hybrid`, …) that
    strips non-place parts before lookup, and keeps a recognisable country (`Germany (hybrid)` →
    `—, —, Deutschland`);
  - validate each lookup result: the returned name must match the queried part, otherwise treat it as unresolved.
    Apply the validation to cached records as well.

  Rank's re-normalization of AI-rewritten rows uses the same `normalize_location`, so BAC-19 needs no rank code
  change; prove it with a rank-level test.
- **Business Acceptance Criteria covered:** BAC-6, BAC-7, BAC-19
- **Complexity:** M
- **Dependencies:** Story 7 (same file)
- **Independently deployable:** Yes
- **Value:** user — no invented towns (Saarbrücken, Guntersblum) appear for remote or nationwide postings.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_non_place_text_yields_placeholder` (CT / Functional) → BAC-6
  - `test_country_kept_from_mixed_text` (CT / Functional) → BAC-7
  - `test_lookup_result_name_mismatch_rejected` (CT / Functional) → BAC-6, BAC-7
  - `test_ai_rewritten_location_follows_same_rules` (SIT / Functional; extends the existing
    `test_rank_renormalizes_ai_rewritten_location` in `test_rank_jobs.py`) → BAC-19

### Story 9: Non-DACH places are out of geography

- **Slug:** `country-level-out-of-geo`
- **Description:** In `.github/scripts/locations.py`:
  - keep resolving places within AT/DE/CH/IT;
  - when no part gets a validated DACH match, run **one** unrestricted lookup of the whole cleaned text (not per
    part) **only to classify the country**, so `London, England, Vereinigtes Königreich` and `Austin, TX` get a
    foreign country and are dropped by rank's existing `_row_out_of_geo`;
  - require a validated name match, so ambiguous names (`Linz`, `Bergheim`, `Thüringen`) still resolve inside
    DACH.

  The extra lookup counts against the location budget (`LOCATION_GEOCODE_MAX`, separate from the ranker's) and is
  cached like any other lookup. Update the ADR-0001 addressdetails bullet (country restriction and budget).
- **Business Acceptance Criteria covered:** BAC-12
- **Complexity:** M
- **Dependencies:** Story 8 (same file; uses match validation)
- **Independently deployable:** Yes
- **Value:** user — London and Texas postings no longer appear as DACH places in the digest.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_non_dach_place_classified_out_of_geo` (CT / Functional) → BAC-12
  - `test_us_state_abbreviation_out_of_geo` (CT / Functional; `Austin, TX`) → BAC-12
  - `test_ambiguous_dach_names_stay_in_dach` (CT / Functional; Linz, Bergheim, Thüringen) → BAC-12
  - `test_country_check_counts_against_budget` (CT / Non-Functional) → BAC-12

### Story 10: Location lookups fail loud; cache is versioned

- **Slug:** `location-lookup-fail-loud`
- **Description:** In `.github/scripts/locations.py` `_geocode_address_query` / `_geocode_address`, apply
  ADR-0002:
  - classify responses as `scoring._geocode_query` does: a network error, 429 or 5xx is retried with spacing,
    then raises `scoring.GeocodeUnavailable` (no import cycle: `scoring` does not import `locations`). Rank calls
    `normalize_location` inside `main` (`_renormalize_rows`), so its existing `_cli` maps the error to
    `EXIT_GEOCODE_UNAVAILABLE` (3) with no rank change;
  - a `200` with no match, or another 4xx, stays a legitimate miss (`None`, cached);
  - never cache a failure, including when a lookup is skipped because the per-run budget is exhausted;
  - add a version to `location_cache.json`. Today it is a flat `{place: record | null}` map with no version;
    write `{"version": 2, "places": {...}}` and ignore any file without the current version, so stored invented
    places and failure entries are dropped.

  Extend the ADR-0002 "Scope of application" to location lookups.
- **Business Acceptance Criteria covered:** BAC-17, BAC-18 (rank path)
- **Complexity:** M
- **Dependencies:** Story 9 (same file)
- **Independently deployable:** Yes. Until Story 15, a scrape-stage outage fails the scrape step with a
  traceback (still loud).
- **Value:** user — a one-off timeout no longer hides a city for all later runs; an outage stops the run instead
  of shipping wrong locations.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_lookup_retried_then_succeeds_hoexter` (CT / Functional) → BAC-17
  - `test_failed_lookup_not_cached` (CT / Functional) → BAC-17
  - `test_budget_exhaustion_not_cached` (CT / Functional; restricted and classification lookups) → BAC-17
  - `test_lookup_outage_raises_geocode_unavailable` (CT / Functional) → BAC-18
  - `test_legitimate_miss_cached_as_none` (CT / Functional) → BAC-17
  - `test_old_cache_version_ignored` (CT / Functional) → BAC-17
  - `test_rank_exits_3_on_location_outage` (SIT / Functional, `test_rank_jobs.py`) → BAC-18

### Story 11: Page location is read only from the posting's own ad

- **Slug:** `page-location-own-ad-only`
- **Description:** In `.github/scripts/scrape_jobs.py` `_fetch_job_page_location`:
  - read only JSON-LD `jobLocation` (schema.org `PostalAddress`: `addressLocality`, `addressRegion`,
    `addressCountry`). Today it falls back to visible page elements, the source of the `TX` suggestion rows;
  - remove the visible-element fallback (classes `job-location`, `location`, `ort`, `standort`, `place`);
  - add a search/category-page guard: no location from a page or result that is a job-search or category listing
    (e.g. "Aktuelle Jobs und Stellenangebote in Tirol - Stepstone"). Apply it in `_enrich_locations` before the
    fetch, and to the JSON-LD `jobLocation` path in `parse_google_jobs`;
  - search-result title or snippet text never sets the location.

  The number of page fetches and `SCRAPER_PAGE_LOCATION_ENRICH_MAX` are unchanged.
- **Business Acceptance Criteria covered:** BAC-3 (JSON-LD), BAC-9, BAC-13, BAC-14, BAC-15
- **Complexity:** M
- **Dependencies:** Story 4 (same file)
- **Independently deployable:** Yes
- **Value:** user — job-ad pages give real locations instead of "related jobs" text from other cities.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_page_location_from_jsonld_job_location` (CT / Functional) → BAC-3
  - `test_page_suggestion_text_ignored` (CT / Functional; Toptal fixture) → BAC-13
  - `test_search_or_category_page_yields_no_location` (CT / Functional) → BAC-14
  - `test_search_result_title_does_not_set_location` (CT / Functional; Affinidi) → BAC-15
  - `test_page_location_adds_no_fetches` (CT / Non-Functional) → BAC-9

### Story 12: LinkedIn job-ad header sets the location

- **Slug:** `linkedin-header-location`
- **Description:** In `.github/scripts/scrape_jobs.py`:
  - add a shared helper that reads the header location from the LinkedIn guest job-posting page
    (`https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/<id>`, top-card flavor bullet);
  - `_fetch_linkedin_job_language` today keeps only the description text (`_LINKEDIN_BODY_CACHE`) and discards
    the HTML. Call the helper at fetch time and cache the header location next to the body, on **both** of its
    cap paths (the German-marker `classify` path and `SCRAPER_LINKEDIN_LANG_ENRICH_MAX`);
  - the page is fetched only for rows that already get it (enrichment on, within the caps). Other LinkedIn rows
    keep their card location;
  - when the header names one place, it replaces the listing location (BAC-4). It never raises; an unparseable
    header leaves the location as it was.

  Add a trimmed guest-page HTML fixture under `.github/tests/fixtures/` (none exists today). Ship the helper as a
  shared helper for the it-role-classification sibling, and rebase that branch after merge.
- **Business Acceptance Criteria covered:** BAC-3, BAC-4, BAC-9
- **Complexity:** M
- **Dependencies:** Story 11 (same file)
- **Independently deployable:** Yes
- **Value:** user — LinkedIn postings show the city from the ad itself, which is more accurate than the search
  card.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_linkedin_header_location_parsed` (CT / Functional; fixture page) → BAC-3
  - `test_header_single_place_overrides_listing` (CT / Functional) → BAC-4
  - `test_unparseable_header_keeps_listing_location` (CT / Non-Functional) → BAC-4
  - `test_linkedin_header_adds_no_fetches` (CT / Non-Functional) → BAC-9

### Story 13: Reuse language-step HTML for the job-ad location

- **Slug:** `reuse-language-html-location`
- **Description:** In `.github/scripts/scrape_jobs.py`, share one per-run page-HTML cache between
  `_fetch_job_page_language` and `_fetch_job_page_location`.
  - They keep separate result caches (`_PAGE_LANG_CACHE`, `_PAGE_LOCATION_CACHE`) and caps
    (`SCRAPER_PAGE_LANG_ENRICH_MAX`=80, `SCRAPER_PAGE_LOCATION_ENRICH_MAX`=40). Before this story the same URL
    could be fetched twice; now the shared `_PAGE_HTML_CACHE` serves the second reader.
  - The language step runs inside the parsers (only for board-card rows with `allow_fetch=True`); location
    enrichment runs later, after dedup. So for those rows, Story 11's JSON-LD reader reads the location from the
    cached HTML with no request and no use of the location cap.
  - Rows the language step did not fetch keep today's location fetch, within its cap.

  The result is fewer page requests than today, never more.
- **Business Acceptance Criteria covered:** BAC-3, BAC-9
- **Complexity:** S
- **Dependencies:** Story 12 (same file)
- **Independently deployable:** Yes
- **Value:** user — more postings get a location from their own ad at no extra request cost.
- **INVEST:** I✓ V(user) E✓ S:S T✓
- **Test names:**
  - `test_location_read_from_language_step_html` (CT / Functional) → BAC-3
  - `test_no_second_fetch_for_language_step_url` (CT / Non-Functional; one request per URL across both steps) →
    BAC-9

### Story 14: Several places in the job's own title

- **Slug:** `multi-place-own-title`
- **Description:** In `.github/scripts/scrape_jobs.py`, when the job-ad header names one non-DACH place and the
  job's **own** title lists several places, treat them as genuine alternatives, so the DACH place closest to
  Vienna wins and the row is not excluded.
  - New wiring: extract the place segment of the own title (after `–`/`-`/`|`, separated by `/`), turn it into a
    comma-separated list, and pass it to `normalize_location`. Today `_normalize_locations` only reads
    `location`, and `clean_location_parts` splits only on commas.
  - Rows carry no field that marks a title as "own" vs "search result" (both are stored in `title`). So the own
    title is: the card title of `linkedin_api` rows, or the JSON-LD `title` from a job page the run already
    fetched (Stories 11–13), cached next to the page location. The `title` of a `google_proxy`/`search_proxy`
    row never counts.
  - Several places in body text never set the location.
- **Business Acceptance Criteria covered:** BAC-5, BAC-16, BAC-21
- **Complexity:** M
- **Dependencies:** Story 13 (same file), Story 7 (containment rule)
- **Independently deployable:** Yes
- **Value:** user — "VP Engineering – Munich / Sao Paulo / Remote" stays in the digest as München instead of being
  dropped as Brazil.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Test names:**
  - `test_own_title_places_override_foreign_header` (CT / Functional; FINN) → BAC-16
  - `test_body_text_places_do_not_set_location` (CT / Functional) → BAC-5
  - `test_search_result_title_never_decides_between_places` (CT / Functional) → BAC-21
  - `uat_location_target_after_warmup` (UAT / Acceptance; first scheduled run after the warm-up and this
    story) → BAC-20

### Story 15: Scrape exits with a distinct code on a lookup outage

- **Slug:** `scrape-lookup-outage-exit`
- **Description:** In `.github/scripts/scrape_jobs.py`, wrap `main` in a `_cli` that maps
  `scoring.GeocodeUnavailable` to exit code 3 with a `GEOCODE_UNAVAILABLE:` stderr line.
  - Define `EXIT_GEOCODE_UNAVAILABLE = 3` locally: importing it from `rank_jobs` would create a cycle
    (`rank_jobs` imports `scrape_jobs`). A test asserts it equals `rank_jobs.EXIT_GEOCODE_UNAVAILABLE`.
  - `_normalize_locations` and `_enrich_locations` have no `except` today; do not add one that would swallow the
    error. Parsers still never raise.
  - The `Scrape jobs` workflow step is not `continue-on-error`, so exit 3 fails the job there and then.
- **Business Acceptance Criteria covered:** BAC-18 (scrape path)
- **Complexity:** S
- **Dependencies:** Story 10 (raises the error), Story 14 (same file)
- **Independently deployable:** Yes
- **Value:** enabler → S16, BAC-18 (gives the validation loop a signal it can recognise)
- **INVEST:** I✓ V(enabler→S16) E✓ S:S T✓
- **Test names:**
  - `test_scrape_exits_3_on_location_outage` (CT / Functional) → BAC-18
  - `test_location_outage_not_swallowed_by_enrichment` (CT / Functional) → BAC-18
  - `test_scrape_exit_code_matches_rank` (CT / Non-Functional) → BAC-18

### Story 16: Validation loop does not retry a lookup outage

- **Slug:** `loop-no-retry-lookup-outage`
- **Description:** In `.github/scripts/test_scraper_loop.py`, the loop's own re-scrape today retries **any**
  non-zero exit, including 3; only the rank subprocess's exit 3 stops the loop. Treat a scrape exit code
  `EXIT_GEOCODE_UNAVAILABLE` the same way: stop and fail at once. Other scrape failures keep today's retry.
- **Business Acceptance Criteria covered:** BAC-18 (loop)
- **Complexity:** S
- **Dependencies:** Story 15
- **Independently deployable:** Yes
- **Value:** user — on an outage the run fails fast without re-hammering the public location service.
- **INVEST:** I✓ V(user) E✓ S:S T✓
- **Test names:**
  - `test_loop_does_not_retry_scrape_location_outage` (CT / Functional) → BAC-18
  - `test_loop_still_retries_other_scrape_failures` (CT / Functional) → BAC-18
  - `test_location_outage_fails_run_no_digest` (SIT / Acceptance) → BAC-18

### Story 17: Location lookup budget knob and warm-up input

- **Slug:** `location-budget-warmup-input`
- **Description:** In `.github/workflows/dach-exec-job-alerts.yml`:
  - set `LOCATION_GEOCODE_MAX: "150"` on the two steps that run `scrape_jobs.py` (Scrape jobs, and Validate
    scraper loop, whose re-scrape today falls back to `RANK_GEOCODE_MAX`=60). `scrape_extra.py` does not call
    `normalize_location`. Rank's re-normalization of AI-rewritten rows keeps the `RANK_GEOCODE_MAX` fallback
    (few rows);
  - add a `workflow_dispatch` input `location_geocode_max` (empty → 150) for the one-off warm-up.

  The single `actions/cache` step (restore, plus save after the job) stays; the cache file version comes from
  Story 10. Tests follow the existing raw-text workflow-test convention (`test_workflow_pool_step.py`). Document the operator warm-up step
  (budget 400) in `docs/scenarios.md` and in the PR description.
- **Business Acceptance Criteria covered:** BAC-20 (enabler), BAC-9
- **Complexity:** S
- **Dependencies:** Story 10 (cache version must ship before the warm-up)
- **Independently deployable:** Yes
- **Value:** enabler → BAC-20 (the region-unknown target is met only with the budget raise)
- **INVEST:** I✓ V(enabler→BAC-20) E✓ S:S T✓
- **Test names:**
  - `test_scrape_steps_set_location_geocode_max_150` (CT / Functional) → BAC-20
  - `test_dispatch_input_overrides_location_budget` (CT / Functional) → BAC-20
  - `test_location_budget_is_lookups_not_page_fetches` (CT / Non-Functional; page-fetch caps unchanged) → BAC-9

### Story 18: LinkedIn posting-header location for search-discovered ads

- **Status:** Complete; implementation #302 and verified combined regression repair.
- **Slug:** `linkedin-page-header-location`
- **Description:** Extend generic destination-page location enrichment to read the
  existing LinkedIn posting-header helper for verified own-ad LinkedIn URLs, even
  when the row came from a search source and its JSON-LD is absent or unmatched.
  Reuse HTML/result caches and fetch caps; preserve non-LinkedIn JSON-LD guards.
- **User report:** Imagetwin job `4501149663` has a stated `Wien, Wien, Österreich`
  header but an unknown digest location. Live access returned HTTP 429, so the
  exact row-level cause remains to be confirmed; the generic-reader gap is verified.
- **Business Acceptance Criteria covered:** BAC-3, BAC-9, BAC-13, BAC-14, BAC-15.
- **Complexity:** M
- **Dependencies:** Stories 11–15 (merged; same scraper). Independent of S16–S17.
- **Independently deployable:** Yes
- **Value:** user — recover explicitly stated job locations without company/title guesses.
- **INVEST:** I✓ V(user) E✓ S:M T✓
- **Specification:** [spec](../../tasks/linkedin-page-header-location/spec.md)
- **Test names:** `test_search_discovered_linkedin_header_location`,
  `test_linkedin_header_reuses_language_stage_html`,
  `test_linkedin_page_header_requires_own_ad`,
  `test_linkedin_header_fallback_and_specific_location`,
  `test_linkedin_page_location_respects_caps_and_failures`,
  `test_linkedin_search_title_and_company_never_set_location`.

## Field Mapping Table

| Target Field | Type | Required | Source Field | Source Location | Notes |
|---|---|---|---|---|---|
| `place` | string | no (`—`) | `address.city` / `town` / `village` | Nominatim Search API (`addressdetails=1`) | Existing `_to_place`; validated name match (S8) |
| `region` | string | no (`—`) | `address.state`; city name when absent | Nominatim | City-state rule (S7) |
| `country` | string | no (`—`) | `address.country` | Nominatim | DACH lookup; unrestricted lookup only to classify (S9) |
| `coords` | (lat, lon) | no | `lat`, `lon` | Nominatim | Distance to Vienna |
| listing location (raw) | string | no | `jobLocation.address.addressLocality` / `addressRegion` / `addressCountry` | schema.org `JobPosting` JSON-LD on an already-fetched page | S11, S13 |
| listing location (raw) | string | no | top-card flavor bullet | LinkedIn guest page `jobs-guest/jobs/api/jobPosting/<id>` | S12; unofficial contract, fixture-tested |
| `blocked_sources.<source>` | object | no | `host`, `cause`, `collected_before_block` | scrape `main` → `jobs_raw.json` | S4; read by the digest (S5) |

## Test Plan

| Story | Test Name | Business Acceptance Criterion | ITPF Level / Type | What it verifies | Risk mitigated |
|-------|-----------|-------------------------------|-------------------|------------------|----------------|
| 1 | `test_unknown_distance_scores_farthest_band` | BAC-22 | CT / Functional | `_distance_to_score(None) == 1.8` | Unknown (often foreign) postings outrank DACH ones |
| 1 | `test_unknown_location_never_outranks_hamburg` | BAC-22 | CT / Acceptance | English mgmt+IT: unknown 3.9 < Hamburg 4.0 | Reader sees Denver above Hamburg |
| 2 | `test_pool_contains_only_role_relevant_rows` | BAC-23 | CT / Functional | Every pool row passes the strict or relaxed gate | Irrelevant rows crowd out leadership roles |
| 2 | `test_pool_keeps_relaxed_gate_rows_for_shortfall` | BAC-23 | CT / Functional | Relaxed-only rows still enter the pool | Rank's shortfall fill starves |
| 2 | `test_pool_size_and_family_min_unchanged_after_gate` | BAC-23 | CT / Non-Functional | Target size, family min and AI bound unchanged | Pool contract breaks AI cost or the loop minimums |
| 2 | `test_pool_from_run_47029610844_fixture_keeps_wegait_and_leiter_fachbereich` | BAC-23 | SIT / Acceptance | Named Vienna-area roles reach the pool | Near-Vienna CTO roles keep being lost |
| 3 | `test_parse_karriere_at_prefers_posting_link_over_location_link` | BAC-24 | CT / Functional | Link is `/jobs/<id>`, not `/jobs/wien` | Rows open a city listing; AI marks them "listing" |
| 3 | `test_parse_karriere_at_skips_card_without_posting_link` | BAC-24 | CT / Functional | No row without a posting link | Unclickable rows in the digest |
| 3 | `test_parse_karriere_at_distinct_postings_have_distinct_links` | BAC-24 | CT / Functional | No shared link across postings | Dedup merges distinct jobs |
| 3 | `test_parse_karriere_at_keeps_active_card_fields` | BAC-24 | CT / Functional | Title, company and link of a live card kept | Normal path broken by the link change |
| 3 | `TestParseKarriereAtHrefEdgeCases` | BAC-24 | CT / Functional | Link rebuilt as `https://www.karriere.at/jobs/<id>`; other hosts, city links and empty cards give no row | Crafted href injects a link into the digest |
| 4 | `test_all_attempts_timed_out_skips_brand_across_tlds` | BAC-27 | CT / Functional | The brand-wide breaker is kept (existing) | Wasted 75 s timeouts per StepStone source |
| 4 | `test_timed_out_source_recorded_as_blocked_with_cause` | BAC-27 | CT / Functional | Host, `timeout`, N recorded | Silent zero rows |
| 4 | `test_brand_skipped_source_recorded_as_blocked` | BAC-27 | CT / Functional | `stepstone_at_hoe`/`stepstone_de_hoe` marked blocked | Operator thinks the source is broken |
| 4 | `test_http_403_after_retries_recorded_as_blocked` | BAC-27 | CT / Functional | Cause `HTTP 403` recorded | 403 blocks hidden as generic failures |
| 4 | `test_mixed_or_single_failure_not_recorded_as_blocked` | BAC-27 | CT / Functional | Mixed, single-attempt or 404 failures give no cause | Ordinary failures reported as blocks |
| 4 | `test_successful_fetch_clears_stale_block_cause` | BAC-27 | CT / Functional | A later 200 clears the cause | A recovered source still shown as blocked |
| 4 | `test_blocked_source_keeps_rows_collected_before_block` | BAC-27 | SIT / Functional | N rows kept, N recorded | Data lost on a partial block |
| 4 | `test_html_fallback_block_not_reported` | BAC-27 | SIT / Functional | Unparsed html fallback block not reported | False "blocked" alarm for jobs_ch |
| 4 | `test_skipped_fallback_with_stale_cause_not_reported` | BAC-27 | SIT / Functional | A fallback that was not fetched is not looked up | Old cause reported as a new block |
| 4 | `test_no_block_writes_empty_blocked_sources` | BAC-27 | SIT / Functional | Key present and `{}` | Story 5 reader breaks on a missing key |
| 4 | `test_strict_mode_still_exits_on_blocked_source` | BAC-27 | SIT / Functional | Strict mode exits 2, nothing written | Block report changes strict-mode semantics |
| 4 | `test_blocked_sources_written_to_jobs_raw_and_run_succeeds` | BAC-27, BAC-26 | SIT / Functional | `blocked_sources` in raw JSON; exit 0; `stats` ints unchanged | Run fails or consumers break |
| 5 | `test_digest_header_lists_blocked_sources` | BAC-27 | CT / Functional | Header line per blocked source with N | Reader unaware of missing boards |
| 5 | `test_digest_header_omits_blocked_line_when_none` | BAC-27 | CT / Functional | No noise when nothing is blocked | Misleading header |
| 5 | `test_digest_survives_missing_raw_file` | BAC-27 | CT / Non-Functional | Digest still published | Report feature blocks the digest |
| 5 | `test_digest_survives_malformed_raw_metadata` | BAC-27 | CT / Non-Functional | Invalid JSON, metadata shapes, and read errors warn and fall back safely | Malformed sidecar blocks issue publication |
| 5 | `test_digest_malformed_records_warn_and_render_no_lines` | BAC-27 | CT / Functional | Boolean, string, and negative counts warn and do not render | Invalid counts are published |
| 5 | `test_digest_header_escapes_untrusted_fields` | BAC-27 | CT / Functional | Malformed Markdown fields cannot alter the public issue; valid rows still render | Block metadata creates links, headings, or extra digest lines |
| 5 | `test_no_jobs_digest_includes_blocked_sources` | BAC-27 | CT / Functional | Empty-jobs issue includes valid block lines | Fully blocked scrape publishes no explanation |
| 5 | `uat_stepstone_sources_contribute_or_are_reported` | BAC-26 | UAT / Acceptance | Each StepStone source has ≥1 row or a Blocked line | Silent board loss continues |
| 6 | `spike_findings_answer_questions_1_to_3` | BAC-26 | UAT / Acceptance | `findings.md` answers each question with run evidence | Repair attempted blindly, or not at all |
| 7 | `test_hierarchical_location_keeps_stated_city` | BAC-1 | CT / Functional | `Graz, Steiermark, Österreich` kept | Stated city replaced by `—` |
| 7 | `test_distance_measured_from_stated_city_hamburg` | BAC-2 | CT / Functional | ≈743 km score, not ≈538 km | Wrong distance ranking |
| 7 | `test_city_state_region_is_city_name` | BAC-8 | CT / Functional | Wien/Berlin/Hamburg regions | Region unknown for the largest cities |
| 7 | `test_genuine_alternatives_pick_closest_to_vienna` | BAC-11 | CT / Functional | `Thalheim bei Wels, Wien` → Wien | Regression of standardized-job-location BAC-5 |
| 7 | `test_already_correct_locations_unchanged` | BAC-10 | CT / Functional | comstruct and GetYourGuide unchanged | Good locations regress |
| 8 | `test_non_place_text_yields_placeholder` | BAC-6 | CT / Functional | `remote` etc. → `—, —, —` | Invented towns shown and scored |
| 8 | `test_country_kept_from_mixed_text` | BAC-7 | CT / Functional | `Germany (hybrid)` → `—, —, Deutschland` | Guntersblum invented |
| 8 | `test_lookup_result_name_mismatch_rejected` | BAC-6, BAC-7 | CT / Functional | Mismatched result treated as unresolved | Fuzzy lookup invents places |
| 8 | `test_ai_rewritten_location_follows_same_rules` | BAC-19 | SIT / Functional | Rank re-normalization gives `Remote` → `—` and Graz text → Graz | AI rewrites bypass the rules |
| 9 | `test_non_dach_place_classified_out_of_geo` | BAC-12 | CT / Functional | London → foreign → excluded | Foreign jobs shown as DACH |
| 9 | `test_us_state_abbreviation_out_of_geo` | BAC-12 | CT / Functional | `Austin, TX` excluded | US jobs shown as DACH |
| 9 | `test_ambiguous_dach_names_stay_in_dach` | BAC-12 | CT / Functional | Linz/Bergheim/Thüringen stay DACH | DACH jobs wrongly excluded |
| 9 | `test_country_check_counts_against_budget` | BAC-12 | CT / Non-Functional | Extra lookup is budgeted | Nominatim policy breach |
| 10 | `test_lookup_retried_then_succeeds_hoexter` | BAC-17 | CT / Functional | Höxter resolved after one timeout | A blip loses a city |
| 10 | `test_failed_lookup_not_cached` | BAC-17 | CT / Functional | No cache entry after a failure | City hidden on all later runs |
| 10 | `test_lookup_outage_raises_geocode_unavailable` | BAC-18 | CT / Functional | Raises after the retries | Outage ships wrong locations |
| 10 | `test_legitimate_miss_cached_as_none` | BAC-17 | CT / Functional | 200/no match is still cached | Re-querying unknown places every run |
| 10 | `test_old_cache_version_ignored` | BAC-17 | CT / Functional | Old file not loaded | Stored invented places survive |
| 10 | `test_rank_exits_3_on_location_outage` | BAC-18 | SIT / Functional | Rank exits 3 on an outage during re-normalization | Rank swallows the outage |
| 11 | `test_page_location_from_jsonld_job_location` | BAC-3 | CT / Functional | JSON-LD place used | Location missing despite page data |
| 11 | `test_page_suggestion_text_ignored` | BAC-13 | CT / Functional | Toptal → `—, —, Österreich` | `TX`/Oberbalbach rows |
| 11 | `test_search_or_category_page_yields_no_location` | BAC-14 | CT / Functional | Category page → `—, —, —` | A region invented from a category page |
| 11 | `test_search_result_title_does_not_set_location` | BAC-15 | CT / Functional | Affinidi → `—, —, —` | Decision 3 violated |
| 11 | `test_page_location_adds_no_fetches` | BAC-9 | CT / Non-Functional | Fetch count unchanged | More requests, more rate-limit risk |
| 12 | `test_linkedin_header_location_parsed` | BAC-3 | CT / Functional | Header place extracted | LinkedIn rows stay unknown |
| 12 | `test_header_single_place_overrides_listing` | BAC-4 | CT / Functional | Header wins | Listing approximations kept |
| 12 | `test_unparseable_header_keeps_listing_location` | BAC-4 | CT / Non-Functional | Never raises; listing kept | Markup change breaks the scrape |
| 12 | `test_linkedin_header_adds_no_fetches` | BAC-9 | CT / Non-Functional | Fetch count unchanged | LinkedIn throttling |
| 13 | `test_location_read_from_language_step_html` | BAC-3 | CT / Functional | Location from cached HTML | Lost recovery opportunity |
| 13 | `test_no_second_fetch_for_language_step_url` | BAC-9 | CT / Non-Functional | One request per URL | Doubled page requests |
| 14 | `test_own_title_places_override_foreign_header` | BAC-16 | CT / Functional | FINN → München, not excluded | DACH roles dropped as foreign |
| 14 | `test_body_text_places_do_not_set_location` | BAC-5 | CT / Functional | Body lists ignored | Location guessed from prose |
| 14 | `test_search_result_title_never_decides_between_places` | BAC-21 | CT / Functional | Google title → `—, —, —` | Decision 3 violated |
| 14 | `uat_location_target_after_warmup` | BAC-20 | UAT / Acceptance | 0 invented places; region unknown ≤40% | PRD outcome not met |
| 15 | `test_scrape_exits_3_on_location_outage` | BAC-18 | CT / Functional | Exit code 3 + stderr marker | Loop cannot tell an outage from a flaky scrape |
| 15 | `test_location_outage_not_swallowed_by_enrichment` | BAC-18 | CT / Functional | No broad `except` hides it | Outage silently degrades locations |
| 15 | `test_scrape_exit_code_matches_rank` | BAC-18 | CT / Non-Functional | Scrape and rank use the same code 3 | Loop misses one stage's outage |
| 16 | `test_loop_does_not_retry_scrape_location_outage` | BAC-18 | CT / Functional | Loop stops on exit 3 | Re-hammering Nominatim |
| 16 | `test_loop_still_retries_other_scrape_failures` | BAC-18 | CT / Functional | Other failures still retried | Flaky scrapes fail the run |
| 16 | `test_location_outage_fails_run_no_digest` | BAC-18 | SIT / Acceptance | Non-zero loop exit; no digest | Digest with wrong locations |
| 17 | `test_scrape_steps_set_location_geocode_max_150` | BAC-20 | CT / Functional | Env set on all scrape steps | Target missed at budget 50 |
| 17 | `test_dispatch_input_overrides_location_budget` | BAC-20 | CT / Functional | Input → env; empty → 150 | Warm-up impossible |
| 17 | `test_location_budget_is_lookups_not_page_fetches` | BAC-9 | CT / Non-Functional | Page-fetch caps unchanged | Budget raise adds page requests |

### Follow-up verification (Story 18)

| Test | BAC | Type |
|---|---|---|
| `test_search_discovered_linkedin_header_location` | BAC-3 | CT / Functional |
| `test_linkedin_header_reuses_language_stage_html` | BAC-9 | CT / Non-Functional |
| `test_linkedin_page_header_requires_own_ad` | BAC-13, BAC-14 | CT / Functional |
| `test_linkedin_header_fallback_and_specific_location` | BAC-3 | CT / Functional |
| `test_linkedin_page_location_respects_caps_and_failures` | BAC-9 | CT / Non-Functional |
| `test_linkedin_search_title_and_company_never_set_location` | BAC-13, BAC-15 | CT / Functional |

These extend the coverage below for search-discovered LinkedIn ads. See the
[Story 18 spec](../../tasks/linkedin-page-header-location/spec.md) for assertions.

## BAC Coverage Matrix

| BAC | Stories | Tests | Covered? |
|-----|---------|-------|----------|
| BAC-1 | S7 | test_hierarchical_location_keeps_stated_city | ✓ |
| BAC-2 | S7 | test_distance_measured_from_stated_city_hamburg | ✓ |
| BAC-3 | S11, S12, S13 | test_page_location_from_jsonld_job_location, test_linkedin_header_location_parsed, test_location_read_from_language_step_html | ✓ |
| BAC-4 | S12 | test_header_single_place_overrides_listing, test_unparseable_header_keeps_listing_location | ✓ |
| BAC-5 | S14 | test_body_text_places_do_not_set_location | ✓ |
| BAC-6 | S8 | test_non_place_text_yields_placeholder, test_lookup_result_name_mismatch_rejected | ✓ |
| BAC-7 | S8 | test_country_kept_from_mixed_text, test_lookup_result_name_mismatch_rejected | ✓ |
| BAC-8 | S7 | test_city_state_region_is_city_name | ✓ |
| BAC-9 | S11, S12, S13, S17 | test_page_location_adds_no_fetches, test_linkedin_header_adds_no_fetches, test_no_second_fetch_for_language_step_url, test_location_budget_is_lookups_not_page_fetches | ✓ |
| BAC-10 | S7 | test_already_correct_locations_unchanged (+ `TEST_MIN_*` checked by the validation loop on every run) | ✓ |
| BAC-11 | S7 | test_genuine_alternatives_pick_closest_to_vienna | ✓ |
| BAC-12 | S9 | test_non_dach_place_classified_out_of_geo, test_us_state_abbreviation_out_of_geo, test_ambiguous_dach_names_stay_in_dach, test_country_check_counts_against_budget | ✓ |
| BAC-13 | S11 | test_page_suggestion_text_ignored | ✓ |
| BAC-14 | S11 | test_search_or_category_page_yields_no_location | ✓ |
| BAC-15 | S11 | test_search_result_title_does_not_set_location | ✓ |
| BAC-16 | S14 | test_own_title_places_override_foreign_header | ✓ |
| BAC-17 | S10 | test_lookup_retried_then_succeeds_hoexter, test_failed_lookup_not_cached, test_legitimate_miss_cached_as_none, test_old_cache_version_ignored | ✓ |
| BAC-18 | S10, S15, S16 | test_lookup_outage_raises_geocode_unavailable, test_rank_exits_3_on_location_outage, test_scrape_exits_3_on_location_outage, test_location_outage_not_swallowed_by_enrichment, test_scrape_exit_code_matches_rank, test_loop_does_not_retry_scrape_location_outage, test_loop_still_retries_other_scrape_failures, test_location_outage_fails_run_no_digest | ✓ |
| BAC-19 | S8 | test_ai_rewritten_location_follows_same_rules | ✓ |
| BAC-20 | S14 (UAT), S17 | uat_location_target_after_warmup, test_scrape_steps_set_location_geocode_max_150, test_dispatch_input_overrides_location_budget | ✓ |
| BAC-21 | S14 | test_search_result_title_never_decides_between_places | ✓ |
| BAC-22 | S1 | test_unknown_distance_scores_farthest_band, test_unknown_location_never_outranks_hamburg | ✓ |
| BAC-23 | S2 | test_pool_contains_only_role_relevant_rows, test_pool_keeps_relaxed_gate_rows_for_shortfall, test_pool_size_and_family_min_unchanged_after_gate, test_pool_from_run_47029610844_fixture_keeps_wegait_and_leiter_fachbereich | ✓ |
| BAC-24 | S3 | test_parse_karriere_at_prefers_posting_link_over_location_link, test_parse_karriere_at_skips_card_without_posting_link, test_parse_karriere_at_distinct_postings_have_distinct_links, test_parse_karriere_at_keeps_active_card_fields, TestParseKarriereAtHrefEdgeCases | ✓ |
| BAC-25 | — | Dropped (user decision 2026-12-04) | n/a |
| BAC-26 | S4, S5, S6 | test_blocked_sources_written_to_jobs_raw_and_run_succeeds, uat_stepstone_sources_contribute_or_are_reported, spike_findings_answer_questions_1_to_3 | ✓ |
| BAC-27 | S4, S5 | S4 and S5 test sets | ✓ |

## Sequencing Strategy

- **Ship first, in parallel:** S1, S2, S3, S6 and S7 have no dependencies and touch different code files
  (`scoring.py`, `pool_jobs.py`, `scrape_jobs.py`, none, `locations.py`).
  - Doc overlap: S1, S2 and S7 all edit `docs/building-blocks.md`. Rebase the later PRs after each merge
    (`shared.md`).
- **`locations.py` chain:** S7 → S8 → S9 → S10.
- **`scrape_jobs.py` chain:** S3 → S4 → S11 → S12 → S13 → S14 → S15. The two chains join at S14 (needs S7) and
  S15 (needs S10).
  S18 follows S15 in that file, independently of S16–S17; it may ship before those
  stories to address the reported LinkedIn location gap.
- **Critical path:** S3 → S4 → S11 → S12 → S13 → S14 → S15 → S16 (8 stories). The `locations.py` chain (4) runs
  alongside it.
- **Warm-up timing:** after S10 (cache version) and S17 (dispatch input) merge, the operator runs the warm-up
  once, before the next scheduled run. Later stories (S11–S14) add few new places, which the 150/run budget
  absorbs.
- **BAC-20 check:** on the first scheduled run after the warm-up **and** after S14 has merged.
- **Sibling PRDs:**
  - S12 ships the LinkedIn header helper that it-role-classification reuses; whichever lands second rebases.
  - S1 changes the "unknown distance" baseline that configurable-score-weights moves into config; whichever lands
    second carries the 1.8 value.
- **S6 (spike)** can run any time. If it finds a legitimate route, add a repair story through `revise-plan`
  (it will touch `scrape_jobs.py` and `sources.json`, so it is sequenced after the chain story then in flight).
- **No feature flags.** Each story is backward-compatible. S10 alone already fails loudly (traceback) on a
  scrape-stage outage; S15–S16 turn that into a clean, non-retried exit.

## External Action Items

| Action | Repository | What to change | Owner/Team | Blocks Story |
|--------|-----------|----------------|------------|--------------|
| One-off location-cache warm-up | `EnnioTorre/dach-exec-job-alerts` (Actions UI, no code) | Run `dach-exec-job-alerts` manually with `location_geocode_max=400` once after S10 and S17 merge, before the next scheduled run | Repo maintainer | BAC-20 check (S14 UAT) |

## Follow-ups found during delivery

Not covered by any BAC in this PRD; candidates for a new PRD or a `revise-plan`.

- **Second-pass rows never reach the published rank** (found by the gap-critic on #238; already true on `main`).
  The "Re-rank after second pass" step runs `rank_jobs.py`, which prefers `jobs_raw_ai.json`, then
  `jobs_pool.json`, then `jobs_raw.json`. `scrape_extra.py` merges its rows into `jobs_raw.json` only, so the
  re-rank reads the first-pass pool and drops them. Fix: re-run `pool_jobs.py` (and AI pre-rank) after the
  second pass, or merge extra rows through the pool.
- **Blocked hosts are invisible to AI source suggestions** (found by the gap-critic on #244). With AI on,
  `ai_suggest_sources.py` reads only `stats`, so a blocked source looks like a broken URL and it may suggest more
  URLs on the same blocked host. `scrape_extra.py` then fetches them in a new process (breaker reset) and logs only
  `SKIP`. Fix: pass `blocked_sources` to the suggester and skip blocked hosts.
- **`blocked_sources` and digest postings can come from different passes** (gap-critic on #244). A validation-loop
  re-scrape rewrites `jobs_raw.json`, while the rank still prefers `jobs_raw_ai.json`. Same root cause as the
  second-pass item above.

## Delivery Status

| Story | Status | Evidence |
|-------|--------|----------|
| S1 | ✅ merged | #235 |
| S2 | ✅ merged | #238 |
| S3 | ✅ merged | #241 |
| S4 | ✅ merged | #244 |
| S5 | ✅ merged | #250 |
| S6 | ✅ complete | [findings](../../tasks/stepstone-reachability/findings.md) |
| S7 | ✅ merged | #255 |
| S8 | ✅ merged | #258 |
| S9 | ⚠ merged; follow-up required | #261 — see [finalisation](../../tasks/country-level-out-of-geo/finalisation.md) |
| S10 | ✅ merged | #267 (cache v2), #264 (fail-loud resolver) — see [finalisation](../../tasks/location-lookup-fail-loud/finalisation.md) |
| S11 | ✅ merged | #281 — see [finalisation](../../tasks/page-location-own-ad-only/finalisation.md) |
| S12 | ✅ merged | #284 — see [finalisation](../../tasks/linkedin-header-location/finalisation.md) |
| S13 | ✅ merged | #287 — see [finalisation](../../tasks/reuse-language-html-location/finalisation.md) |
| S14 | ✅ merged | #289 — see [finalisation](../../tasks/multi-place-own-title/finalisation.md) |
| S15 | ✅ merged | #294 — see [finalisation](../../tasks/scrape-lookup-outage-exit/finalisation.md) |
| S16 | ✅ merged | #298 — see [finalisation](../../tasks/loop-no-retry-lookup-outage/finalisation.md) |
| S17 | ✅ merged; main warm-up complete; scheduled acceptance pending | #300, #355 — see [finalisation](../../tasks/location-budget-warmup-input/finalisation.md); main run `52492119034`, digest #357, cache saved; scheduled BAC-20 pending |
| S18 | ✅ merged and verified | #302, #345 — digests #339, #346 and #352; [finalisation](../../tasks/linkedin-page-header-location/finalisation.md) |
