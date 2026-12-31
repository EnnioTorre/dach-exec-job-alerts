---
id: query-usefulness-analysis
status: specified
created: 2026-12-31
---

# Story 2: Offline query-usefulness analysis

Parent: resilient-fetch-engine PRD and plan, PR #383, BAC-9 and BAC-10.

## Outcome

Create a reproducible, offline analysis script and committed report identifying queries worth
keeping, replacing or investigating. Do not edit the source registry or keywords in this story:
Story 3 owns those changes. No LinkedIn requests, retries or workflow changes.

## Evidence window

Start with the five latest completed daily runs available at specification time:
52769555072, 52761955500, 52743287864, 52519222018, 52492119034.
Their conclusions include both successes and failures. Fetch retained job-data artifacts via gh.
Run 52769555072 has an unexpired job-data artifact (verified 2026-12-31).
Record run ID, conclusion, revision and source/query configuration for each observation.
If an artifact or historical configuration is unavailable, mark it missing, never zero.
Do not compare changed keyword/query definitions as though they were the same query.

## Useful-query rule

- Positive evidence: any row reached the pool, shortlist or actual published digest.
- A removal/replacement candidate requires at least three comparable, successfully fetched
  observations with zero pool/shortlist/published yield across those observations.
- Blocked, throttled, parser-failed or unobserved sources are inconclusive, not useless.
- Fewer than three healthy observations gives insufficient evidence, not a pruning recommendation.
- Preserve any query with a published row. Name that row and URL in the report; source attribution
  lost through deduplication is a limitation, not proof of zero contribution.

The rule measures contribution, not raw volume. Broad queries returning many irrelevant ads may
be candidates, but raw zero on HTTP 429 is never a negative-quality measurement.

## Implementation surfaces

- New script in `.github/scripts/`, following existing CLI/JSON conventions.
- Offline fixtures and tests in `.github/tests/`.
- Committed report in this task's SDLC trail, with reproducible command and input provenance.
- Inspect raw stats, pool data, ranked_funnel and actual published issue evidence. A shortlist
  from jobs_ranked is not proof of publication: final validation may remove it.
- Read each historical registry and referenced keyword set; report source and effective query.

## Acceptance

1. Output lists source/query identity, comparable observations, fetch health, funnel counts,
   publication evidence, classification and rationale.
2. Missing evidence and fetch failures cannot become healthy zero-yield observations.
3. Positive publication evidence prevents removal and lists protected rows.
4. Classification is deterministic, with tests at the three-observation boundary.
5. The report states data retention, missing attribution and changed-query limitations.
6. No test performs HTTP; the analysis reads downloaded files only.
7. No registry/filter/ranking change in this story; any proposed replacement is evidence-backed
   and explicitly deferred to Story 3.

## Delivery

At most 200 changed code/test lines and three code/test files, excluding SDLC trail.
Split implementation/report delivery if the complete analysis cannot fit safely.
Status is specified, not implemented: downloading and analysing the complete window remains work.
