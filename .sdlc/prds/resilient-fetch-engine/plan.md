---
id: plan-resilient-fetch-engine
status: planned
created: 2026-12-30
updated: 2026-12-30
parent: ./prd.md
prd: ./prd.md
---

# Plan: Resilient Fetch Engine

## Outcome and baseline

Deliver [the PRD](prd.md) (BAC-1 to BAC-10) without changing ranking, scoring or the role gate.
Healthy-run output stays identical except for rows that only came from queries pruned under
BAC-9. Baseline: main `07e7f10` (includes the merged config PR #381 and the merged temporary
workaround #385). Re-planned 2026-12-30 after the PRD gained the query-usefulness goal.

## State at re-plan

| Item | State |
|---|---|
| #381 config trial (weights 0.6/0.1/0.3, narrowed role terms) | merged `d404a9a` |
| #385 temporary workaround: throttled own pages are left out and listed in a warning, rest published | merged `07e7f10`; removed at S7 (hard failure decided) |
| #384 engine core | merged `d83b795`; finalisation record in #388 |
| #383 PRD, spec and this plan | open, awaiting review |

## Decisions (owner unavailable; defaults adopted, change on this PR if wrong)

1. Five attempts in total per unit (1 try + 4 retries); back-off 30/60/120/180s.
2. Retries resume from the failed step (page or posting), not the whole source.
3. An exhausted scrape source is reported and the existing count/source thresholds decide the run.
4. Scrape budget about 30-40 minutes with a hard cap that fails open units with a message.
5. **Decided by the owner (2026-12-30): hard failure.** Publication evidence that is still
   missing after the engine's 5 attempts fails the run with the clear message (BAC-4 stands as
   written). The warning-and-publish-the-rest behaviour of #385/#386 is a temporary workaround
   only; S7 removes it completely rather than folding it in.
6. The "useful query" rule is fixed in S2 (default: zero rows reaching the pool or the shortlist
   across the analysed runs; window decided from the available run artifacts).
7. **Needs owner decision.** LinkedIn's robots.txt disallows all automated access. Options:
   continue knowingly, reduce footprint, or drop LinkedIn scraping. S2 and S3 reduce the footprint
   regardless.

## Stories (execution order)

Each PR is at most 200 changed lines and 3 code/test files; `.sdlc/` excluded. Never stack on an
unmerged feature branch: after the base merges, branch from main.

| # | Story | BACs | Depends on | Status |
|---|---|---|---|---|
| S1 | Engine core: units, attempts, per-domain cool-down, time budget, failure formatter, fake-clock tests; operational exceptions reported and failed payloads cleared | 1, 2, 3, 5, 8 | none | merged #384 `d83b795` |
| S2 | Query-usefulness analysis: offline script plus a committed report from recent run artifacts (per-source funnel, published rows per query); fixes the "useful" rule | 9, 10 | none | merged #389 `9990d1f`; finalisation #390 |
| S3 | Replace or remove queries without useful yield in `sources.json` / `position_filter.json`, citing S2 | 7, 9, 10 | S2 | implemented #391; two Karriere replacements, four evidence-limited deferrals; review pending |
| S4 | LinkedIn detail fetches on the engine; shortlisted-page top-up belongs to S7 | 1, 2, 7 | S1 | S4a merged #393 `b959912`; S4b merged #395 `7404f23`, prerequisite #396; [finalisation](../../tasks/linkedin-detail-engine/finalisation.md) |
| S5 | LinkedIn search pages on the engine with per-step resume; replace the blocking sleep and streak breaker | 1, 2, 5, 7 | S3, S4 | pending |
| S6 | Other sources (html, json_api, google_proxy) on the engine; registry-order merge | 5, 7 | S1 | pending |
| S7 | Publication evidence on the engine (5 attempts, interleaved); remove the #385/#386 workaround entirely (decision 5: hard failure, BAC-4 unchanged); update the single-retry tests | 3, 4 | S1, S4 | pending |
| S8 | Failure and warning message in the job summary and the failure-notify issue; thin-list failures use the same format | 6 | S7 | pending |
| S9 | Acceptance tests across the pipeline, docs reconcile, PRD acceptance | 1-10 | all | pending |

Parallel: S2 needs no engine and can start now. After S1 merges, S4 and S6 can run alongside S2
and S3. S5 waits for both S3 and S4.

S4 delivery is bounded to per-page detail batching and provider-origin detail migration.
Cross-source scheduling remains S5/S6; evidence top-up and final hard failure remain S7.
Specification reconciliation (#392) and plan revision R1 (#394, including mandatory legacy
retirement before acceptance) remain open; this status update does not replace those revisions.

## Risks to watch while building

- S2 depends on run artifacts being available (retention). If the window is thin, the report says
  so and S3 prunes only on clear evidence (BAC-10).
- Splitting a LinkedIn source into steps must keep result order identical (BAC-5, BAC-7).
- The existing 429 tests expect one 60s wait and two calls; S7 changes them deliberately and must
  keep "a blocked page is never certified as no location".
- Run time: cool-downs add time; the budget cap bounds it.
- A persistent runner-IP block still ends in a clear report, never a silent skip. A different
  egress is a separate decision.

## Next action

Review #390 and #391. S3 replaces two broad Karriere queries with IT leadership searches and
retains four candidates with unresolved overlap/attribution. S2 analysed five retained runs: 69 historical variants, 54 keep,
6 candidates and 9 inconclusive after review: distinct run IDs and actual publication evidence
are required. Four previous candidates lack sufficient evidence and are now inconclusive.
Examine current definitions and deduplication overlap before changing the six candidate sources;
retain candidates whose attribution remains unknown. Do not prune the nine inconclusive variants.
Owner decision 7 (LinkedIn policy) remains open but does not block offline analysis.
