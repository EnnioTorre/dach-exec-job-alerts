# Building blocks

Grouped by pipeline capability. Line numbers are approximate anchors into the source files.

## Capability: Source configuration & validation

**Module:** [.github/scripts/scrape_jobs.py](../.github/scripts/scrape_jobs.py) (config section) ·
[.github/config/sources.json](../.github/config/sources.json)

| Symbol | File:line | Responsibility | Key signature | Depends on |
|---|---|---|---|---|
| `_load_source_config` | scrape_jobs.py:159 | Load + validate registry; raise `ValueError` on duplicate name / unknown type | `(path) -> (sources, fallbacks)` | `_KNOWN_SOURCE_TYPES`, `_build_source_url` |
| `_KNOWN_SOURCE_TYPES` | scrape_jobs.py:76 | Allowed `type` set: `html, rss, google_proxy, search_proxy, json_api, linkedin_api` | const set | — |
| `_build_source_url` | scrape_jobs.py:96 | Template URL from entry (linkedin_api / google_proxy, role terms via `keyword_set` + a google `{roles}` slot) unless explicit `url` | `(entry, keyword_sets) -> url` | — |
| `sources.json` | config | Scrape targets + `fallbacks` (search role terms live in `position_filter.json` `search_keyword_sets`) | JSON | consumed by loader |

## Capability: Fetch, rate-limit & provider fallback

**Module:** [.github/scripts/scrape_jobs.py](../.github/scripts/scrape_jobs.py) (network section)

| Symbol | File:line | Responsibility | Key signature | Depends on |
|---|---|---|---|---|
| `fetch` | scrape_jobs.py:465 | HTTP GET with pre-emptive rate limiting; returns `None` on error/429 (LinkedIn 429: one backoff retry, then breaker); a block (all attempts timed out, or 403 on every attempt) is recorded in `_FETCH_BLOCK_CAUSE[url]` | `(url, ...) -> str \| None` | `TokenBucket`, `_ssl_verify_option` |
| `TokenBucket` | scrape_jobs.py:301 | Pre-emptive per-domain rate limiter (prevents 429s) | `.consume(tokens) -> float` | — |
| `_RATE_LIMIT_CONFIG` | scrape_jobs.py:383 | Per-domain refill rates (google 0.02 … default 0.5) | const dict | — |
| `_domain_family` | scrape_jobs.py:428 | Canonical domain key for limiter selection | `(url) -> str` | — |
| `_fetch_google_proxy_via_provider` | scrape_jobs.py:743 | Provider chain: SearXNG → Google CSE → SerpAPI → Zenserp | `(url, name) -> results` | `_parse_searxng_results`, `_parse_google_cse_results`, `_parse_serp_provider_results` |
| `_ssl_verify_option` | scrape_jobs.py:411 | Resolve CA bundle / insecure-fallback for requests | `() -> verify` | env: `SCRAPER_CA_BUNDLE` |

## Capability: Parsing (source content → job dicts)

**Module:** [.github/scripts/scrape_jobs.py](../.github/scripts/scrape_jobs.py) (parser section)

| Symbol | File:line | Responsibility | Returns |
|---|---|---|---|
| `_parse_source_content` | scrape_jobs.py:2063 | Router: dispatch by `type` to the right parser | `list[job]` |
| `PARSER_MAP` | scrape_jobs.py:2044 | `html` source `name` → site-specific parser | dict |
| `parse_stepstone` | scrape_jobs.py:2020 | Stepstone.at/.de HTML cards | `list[job]` |
| `parse_karriere_at` | scrape_jobs.py:2068 | Karriere.at HTML cards (location → Austria); link rebuilt as `https://www.karriere.at/jobs/<id>` from the card's posting link; cards without one (expired ads) are skipped | `list[job]` |
| `parse_jobs_ch` | scrape_jobs.py:2112 | jobs.ch HTML cards (location → Switzerland) | `list[job]` |
| `parse_rss` | scrape_jobs.py:1053 | RSS 2.0 / Atom + proxy-feed redirect unwrap | `list[job]` |
| `parse_json_jobs` | scrape_jobs.py:1097 | JSON APIs (Arbeitnow backfill); DACH-filter | `list[job]` |
| `parse_linkedin_guest_api` | scrape_jobs.py:1975 | LinkedIn guest `seeMoreJobPostings` endpoint | `list[job]` |
| `parse_google_jobs` | scrape_jobs.py:1356 | SERP HTML (JSON-LD → cards → `<a>` fallback) | `list[job]` |
| `extract_jsonld_jobs` / `normalize_jsonld` | scrape_jobs.py:932 / 955 | JSON-LD `JobPosting` extraction + normalization | raw / job |
| `_extract_search_result_url` | scrape_jobs.py:1250 | Unwrap Google/Bing/DDG redirect wrappers | `(href) -> url` |

