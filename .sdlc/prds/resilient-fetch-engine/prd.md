---
id: prd-resilient-fetch-engine
status: planned
created: 2026-12-30
updated: 2026-12-30
revised: 2026-12-31
phase: plan
author: "EnnioTorre"
---

# PRD: Resilient Fetch Engine (HTTP 429 handling and clear failures)

Design detail and the draft acceptance list live in [spec.md](spec.md). Story 1 (engine core)
is already open as PR #384.

## Problem / Opportunity

Scheduled run 52743287864 (2026-12-30, main `4ed9c40`) failed in "Create digest issue" with
`Cannot verify final own-ad evidence (HTTP 429)`.

- LinkedIn throttled the runner IP for the whole run (about 103 HTTP 429s, nearly all on
  `www.linkedin.com`). 31 of the 50 sources are LinkedIn searches, run in one sequential block.
- A LinkedIn 429 triggers one blocking `time.sleep` back-off and one retry. A second 429 returns no
  page, and that page is never cached.
- Publication then re-fetched the uncached own page for a shortlisted posting while the IP was
  still throttled, got 429 twice, and aborted with a bare traceback.
- LinkedIn sends no `Retry-After`, so the back-off has to be chosen by us. Other scrapers report
  the same behaviour (JobSpy #497, #458, #445, #129).

The owner rejected skipping 429 rows (PR #382, closed). The 429 must be handled by retry or a
better fetch method, and a faulty list must still fail the run with a clear reason.

## Value Propositions

### User Value
The daily digest survives temporary throttling without publishing unverified postings. When it
cannot, the failure notification says which source or posting failed, with what status, after how
many attempts.

### Technical Value
One tested, deterministic retry mechanism replaces ad-hoc sleeps in the scraper and in publication.

## Goals

1. Fetch each source until it succeeds without error, then move to the next.
2. At most 5 attempts per source or unit, with growing cool-downs (30/60/120/180s).
3. While a domain cools down, run units of other domains instead of sleeping.
4. A required page that stays unverifiable fails the run; it is never skipped or treated as
   "no location".
5. Every failure is reported with cause, postings, statuses and attempts in the log, the job
   summary and the failure-notify issue.
6. Only queries that produce useful results feed the engine: analyse the existing queries
   (per-source funnel: fetched, passed role gate, reached the pool, shortlisted), replace or
   remove the ones that do not, and keep the evidence in the repo. This also cuts request volume
   against LinkedIn.

## Constraints

### Legacy-path retirement (owner request, 2026-12-31)

The completed engine must replace, not coexist indefinitely with, the old search/detail fetch
method. Migrate scheduled search, detail, provider-origin posting probes and publication evidence
to the shared engine; then remove obsolete retry loops, blocking backoff, LinkedIn breaker state,
duplicate fetch helpers and compatibility branches that no longer have callers.
Keep provider discovery/fallback chains, supported source types, rate limiting, metadata parsers
and caches when still needed. This is targeted cleanup, not removal of provider functionality.
No deletion until all callers, including optional AI/second-pass paths, have been traced and
migrated. Remove obsolete tests/configuration/documentation alongside code and preserve healthy
output and the approved hard-failure publication contract.

- No synthetic fallback for external resources (ADR-0002).
- Polite and non-circumventing: no authentication tricks, CAPTCHA solving, proxies or cookie replay.
- Single-threaded; output order is registry order so ranking stays deterministic.
- Default scoring and digest behaviour on healthy runs is unchanged.
- Each PR is at most 200 changed lines and 3 code files (`.sdlc/` excluded); tests mock all HTTP and
  time.
- The scheduled run time stays within about 30-40 minutes for the scrape, with a hard cap.

## Anti-Goals

- Skipping or dropping rows that answer 429 (rejected by the owner).
- Residential proxies, browser automation or any bypass of LinkedIn's controls.
- Changing ranking, scoring or the role gate.

## Solution

See [spec.md](spec.md). Summary:

- A fetch engine with units (source, or one LinkedIn search page or posting fetch), per-domain
  cool-down state, bounded attempts, a time budget and a per-unit report.
- LinkedIn search and detail fetches move onto it, and every shortlisted own page is cached.
- Other sources then move onto it.
- Before LinkedIn moves onto the engine, an offline analysis of the per-source funnel identifies
  queries with no useful yield; those are replaced or removed so the engine only runs meaningful
  queries. Rules for "useful" are fixed in the story spec (for example zero rows reaching the pool
  or shortlist across the analysed runs).
- Publication evidence fetches run through it. Evidence still missing after its attempts fails the
  run with a clear message.

## Business Acceptance Criteria

| ID | Criterion |
|---|---|
| BAC-1 | Given LinkedIn answers 429 then 200, other domains run during the cool-down, LinkedIn is retried afterwards and no blocking sleep is used. |
| BAC-2 | Given a source fails 5 times, it is reported failed with its last status and is not retried again. |
| BAC-3 | Given a 404 or 410, the unit is done as "posting gone" and is not retried. |
| BAC-4 | Given a required evidence page is still 429 after 5 attempts, the run fails with a message naming the posting, status and attempts, and nothing is published. |
| BAC-5 | Given the same inputs, merged output order equals registry order. |
| BAC-6 | Given a failed run, the job summary and the failure-notify issue contain the failure message. |
| BAC-7 | Given a healthy run, ranked output is identical to before the change, except for rows that only came from queries removed under BAC-9. |
| BAC-8 | No test performs live HTTP or real sleeping. |
| BAC-9 | Given the analysis of recent runs, every query/source that yielded no useful rows over the analysed window is listed with its evidence and is replaced or removed; the engine only schedules the remaining meaningful queries. |
| BAC-10 | Given a replaced or removed query, no row that previously reached a published digest from it is lost without being named in the analysis. |
| BAC-11 | After engine activation, no production search/detail/publication caller uses the superseded fetch/retry method; obsolete helpers, breaker state, compatibility branches and their tests/docs are removed with evidence of caller migration and healthy-path regression coverage. |

## Dependencies

- Engine core: PR #384.
- Source registry `sources.json`, `scrape_jobs.py`, `digest_validation.py`, `create_issue.py`,
  `own_ad_cache.py`, and the two workflow files.

## Risk Analysis

- LinkedIn may keep blocking the runner IP for longer than the cool-downs. The run then fails
  loudly with the report; a different egress is a separate decision.
- Longer cool-downs raise run time; the budget cap bounds it.
- `/jobs-guest/` is disallowed in LinkedIn's robots.txt and hiQ lost on terms of service. This is
  a policy risk the owner already accepts by running the scraper, and it is recorded here.
- Pruning too eagerly could drop a query that is rarely but really useful; the analysis window
  and the "useful" rule must be explicit and BAC-10 protects published rows.
- LinkedIn's robots.txt disallows all automated access (`User-agent: *`, `Disallow: /`, and
  `/jobs-guest/`). Reducing queries lowers load but not the policy issue; the owner decides
  whether LinkedIn scraping continues.
- Changing the existing single-retry tests must not weaken the "never certify a blocked page"
  guarantee.

## Open Decisions

| # | Question | Default |
|---|---|---|
| 1 | "No more than 5 times" | 5 attempts in total |
| 2 | Retry scope | Resume from the failed step |
| 3 | Exhausted scrape source | Reported; existing thresholds decide; missing publication evidence always fails |
| 4 | Time budget | About 30-40 minutes scrape, hard cap |

## References

- Run 52743287864; closed PR #382.
- JobSpy issues #497, #458, #445, #129.
- [ADR-0002](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md)

## Revision History

| Date | Trigger | Changes |
|---|---|---|
| 2026-12-31 | Owner request to remove old search method and clean code | Added BAC-11; plan R1 splits S4a/S4b, sequences cross-source activation and mandatory retirement before acceptance. Completed S1–S3 remain unchanged. |
