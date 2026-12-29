# Project Guidelines

DACH (Austria/Germany/Switzerland) executive tech-job pipeline. A scheduled GitHub
Actions workflow scrapes CTO/VP-Engineering/Head-of-Engineering listings from ~39
sources, ranks them deterministically, and publishes a daily digest as a GitHub issue.

## Architecture

All seven role-fit outcome values come from `role_fit` in
[scoring.json](.github/config/scoring.json); title classification and relevance
gates remain unchanged. Excluded and no-signal are separate keys, both default 1.

Five-stage pipeline (all Python scripts live in [.github/scripts/](.github/scripts/), orchestrated by [.github/workflows/dach-exec-job-alerts.yml](.github/workflows/dach-exec-job-alerts.yml)):

1. **Scrape** — [scrape_jobs.py](.github/scripts/scrape_jobs.py) reads [.github/config/sources.json](.github/config/sources.json), dispatches each source to a parser by its `type`, writes `/tmp/jobs/jobs_raw.json` (every deduped row — no arrival-order cap).
2. **Score + pool** — [pool_jobs.py](.github/scripts/pool_jobs.py) keeps rows that pass the role gate (`is_relevant` or `is_relevant_relaxed`), scores them with the shared scorer and builds a bounded, merit-based candidate pool (per-family minimum from each family's own top rows, remainder by global score), writes `/tmp/jobs/jobs_pool.json` ([ADR-0003](docs/adrs/ADR-0003-merit-based-ranking-pipeline.md)). An optional **AI pre-rank** stage ([ai_pre_rank_enrich.py](.github/scripts/ai_pre_rank_enrich.py)) then corrects metadata on the pool.
3. **Rank** — [rank_jobs.py](.github/scripts/rank_jobs.py) reads the (AI-enriched) pool, dedups + filters + scores, writes `/tmp/jobs/jobs_ranked.json`.
4. **Validate** — [test_scraper_loop.py](.github/scripts/test_scraper_loop.py) re-runs the pipeline until minimum thresholds (raw count, ranked count, active sources) are met.
5. **Publish** — [create_issue.py](.github/scripts/create_issue.py) formats the digest and opens a GitHub issue via the `gh` CLI.

All scheduled AI stages ([ai_pre_rank_enrich.py](.github/scripts/ai_pre_rank_enrich.py), [ai_suggest_sources.py](.github/scripts/ai_suggest_sources.py), [ai_enrich.py](.github/scripts/ai_enrich.py)) use [copilot_client.py](.github/scripts/copilot_client.py). AI is off by default and makes no requests while disabled. When enabled, an AI failure after retries fails the workflow and triggers the failure-notify workflow; check the Copilot permission or `COPILOT_GITHUB_TOKEN` if access is denied.

## Source registry ([sources.json](.github/config/sources.json))

Single source of truth for scrape targets. Each source has a `type` that maps to a
parser in `scrape_jobs.py` (`PARSER_MAP`). Required fields per type:
- `html` / `json_api` → explicit `url`
- `linkedin_api` → `location`, `start`, and a `keyword_set` (a named set in `position_filter.json` `search_keyword_sets`)
- `google_proxy` / `search_proxy` → `query` (+ optional `num`); the query may carry a `{roles}` slot filled from a referenced `keyword_set`

Config is validated at load time: duplicate `name`s or unknown `type`s raise `ValueError`. When adding a source, wire any new `type` into `PARSER_MAP` in Python — never add parsing logic to the JSON.

## Build and Test

```bash
pip install pytest requests beautifulsoup4 certifi langdetect  # certifi/langdetect are soft deps
pytest                                    # tests live in .github/tests/ (see pytest.ini)
python3 .github/scripts/scrape_jobs.py    # local scrape → /tmp/jobs/jobs_raw.json
python3 .github/scripts/rank_jobs.py      # local rank → /tmp/jobs/jobs_ranked.json
```

Tests mock HTTP with fixtures — never hit live sites in tests. CI ([tests.yml](.github/workflows/tests.yml)) runs `pytest` on changes to scripts, tests, or config.

## Conventions

- **Parsers never raise.** On any fetch/parse error, return an empty list and log to stdout; the pipeline degrades gracefully (e.g. backfills from the Arbeitnow API).
- **Ranking is deterministic given the scoring config and geocode cache** (no AI): weights, distance bands and language scores come from `.github/config/scoring.json` (default formula `0.35*location + 0.35*language + 0.30*relevance`), with a hard exclude list (sales, industrial, etc.). The digest renders those same weights. The location term resolves city/region strings to coordinates via OpenStreetMap Nominatim — bounded (`RANK_GEOCODE_MAX`), persistently cached across passes (`/tmp/jobs/geocode_cache.json`). On a failed Nominatim response the geocoder retries then **fails the run** rather than fabricating a stand-in — no synthetic country constant ([ADR-0002](docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md)); a legitimate miss (`200`/no match) or `RANK_GEOCODE=false` leaves the distance *unknown*, using the configured unknown score (default 1.8, the farthest band). Maintainer tuning may intentionally change that preference, never the unknown coordinates. This holds **end-to-end**: both the Stage-2 rank and the authoritative Stage-3c re-rank run without `continue-on-error`, `rank_jobs.py` exits `EXIT_GEOCODE_UNAVAILABLE` (3) on an outage, and the validation loop treats that code as non-retryable (it does not re-hammer Nominatim). See [rank_jobs.py](.github/scripts/rank_jobs.py) and [scoring.py](.github/scripts/scoring.py).
- **Never trust job-title language.** DACH boards often show English titles over German bodies. Detect German from body text, `<html lang>`, or audience markers `(m/w/d)`, `:in`, `:innen`, `*in`, and umlauts. See `detect_job_language()` in [scrape_jobs.py](.github/scripts/scrape_jobs.py).
- **Rate limiting is pre-emptive** (token bucket per domain in `_RATE_LIMIT_CONFIG`). Google is throttled extremely hard (~0.02 req/s); prefer provider sources over direct Google.
- **URLs:** normalize relative→absolute and unwrap search-engine redirects (Google `/url?q=`, Bing `?u=`, DDG `?uddg=`).

## Provider config & pitfalls

`google_proxy` sources resolve through a provider fallback chain: SearXNG (local Docker) → Google CSE → SerpAPI → Zenserp → direct Google. Credentials go in `.env.google-providers` (git-ignored; copy from [.env.google-providers.example](.env.google-providers.example)). Key env vars — see [GOOGLE_PROVIDER_README.md](GOOGLE_PROVIDER_README.md):
- `SCRAPER_GOOGLE_MODE=provider_only` + `SCRAPER_AVOID_GOOGLE_FALLBACKS=1` to avoid direct-Google quota exhaustion.
- `SCRAPER_CA_BUNDLE=/etc/pki/tls/certs/ca-bundle.crt` in corporate/Zscaler proxy environments.
- `SCRAPER_FAIL_ON_FETCH_ERROR=false` keeps the run alive on individual source failures.

See [DACH_TIER2_QUICKSTART.md](DACH_TIER2_QUICKSTART.md) and [TIER2_IMPROVEMENTS.md](TIER2_IMPROVEMENTS.md) for deployment and the source-expansion history.
