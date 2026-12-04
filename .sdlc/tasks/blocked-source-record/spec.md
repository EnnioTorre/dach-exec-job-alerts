---
id: spec-blocked-source-record
status: complete
created: 2026-12-04
deviations:
  - description: "Retry-parse block reported only for re-parsed types (not html); tried-URL lookup; tests folded into test_scrape_jobs.py"
    reason: "Spec review on #243: an html fallback is fetched but never parsed, so jobs_ch would raise a daily false alarm"
    spec-update-needed: false
  - description: "Extra SIT test for a skipped fallback with a stale cause; _log_block helper; main() creates dirname(RAW_OUT_PATH)"
    reason: "Build on #244: a mutation check showed the tried-URL rule had no test"
    spec-update-needed: false
  - description: "host from urlparse().hostname instead of netloc; tests for 403/503 mix, primary with fallbacks, two blocking fallbacks, strict mode; env pinned"
    reason: "Review on #244: netloc keeps userinfo and port, which Story 5 would publish; several spec boundaries were untested"
    spec-update-needed: false
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 4"
---

# Specification: Record blocked sources in the log and `jobs_raw.json` (F4)

## Context

When a job board blocks the GitHub runner, the scrape logs only `SKIP <source>: fetch failed`, and the source's
count in `stats` is `0`. That looks the same as a board with no matching jobs.

Run 47029610844 (2026-12-03, real log):

```
Fetching stepstone_at_cto [html] ...
  Attempt 1..3 failed: ... host='www.stepstone.at' ... Read timed out. (read timeout=25)
  stepstone: all 3 attempts timed out; skipping its remaining fetches this run
  SKIP stepstone_at_cto: fetch failed
Fetching stepstone_at_hoe [html] ...
  Skipping https://www.stepstone.at/jobs/head-of-engineering: stepstone timed out on every attempt earlier this run
  SKIP stepstone_at_hoe: fetch failed
Fetching stepstone_de_hoe [html] ...  (same: skipped by the breaker)
```

PRD [job-ad-location-accuracy](../../prds/job-ad-location-accuracy/prd.md) fix F4, BAC-27: a blocked source must
be reported with its host, the cause, and how many jobs it collected before the block. This story writes the log
line and the `jobs_raw.json` record. Story 5 puts it in the digest header.

**Value (from the plan, unchanged):** user — the operator sees that StepStone was blocked, and how much it
delivered, instead of a silent 0.

**INVEST (re-checked):** I✓ V(user) E✓ S:M T✓.

