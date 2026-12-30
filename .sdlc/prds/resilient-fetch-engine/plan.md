---
id: plan-resilient-fetch-engine
status: planned
created: 2026-12-30
parent: ./prd.md
prd: ./prd.md
---

# Plan: Resilient Fetch Engine

## Outcome and baseline

Deliver [the PRD](prd.md) (BAC-1 to BAC-10) without changing ranking, scoring, the role gate or
output on healthy runs. Baseline: main `4ed9c40` plus the config-only PR #381.

## Decisions (owner unavailable; defaults adopted, change on this PR if wrong)

1. Five attempts in total per unit (1 try + 4 retries); back-off 30/60/120/180s.
2. Retries resume from the failed step (page or posting), not the whole source.
3. An exhausted scrape source is reported and the existing count/source thresholds decide the run.
   Missing publication evidence always fails the run.
4. Scrape budget about 30-40 minutes with a hard cap that fails open units with a message.

## Stories

Each PR is at most 200 changed lines and 3 code/test files. `.sdlc/` is excluded. Order matters.

| # | Story | BACs | Status |
|---|---|---|---|
| S1 | Engine core: units, attempts, per-domain cool-down, time budget, failure formatter, fake-clock tests | 1, 2, 3, 5, 8 | PR #384 open |
| S2 | LinkedIn detail fetches on the engine; cache every shortlisted own page (`scrape_jobs.py`, `own_ad_cache.py`) | 1, 2, 7 | pending |
| S3 | LinkedIn search pages on the engine with per-step resume; replace the blocking sleep and streak breaker | 1, 2, 5, 7 | pending |
| S4 | Other sources (html, json_api, google_proxy) on the engine; registry-order merge | 5, 7 | pending |
| S5 | Publication evidence fetches on the engine; unverifiable required pages raise one clear error (`digest_validation.py`); update the existing single-retry tests | 3, 4 | pending |
| S6 | Failure message to job summary and the failure-notify issue; thin-list failures use the same format (`create_issue.py`, workflows) | 6 | pending |
| S8 | Query-usefulness analysis: offline script plus a committed report over recent run artifacts (per-source funnel); defines the "useful" rule | 9, 10 | pending |
| S9 | Replace or remove queries without useful yield in `sources.json` / `position_filter.json`, citing S8 evidence | 9, 10 | pending |
| S7 | Acceptance tests across the pipeline, docs reconcile, PRD acceptance | 1-10 | pending |

Ordering: S8 and S9 run before S3 so the engine only schedules meaningful LinkedIn queries (S8
needs no engine and can start now). S3 needs S9.

Dependencies: S2 needs S1; S3 needs S2 and S9; S4 needs S1; S5 needs S1 and S2; S6 needs S5; S7 needs all. S9 needs S8.
S2 and S4 can proceed in parallel after S1. Never stack a PR on an unmerged feature branch: wait
for the base to merge, then branch from main.

## Risks to watch while building

- A split of a LinkedIn source into steps must keep result order identical (BAC-5, BAC-7).
- The existing 429 tests expect one 60s wait and two calls; S5 changes them deliberately and
  must keep "a blocked page is never certified as no location".
- Run time: cool-downs add time; the budget cap bounds it.
- A persistent runner-IP block still fails the run, by design. A different egress is a separate decision.

## Next action

Owner reviews #383 and #384. Then specify and build S2.