## Capability: Language detection

**Module:** [.github/scripts/scrape_jobs.py](../.github/scripts/scrape_jobs.py) (language section)

| Symbol | File:line | Responsibility |
|---|---|---|
| `detect_job_language` | scrape_jobs.py:1572 | Main entry: tag → html markers → body → audience markers → fetch → domain default → `""` |
| `_body_language` | scrape_jobs.py:1560 | Body-text detection (German marker or ≥40 chars) |
| `_audience_marker_lang` | scrape_jobs.py:1547 | High-precision German signals `(m/w/d)`, `:in`, Deutschkenntnisse |
| `_infer_language_hint` | scrape_jobs.py:1668 | Dependency-free fallback scoring (umlauts, function words, job stems) + optional `langdetect` |
| `_serp_lang_hint` | scrape_jobs.py:1831 | Language for proxy/SERP rows (never trusts title prose) |

## Capability: Ranking (filter + dedup)

**Module:** [.github/scripts/rank_jobs.py](../.github/scripts/rank_jobs.py)

| Symbol | File | Responsibility | Key signature |
|---|---|---|---|
| `main` | rank_jobs.py | Orchestrate filter→dedup→score→diversify→cap→write | `() -> None` |
| `is_relevant` | rank_jobs.py | Strict relevance gate (role + IT signal + domain); excludes LinkedIn Entry level / Internship rows; confirms an ambiguous LinkedIn title with a strong body term plus, when captured, an IT industry | `(job) -> bool` |
| `is_relevant_relaxed` | rank_jobs.py | Looser gate to backfill to target count | `(job) -> bool` |
| `_hard_reject_common` | rank_jobs.py | Shared hard-reject (bad URL/title/AI reject) | `(job) -> bool` |
| `_has_it_signal` | rank_jobs.py | Require IT keyword in title/company | `(job) -> bool` |
| `_title_excluded` | rank_jobs.py | Exclude junior / commercial / off-focus titles (shared by both gates) | `(title) -> bool` |
| `_strong_it_terms` | rank_jobs.py | Strong IT terms = `it_signal_terms` − `weak_body_terms`; a weak word alone never confirms a body | `() -> list[str]` |
| `_hardware_dominated` | rank_jobs.py | Exclude a body naming more hardware than software: H=distinct `hardware_body_terms`, S=distinct strong terms, excluded when `H≥1 and S≤2·H`; skipped for a strong-software or CTO title (Story 4) | `(job) -> bool` |
| `_named_leadership_it_focus` | rank_jobs.py | Recognize explicit Head of IT titles (including IT-Leiter and Leiter IT). For Engineering Manager, Head of Product, and Head of Development, require an IT title or software/IT ownership in the ad; Engineering Manager also retains the existing LinkedIn IT-context check. An employer name alone does not establish the job function. | `(job, title) -> bool or None` |
| `_has_linkedin_it_context` | rank_jobs.py | Confirm an ambiguous LinkedIn row when its retained `body_text` carries a **strong** IT term and, if LinkedIn `industries` were captured, one is an IT industry (Stories 3/7; no industry → body rule alone) | `(job) -> bool` |
| `_has_it_industry` | rank_jobs.py | Case-insensitive substring match of `it_industries` in the row's LinkedIn `industries` string | `(job) -> bool` |
| `_linkedin_confirmation_counts` | rank_jobs.py | Strict-pass rows confirmed by the LinkedIn body, split `it_industry` vs `body_only` (no criteria); logged and written as `linkedin_confirmations` in `jobs_ranked.json`. Pairs with the scrape log's `… fetched without job criteria` count (Story 10) | `(relevant) -> dict[str, int]` |
| `_seniority_excluded` | rank_jobs.py | Exclude LinkedIn `seniority` in `excluded_seniority` (Entry level / Internship), in both gates | `(job) -> bool` |
| `_source_domain_ok` | rank_jobs.py | URL must match source platform domain | `(job) -> bool` |
| `fingerprint` | rank_jobs.py | Dedup key `title\|company` (normalized) | `(job) -> str` |
| `_funnel_by` / `ranked_funnel` | rank_jobs.py | Per-source & per-family funnel counts (pool → reached → passed → shortlisted) written to `jobs_ranked.json` for the honest digest | `(key_fn, pool, reached, passed, shortlisted) -> dict` |
| `excluded_areas` / `non_it_excluded` | [position_filter.json](../.github/config/position_filter.json) | Hard exclude lists (sales, industrial, mechanical…), loaded via `position_filter.POSITION_FILTER` | config lists |
| `junior_markers` / `commercial_terms` / `off_focus_roles` | [position_filter.json](../.github/config/position_filter.json) | Title-exclusion lists for the shared `_title_excluded` gate (junior, commercial, off-focus Data-AI / IT-security) | config lists |
| `weak_body_terms` / `hardware_body_terms` / `it_industries` / `excluded_seniority` | [position_filter.json](../.github/config/position_filter.json) | Classification lists: weak vs strong body split (Story 3), hardware-dominance (Story 4), LinkedIn industry/seniority confirmation (Story 7) | config lists |
| `BAD_URL_PATTERNS` / `NON_JOB_TITLE_PATTERNS` | rank_jobs.py | Reject listing/search pages & non-job titles | const |

