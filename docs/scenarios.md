# Scenarios

The only "user" is the **recruiter/reader** who receives the daily digest issue, plus the
**maintainer** who tunes sources and scoring. Scenarios below trace the flow through stages and
pin each business rule to code. Input-parsing details live in [patterns.md](patterns.md); the
change checklists live in [data-flows.md](data-flows.md#change-impact-map).

## Actor: Scheduler (automated daily run)

### Scenario 1 — Produce the daily digest

**Trigger:** cron `7 4 * * *` or `workflow_dispatch` in
[dach-exec-job-alerts.yml](../.github/workflows/dach-exec-job-alerts.yml). Runs are serialized
(`concurrency` group): a second trigger waits for the running one instead of overlapping.

**Flow:**
1. Start local SearXNG container (primary search provider).
2. `scrape_jobs.py main()` (L2160) loads + validates `sources.json`, fetches each source through
   the rate-limited `fetch()` / provider chain, parses to job dicts, backfills, dedups per family,
   writes `jobs_raw.json`.
3. If `AI_ENRICHMENT=on`, `ai_pre_rank_enrich.py` corrects metadata → `jobs_raw_ai.json`;
   otherwise it passes through without an AI request.
4. `rank_jobs.py main()` (L637) filters, dedups, scores, diversifies, caps → `jobs_ranked.json`.
5. `test_scraper_loop.py` re-runs scrape+rank until `TEST_MIN_*` thresholds pass.
6. If `AI_ENRICHMENT=on`, `ai_suggest_sources.py` may add sources, followed by
   `scrape_extra.py` → re-rank; `ai_enrich.py` writes `jobs_enriched.json`. With AI off, both
   stages pass through without AI requests.
7. `create_issue.py main()` (L258) formats the digest and opens the GitHub issue.

An enabled AI stage that fails after retries fails the workflow. The failure-notify workflow opens
an alert issue, and the digest step is skipped.

**Business rules:**

| Rule | Code location |
|---|---|
| Duplicate source name or unknown type aborts the load | `_load_source_config` scrape_jobs.py:159 |
| One source failing must not abort the run (return `[]`) | all `parse_*` + `fetch` scrape_jobs.py:465 |
| Backfill from Arbeitnow when a source yields `< SCRAPER_MIN_PER_SOURCE` | `scrape_jobs.py main()` |
| Google throttled to ~0.02 req/s; SearXNG ≥5s apart | `_RATE_LIMIT_CONFIG` scrape_jobs.py:383 |
| Raw output capped at 200 rows | `scrape_jobs.py main()` |
| Re-run until min raw/ranked/active-source thresholds met | `test_scraper_loop.py` |

**Error handling:**

| Error | Response | Severity |
|---|---|---|
| Source fetch fails / 429 | `fetch` returns `None`; source contributes `[]`; backfill may cover | low |
| LinkedIn posting page returns 404 (expired) | job id recorded; every row with that id (guest or SERP copy) dropped before dedup (`_drop_expired_linkedin`) | low |
| Every attempt of a multi-attempt fetch times out (host blocks the runner IP, e.g. Stepstone) | host brand (`.at`+`.de`) skipped for the rest of the run (`_TIMED_OUT_HOSTS`); its sources yield `[]`; each is recorded in `blocked_sources` (cause `timeout`) + `BLOCKED` log line | low |
| HTTP 403 on every attempt of a multi-attempt fetch (host blocks the runner) | source yields what it had; recorded in `blocked_sources` (cause `HTTP 403`, jobs collected before the block) + `BLOCKED` log line; breaker not extended to 403 | low |
| Parser exception | caught, logs to stdout, returns `[]` | low |
| SearXNG never ready | workflow logs + continues; provider chain falls through to CSE | low |
| AI disabled (`AI_ENRICHMENT=off`) | No AI request; digest says AI enrichment is disabled | low |
| AI stage fails after retries while enabled | Workflow fails; failure-notify workflow opens an alert issue; no digest is published | high |
| Thresholds unmet after `TEST_ATTEMPTS` | `test_scraper_loop.py` exits non-zero → workflow fails | medium |

## Actor: Recruiter / reader

### Scenario 2 — Read the ranked shortlist

**Trigger:** GitHub issue created by `create_issue.py` (title `[DACH Jobs] Top Exec Roles
(weighted-ranked) — <date>`, label `job-digest`).

**Flow:** `format_body()` (create_issue.py:143) renders a header (counts + formula), a **Top-15
table** (`# | Role | Company | Location | Lang | Score`, title links to the job), and a
**source-performance table**. With the Story-8 funnel present it reports the honest per-source funnel
(`Scraped / Pool / Reached / Passed / Shortlist / Top-15 / Pass-share`) plus each family's **pool
contribution**; a source whose rows never reached ranking shows pass-share `—`, not a false 100%
(`_source_perf_funnel_section`). An older `jobs_ranked.json` with no `ranked_funnel` falls back to the
legacy `Scraped / Unique / Shortlist / Top-15 / Yield` table.

**Business rules:**

| Rule | Code location |
|---|---|
| Score weights configured in `.github/config/scoring.json` (defaults `0.35·location + 0.35·language + 0.30·IT-relevance`), clamped [1.0, 5.0]; tuning affects candidate pool admission and final ordering, and digest text uses the same weights | `score_job` scoring.py |
| Distance tiers, beyond and unknown scores in `.github/config/scoring.json` (defaults ≤25km→5.0 … >900km→1.8, unknown→1.8); geolocated Vienna origin unchanged | `vienna_distance_score` scoring.py |
| Language scores configured in `.github/config/scoring.json` (defaults en=5.0, de=3.0, other=1.2); detection unchanged | `language_score` scoring.py |
| Role-fit values in `.github/config/scoring.json` (defaults mgmt+IT=5.0 … excluded/no-signal=1.0); classification and relevance gates unchanged | `it_management_focus_score` scoring.py |
| English roles preferred on ties / reorder | `rank_jobs.py main()` L694 |
| Per-source cap ≤50% of list (min 10) for diversity | `rank_jobs.py main()` L713 |
| Digest shows Top 15 | `format_body` create_issue.py:185 |
| Empty run → "No Listings Retrieved" title | `create_issue.py main()` L275 |

**Error handling:**

| Error | Response | Severity |
|---|---|---|
| Label missing | `ensure_label` creates it; else retry issue w/o labels | low |
| Neither ranked nor enriched file present | `load_data` raises `FileNotFoundError` → exit 1 | high |
| `gh` not authenticated | `gh issue create` fails → exit 1 | high |

## Actor: Maintainer

### Scenario 3 — Exclude irrelevant roles

**Trigger:** tuning the filters in [rank_jobs.py](../.github/scripts/rank_jobs.py).

**Business rules:**

| Rule | Code location |
|---|---|
| Hard exclude sales/industrial terms | `excluded_areas` in [position_filter.json](../.github/config/position_filter.json) |
| Exclude non-IT engineering (mechanical/electrical/…) | `non_it_excluded` in [position_filter.json](../.github/config/position_filter.json) |
| Exclude junior / commercial / off-focus (Data-AI, IT-security) titles | `_title_excluded` in rank_jobs.py over `junior_markers` / `commercial_terms` / `off_focus_roles` (shared by both gates; a commercial term outweighs a title IT signal) |
| Reject search/listing URLs & non-job titles | `BAD_URL_PATTERNS` / `NON_JOB_TITLE_PATTERNS` in rank_jobs.py |
| Require an explicit IT signal | `_has_it_signal` in rank_jobs.py |
| Exclude LinkedIn Entry level / Internship postings (whatever the title) | `_seniority_excluded` in rank_jobs.py over `excluded_seniority` (both gates) |
| Confirm an ambiguous LinkedIn title with a strong body term AND, when LinkedIn industries were captured, an IT industry | `_has_linkedin_it_context` + `_has_it_industry` in rank_jobs.py over `it_industries` (no industry captured → strong body term alone; a title IT signal still wins over any industry) |
| URL must match the source platform domain | `_source_domain_ok` in rank_jobs.py |
| Relax filter to reach `RANK_TARGET_COUNT` | `is_relevant_relaxed` in rank_jobs.py |

### Scenario 4 — Correct mislabeled language

**Trigger:** DACH board shows an English title over a German body.

**Business rule:** never trust the title; infer language via the priority chain in
`detect_job_language` (scrape_jobs.py:1572) — see [patterns.md](patterns.md#language-detection-convention--never-trust-the-title).
Unknown stays `""` for the AI pre-rank step to fill.

## Maintainer: one-off location-cache warm-up

After Stories 10 (versioned location cache) and 17 (budget input) are deployed:

1. In Actions, select **dach-exec-job-alerts**, then **Run workflow** on the
   shipped branch. Set `location_geocode_max` to `400`; leave AI disabled unless
   intentionally enabled. This is a real scrape and may publish a digest issue.
2. Run once, not repeatedly. The initial scrape and validation-loop re-scrape
   inherit this location lookup budget; rank budgets remain 60. Page-fetch caps,
   throttling and fail-loud outage handling remain unchanged.
3. Confirm the run succeeded and the **Restore geocode + location caches**
   action saved the updated `/tmp/jobs/location_cache.json` and
   `/tmp/jobs/geocode_cache.json` in its post-job phase. On failure, investigate
   the error rather than assuming the cache was saved.
4. Leave the input empty for normal manual runs. Scheduled and empty-input runs
   use **150** location lookups, with no permanent configuration change needed.
5. On the first scheduled run after the successful warm-up, check the PRD's
   `uat_location_target_after_warmup` (BAC-20), since Story 14 is deployed.
   Record the run/digest link and actual unknown-region rate against the PRD
   target. Passing tests alone does not prove this operational target.

Use decimal integer input values. This is the existing location lookup budget,
not permission for extra page fetches. A missing LinkedIn header cannot be
repaired by raising the lookup budget.

## Log / event codes

There is **no structured `APP-NNNN` code scheme.** Observability is plain stdout logging (rate-limit
waits, parser failures, provider fallthroughs, AI skips) captured in the Actions run log, plus the
`/tmp/jobs/` artifact upload. Diagnose a thin digest by reading the per-source `stats` /
`deduped_source_stats` in `jobs_raw.json` and the source-performance table in the published issue.