- **I:** Story 3 (#241, same file) is merged.
- **E:** an offline `main()` run with stubbed HTTP was prototyped (see Verification) and needs no network.
- **S:** about 40 code lines plus about 130 test lines (one shared offline fixture), in 2 code files, within `shared.md` limits.

## Dependencies

- **Blocked by:** Story 3 (merged, #241).
- **Blocks:** Story 5 (digest header reads `blocked_sources`).

## Architecture Approach

### 1. `fetch()` records why it gave up (block cause)

Add a module dict `_FETCH_BLOCK_CAUSE: dict[str, str] = {}` keyed by URL. `fetch()` keeps its signature and still
returns `str | None`.

- At the start of each call, clear the entry for this URL: `_FETCH_BLOCK_CAUSE.pop(url, None)`.
- **Breaker skip:** if the brand is in `_TIMED_OUT_HOSTS`, set the cause to `"timeout"`, then return `None` as
  today.
- **All attempts timed out** (`retries >= 2 and timeouts == retries`, today's breaker condition): set the cause to
  `"timeout"`. `_TIMED_OUT_HOSTS.add(brand)` stays unchanged.
- **HTTP 403 on every attempt:** count 403 responses. If `retries >= 2` and `http_403 == retries`, set the cause
  to `"HTTP 403"`. The breaker is **not** extended to 403; the 403 is recorded for this URL only.
- Any other failure (mixed timeout/403, 404, 429, SSL, a single-attempt fetch) records nothing. It stays a plain
  fetch failure.

A dict keyed by URL is used rather than a changed return type, because `fetch` has about 20 call sites. No thread
calls `fetch` (checked), so module state is safe. Tests must reset it (`monkeypatch.setattr(scrape_jobs,
"_FETCH_BLOCK_CAUSE", {})`), as they already do for `_TIMED_OUT_HOSTS`.

### 2. `main()` reports blocked sources

New local `blocked_sources: dict[str, dict] = {}` and a helper:

```python
def _block_record(url: str, cause: str, collected: int) -> dict:
    host = urlparse(url).netloc.lower().removeprefix("www.")
    return {"host": host, "cause": cause, "collected_before_block": collected}
```

- **Primary fetch path (content still `None` after the primary URL and any fallback URLs):** collect the URLs this
  source **actually fetched** (the primary, plus fallbacks that were not skipped) in a local list. Look up the cause
  for each in that order; never look up a skipped URL, because it could hold a stale cause. If a cause is found:
  - record `blocked_sources[name] = _block_record(<that url>, cause, 0)`;
  - print `BLOCKED <name>: <host>, <cause>, 0 jobs collected before the block` **instead of**
    `SKIP <name>: fetch failed`.

  `stats[name] = 0` and `failed_fetch_sources.append(name)` stay as today, so strict mode is unchanged. With no
  cause, the old `SKIP` line stays.
- **Retry-parse path (primary succeeded with fewer than `min_real_per_source` rows, so alternate URLs are
  fetched), only for re-parsed types** (`google_proxy`, `search_proxy`, `rss`, `json_api`, `linkedin_api`).
  For `html` sources the alternate page is fetched but never parsed (`alt_jobs = []`), so a block there cannot
  cost a row. Reporting it would be a false alarm: `jobs_ch` had 2 rows (< 3) in run 47029610844, so its 403-prone
  fallbacks are fetched every day. For `html`, keep today's silent behaviour. For re-parsed types:
  - If an alternate fetch returns `None` with a recorded cause, and the source has no block record yet, record
    `_block_record(alt, cause, len(jobs))` and print the `BLOCKED` line with that N.
  - The rows already collected are kept, and the loop goes on as today.

  This is the only path where N > 0. Today only `jobs_ch` (html) has fallback URLs, so N > 0 cannot occur with the
  current config; the path is kept for any future re-parsed source with fallbacks.
- **N = rows the source had parsed in this run before the failing fetch.** Each StepStone source has one URL, so
  N is 0 for them, and the record says `0` explicitly.
- `stats[<source>]` stays an `int`, because `create_issue.py` sums it and `test_scraper_loop.py` requires ints.
- **Output:** add `"blocked_sources": blocked_sources` to the `jobs_raw.json` envelope, right after `stats`.
  It is always present; `{}` when nothing was blocked.
- **Output path:** move the hard-coded `"/tmp/jobs/jobs_raw.json"` into a module constant `RAW_OUT_PATH`, so the
  SIT test can write to `tmp_path`. The value is unchanged.
- **Never fail the run because of a block.** In the workflow (`SCRAPER_FAIL_ON_FETCH_ERROR=false`) a blocked
  source does not stop the run. Strict mode (default `true` locally) still exits 2 on any primary-fetch failure,
  including blocked ones, as today. That is the operator's opt-in and is unchanged.

### Why the existing brand-wide breaker stays

Plan decision (BAC-25 dropped): `stepstone.at` and `.de` share one blocked runner IP range. The breaker saves
about 2×75 s per run, and the breaker-skip route is now reported as `timeout` for every skipped source.

## Files to Modify

| File | Change |
|------|--------|
| `.github/scripts/scrape_jobs.py` | `_FETCH_BLOCK_CAUSE` set in `fetch`; `_block_record`; `blocked_sources` + `BLOCKED` log in `main`; `RAW_OUT_PATH`; envelope key |
| `.github/tests/test_scrape_jobs.py` | 5 CT tests in `TestTimedOutHostSkipped` (its autouse fixture also resets `_FETCH_BLOCK_CAUSE`), plus a new `TestMainBlockedSources` class with 4 SIT tests sharing one `offline_main` fixture |
| `docs/scenarios.md` | Error table: the timeout row and a new 403 row say "recorded in `blocked_sources` + `BLOCKED` log line" |

Docs also: `docs/data-flows.md` L34 lists the raw keys `{date, stats, family_stats, jobs}`; add `blocked_sources`.
`building-blocks.md` does not list them.

## Key Patterns to Follow

- Parsers and fetch never raise; failures are logged and return `None` / `[]` (copilot-instructions).
- Test `main()` orchestration, not only helpers (build-task rule). This story adds the first behavioural
  `main()` test for scrape. `test_scrape_cap.py` only inspects the source.
- `time.sleep` and `_polite_delay` are neutralised in fetch tests (build-task rule; `TestTimedOutHostSkipped`
  fixture).

## Existing Code to Reuse

- `TestTimedOutHostSkipped._serve` (queued fake `Session`) for the CT tests.
- `_TIMED_OUT_HOSTS`, `SOURCE_URL_FALLBACKS`, `failed_fetch_sources` (unchanged semantics).

## Verification Criteria

### Component Tests (CT): `fetch` records the cause

| Test | Route | Expectation | BAC |
|------|-------|-------------|-----|
| `test_all_attempts_timed_out_skips_brand_across_tlds` (existing) | 3 timeouts on `.at`, then `.de` | Still passes unchanged (breaker kept) | BAC-27 |
| `test_timed_out_source_recorded_as_blocked_with_cause` | 3× `ReadTimeout` on `https://www.stepstone.at/jobs/cto` | `_FETCH_BLOCK_CAUSE[url] == "timeout"` | BAC-27 |
| `test_brand_skipped_source_recorded_as_blocked` | After the above, fetch `https://www.stepstone.de/jobs/head-of-engineering` | No request made, and its cause is `"timeout"` | BAC-27 |
| `test_http_403_after_retries_recorded_as_blocked` | 3× 403 on `https://www.stepstone.at/jobs/cto` | Cause is `"HTTP 403"`, and `_TIMED_OUT_HOSTS` stays empty (breaker not extended) | BAC-27 |
| `test_mixed_or_single_failure_not_recorded_as_blocked` | (a) timeout, 403, timeout; (b) one 403 with `retries=1`; (c) a 404 | No cause recorded for any of them | BAC-27 |
| `test_successful_fetch_clears_stale_block_cause` | 3× 403 then, on a second call to the same URL, 200 | Cause entry removed after the 200 | BAC-27 |

### System / Integration Tests (ST · SIT): `main()` offline

`TestMainBlockedSources` in `test_scrape_jobs.py`. One `offline_main(sources, fallbacks, outcomes)` fixture
monkeypatches:

- `SOURCES`, `SOURCE_URL_FALLBACKS` and `RAW_OUT_PATH` (to `tmp_path`);
- `requests.Session` (a URL → outcome map);
- `time.sleep` (the rate limiter also sleeps), `_polite_delay`, `_TIMED_OUT_HOSTS`, `_FETCH_BLOCK_CAUSE`,
  `_fetch_job_page_language`;
- `_enrich_locations`, `_normalize_locations`, `load_location_cache`, `save_location_cache`;
- env `SCRAPER_FAIL_ON_FETCH_ERROR=false` and `SCRAPER_SOURCE_BACKFILL=false`.

| Test | Route | Expectation | BAC |
|------|-------|-------------|-----|
| `test_blocked_sources_written_to_jobs_raw_and_run_succeeds` | Sources `stepstone_at_cto` (3 timeouts), `stepstone_at_hoe` (breaker skip), `jobs_ch` (200 with 1 card) | `main()` returns normally. `blocked_sources == {"stepstone_at_cto": {"host": "stepstone.at", "cause": "timeout", "collected_before_block": 0}, "stepstone_at_hoe": {...same...}}`. `stats` values are all ints. Log contains `BLOCKED stepstone_at_cto: stepstone.at, timeout, 0 jobs collected before the block` and no `SKIP stepstone_at_cto` | BAC-27, BAC-26 |
| `test_blocked_source_keeps_rows_collected_before_block` | `json_api` source `feed_x` gets 200 with 1 job (`{"data": [...]}`, parsed by `parse_json_jobs`) on the primary, then 403×2 on its fallback URL | Its 1 row is in `jobs`, `stats == 1`, and `blocked_sources["feed_x"] == {"host": "feed.example", "cause": "HTTP 403", "collected_before_block": 1}` | BAC-27 |
| `test_html_fallback_block_not_reported` | `jobs_ch` (html) gets 200 with 1 card on the primary, then 403×2 on its fallback URL | Row kept, `stats == 1`, `"jobs_ch" not in blocked_sources` (the fallback page is never parsed) | BAC-27 |
| `test_no_block_writes_empty_blocked_sources` | All sources 200 | `blocked_sources == {}`, and the key is present | BAC-27 |

Prototype (2026-12-04): the setup above ran `main()` offline on current `main` with no network access. It
produced `stats {'stepstone_at_cto': 0, 'stepstone_at_hoe': 0, 'jobs_ch': 1}`, and the jobs_ch fallback got 403
twice. So every route in the table can be reached with these stubs.

### Acceptance Verification (UAT)

On the next scheduled run, check the scrape log and `jobs_raw.json`. For the 3 StepStone sources, the log shows
`BLOCKED stepstone_* : stepstone.at|stepstone.de, timeout, 0 jobs collected before the block`, and
`blocked_sources` holds the same 3 entries. Otherwise the sources returned postings (BAC-26).

## Blast Radius

| Consumer of `jobs_raw.json` / `fetch` | Effect |
|---|---|
| `pool_jobs.py`, `rank_jobs.py` | They read `jobs` / `stats` only. The new top-level key is ignored |
| `scrape_extra.py` | Rewrites `jobs_raw.json` by changing `jobs`/`stats` in the loaded dict, so `blocked_sources` survives (checked: L143-180) |
| `create_issue.py` | Sums `stats` values, which are still ints. It does not read the new key yet (Story 5) |
| `test_scraper_loop.py` | Requires `stats` ints and counts active sources. Unchanged |
| `ai_pre_rank_enrich.py` writing `jobs_raw_ai.json` | Dumps the loaded envelope `data`, so the key is carried along harmlessly |
| Other `fetch()` callers (page language, LinkedIn, providers) | Only gain an entry in `_FETCH_BLOCK_CAUSE`. Their return values are unchanged |

There are no new env vars and no change to config.

## Test Data Requirements

Inline only: URL → outcome maps and one jobs.ch-style card string
`<article class="job"><h2>Head of Engineering</h2><a href="/en/vacancies/detail/1/">x</a></article>`
(parsed by `parse_jobs_ch`, verified in the prototype), and one `parse_json_jobs` payload. Check the JSON shape
against `parse_json_jobs` before writing the test. The test source **must be named `jobs_ch`**: html sources
pick their parser by name (`PARSER_MAP`), and any other name parses to `[]`. Its URLs can be any host
(`https://jobs.example/...`). No fixtures and no personal data.

## Deviations

None yet. Spec review on #243 (pre-build): the retry-parse report was limited to re-parsed types, test isolation
and the tried-URL lookup were stated, the `data-flows.md` key list was named, the tests were folded into one file,
and the plan traceability was updated.

Build:
- Added SIT `test_skipped_fallback_with_stale_cause_not_reported`. A mutation check showed that the
  "look up only fetched URLs" rule had no test. The only way a URL is not fetched is a search_proxy source
  skipping its Google fallback, so the test uses that.
- Added `_log_block(name, record)` so both paths print the same `BLOCKED` line.
- `main()` creates the folder of `RAW_OUT_PATH` instead of the fixed `/tmp/jobs` (same value in production).
- Docs: refreshed the `parse_stepstone` / `parse_karriere_at` / `parse_jobs_ch` / `fetch` anchors that moved.
  Other stale `scrape_jobs.py:<line>` anchors in `building-blocks.md` were already stale and are left alone.

Review (#244):
- `_block_record` uses `urlparse(url).hostname` instead of `netloc`, so userinfo and port never reach the
  record (Story 5 publishes it). Escaping for Markdown stays with Story 5's renderer.
- Tests added or extended: 403/503 mix not recorded; blocked primary whose fallback is skipped (record names
  the primary); blocked primary recovered by a fallback (no record); two blocking fallbacks (first record kept,
  and its URL has userinfo and port); fixture pins `SCRAPER_MIN_REAL_PER_SOURCE` and
  `SCRAPER_AVOID_GOOGLE_FALLBACKS`; new SIT `test_strict_mode_still_exits_on_blocked_source`.
- Fixed the stale `fetch` anchors in `data-flows.md` and `patterns.md`.

## Out of Scope

- The digest header line (Story 5).
- Repairing StepStone access (Story 6 spike).
- Extending the brand breaker to 403 (plan decision).
- Changing strict-mode exit semantics.