## Capability: Scoring (shared) & geolocation

**Modules:** [.github/scripts/scoring.py](../.github/scripts/scoring.py) (scorer + geocoding),
[.github/scripts/text_match.py](../.github/scripts/text_match.py) (shared `_contains_any` /
`_contains_keyword` matchers). Extracted from `rank_jobs.py` so the final rank and future stages
score by one formula.

Location normalization lives in [.github/scripts/locations.py](../.github/scripts/locations.py).
For a hierarchical value such as `Graz, Steiermark, Österreich`, it keeps the most-specific
resolved city; administrative components do not replace that city. Genuine multiple-place
alternatives still prefer an in-geography result and then the one closest to Vienna. This narrows
standardized-job-location BAC-5: nearest-to-Vienna selection applies only to genuine alternatives,
not to a city followed by its region and country. If the region is missing, Wien, Berlin, and
Hamburg use their city name as the region; other locations retain the unknown-region placeholder.
Known non-place terms such as `Remote`, `hybrid`, `Home-Office`, `bundesweit`, and `EU` are skipped;
recognized country text is retained when mixed with a non-place qualifier. Resolver results and
cache hits are accepted only when their normalized name matches the query and their Nominatim
category is an inhabited place or administrative area. Older cache entries without validation
metadata are treated as unresolved.
If restricted part lookups find no in-geography match, one whole-query lookup may classify a
validated foreign country only; it is charged to the same budget/cache and never supplies a place
or coordinates.

| Symbol | File | Responsibility | Key signature |
|---|---|---|---|
| `normalize_location` | locations.py | Skip known non-place text, validate geocoder/cache matches, resolve hierarchical locations to their stated city, and choose nearest-to-Vienna only for genuine alternatives; preserve `{place, region, country, coords, display}` | `(raw) -> location` |
| `score_job` | scoring.py | Weights from `.github/config/scoring.json` (defaults `0.35·loc + 0.35·lang + 0.30·relevance`), clamp [1,5] | `(job) -> float` |
| `vienna_distance_score` | scoring.py | Configured distance bands/unknown score from scoring.json; **geolocated** Vienna origin (Nominatim), no static coordinate table | `(location) -> float` |
| `language_score` | scoring.py | `scoring.json` language scores (defaults en=5.0, de=3.0, other=1.2); detection unchanged | `(hint, company) -> float` |
| `it_management_focus_score` | scoring.py | Seven configured `role_fit` values in scoring.json (defaults mgmt+IT=5.0 … excluded/no-signal=1.0); title classification unchanged | `(title) -> float` |
| `_geocode` / `GeocodeUnavailable` | scoring.py | Bounded, cached, retried Nominatim lookup; **raises on outage** (ADR-0002), unknown (configured score, default farthest band) on miss/disabled | `(location) -> coords \| None` |

## Capability: Score + pool (merit pipeline)

**Module:** [.github/scripts/pool_jobs.py](../.github/scripts/pool_jobs.py) — the fair-access stage
between scrape and rank ([ADR-0003](adrs/ADR-0003-merit-based-ranking-pipeline.md)). Reads
`jobs_raw.json`, writes the bounded candidate pool `jobs_pool.json`.

| Symbol | File | Responsibility | Key signature |
|---|---|---|---|
| `main` | pool_jobs.py | Load → role gate → score → cap relaxed rows → build pool → write envelope (`GeocodeUnavailable` propagates; cache saved in `finally`) | `() -> None` |
| `_role_gate` | pool_jobs.py | Keep rows passing `rank_jobs.is_relevant` **or** `is_relevant_relaxed` (order kept; a row that makes a check raise is removed as malformed); log the counts (F2) | `(jobs) -> (kept, relaxed_ids, counts)` |
| `_cap_relaxed` | pool_jobs.py | Relaxed-only rows fill only seats strict rows leave free (top-scored first), so they never displace a strict row | `(jobs, relaxed_ids, target) -> list[job]` |
| `score_all` | pool_jobs.py | Score every role-gated row with the shared scorer; tag each with its `pool_family` | `(jobs) -> list[job]` |
| `build_pool` | pool_jobs.py | Per-family **minimum** from each family's own top-scored rows, remainder by **global score** | `(jobs, target, fam_min) -> (pool, phase_by_index)` |
| `_pool_family` | pool_jobs.py | Coarse family: `google` (search-proxy prefix) / `linkedin` (host) / `board` | `(job) -> str` |
| `_build_envelope` / `_pool_stats` | pool_jobs.py | Pool + `pool_contribution` (by_source/by_family) + per-family scored/min/merit counts + `pool_gate` (input/kept/removed/malformed/relaxed_dropped) | `(raw, jobs, gate) -> dict` |
| `POOL_TARGET_SIZE` / `POOL_FAMILY_MIN` / `POOL_GEOCODE_MAX` | env | Pool bound / per-family floor / score-all geocoding budget (falls back to `RANK_GEOCODE_MAX`) | env knobs |

## Capability: Validation loop

**Module:** [.github/scripts/test_scraper_loop.py](../.github/scripts/test_scraper_loop.py)

| Symbol | File:line | Responsibility |
|---|---|---|
| `_run` | test_scraper_loop.py:~43 | Run a stage as subprocess, capture output |
| (main loop) | test_scraper_loop.py | Re-run scrape+rank up to `TEST_ATTEMPTS`, assert `TEST_MIN_*` thresholds, optional insecure-SSL retry |

## Capability: Publish digest

**Module:** [.github/scripts/create_issue.py](../.github/scripts/create_issue.py)

| Symbol | File:line | Responsibility | Key signature |
|---|---|---|---|
| `main` | create_issue.py:258 | Load data, build title/body, ensure label, create issue | `() -> None` |
| `load_data` | create_issue.py:13 | `jobs_enriched.json` preferred, else `jobs_ranked.json` | `() -> dict` |
| `format_body` | create_issue.py:143 | Digest markdown: Top-15 table + source-performance table | `(data) -> str` |
| `create_issue` | create_issue.py:40 | `gh issue create --title --body --label`, retry w/o labels | `(title, body, labels) -> bool` |
| `ensure_label` | create_issue.py:23 | Ensure `job-digest` label exists | — |

## Capability: AI stages (optional) & shared client

| Symbol | File:line | Responsibility |
|---|---|---|
| `ai_enabled` | [copilot_client.py](../.github/scripts/copilot_client.py):77 | Operator switch `AI_ENRICHMENT`; only on/true/1/yes enable AI; default off |
| `request_once` | [copilot_client.py](../.github/scripts/copilot_client.py):163 | One no-tools `copilot -p` call; returns answer text or raises a classified `AIError` |
| `complete_json` | [copilot_client.py](../.github/scripts/copilot_client.py):244 | Shared retry policy with bounded attempts, rate-limit backoff, and `AIUnavailable` on exhaustion |
| `ai_pre_rank_enrich.py` | module | Correct per-job language/location/salary/relevance/url-quality before ranking |
| `ai_suggest_sources.py` | module | Use Copilot to propose 3–5 new source URLs when results are thin |
| `ai_enrich.py` | module | Qualitative re-rank + per-source keep/boost/replace notes; pass-through when disabled, raises on AI failure |

## Capability: Local tooling (not in the scheduled run)

| Symbol | File | Responsibility |
|---|---|---|
| `probe_searxng_queries.py` | [.github/scripts/probe_searxng_queries.py](../.github/scripts/probe_searxng_queries.py) | Measure per-query SearXNG job-URL yield to design sources |

See [api-surface — N/A](#) note in [INDEX.md](INDEX.md): this project exposes no REST/event API.
External interfaces are documented in [infrastructure.md](infrastructure.md).
