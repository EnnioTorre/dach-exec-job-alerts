---
id: plan-resilient-fetch-engine
status: revised
created: 2026-12-30
updated: 2026-12-31
revised: 2026-12-31
revision-count: 1
parent: ./prd.md
prd: ./prd.md
---

# Plan: Resilient Fetch Engine

## Outcome and baseline

Deliver [the PRD](prd.md) (BAC-1 to BAC-11) without changing ranking, scoring or the role gate.
Healthy-run output stays identical except for rows that only came from queries pruned under
BAC-9. Baseline: main `9e1ac21`, including merged Stories 1–3 and temporary workarounds #385/#386.
The earlier 2026-12-30 reconciliation remains historical; R1 below records the first formally
numbered revise-plan pass.

## Revision Log

| Rev | Date | Trigger | Summary |
|---|---|---|---|
| R1 | 2026-12-31 | Owner cleanup requirement, #393 scope gaps and review fix | Split S4a/S4b; sequence shared scheduling and retirement; add BAC-11 coverage; preserve completed stories |

Absorb: the new requirement adds retirement and provider migration without changing the problem
or engine architecture. Completed S1–S3 require no rework. S4–S6 and final acceptance are modified;
S7/S8 retain their contracts. S4b and S10 are new implementation slices. No stories or BACs removed.

## State at re-plan

| Item | State |
|---|---|
| #381 config trial (weights 0.6/0.1/0.3, narrowed role terms) | merged `d404a9a` |
| #385 temporary workaround: throttled own pages are left out and listed in a warning, rest published | merged `07e7f10`; removed at S7 (hard failure decided) |
| #384 engine core | merged `d83b795`; finalisation record in #388 |
| #383 PRD, spec and initial plan | merged `9e1ac21` |
| #389 query analysis | merged `9990d1f`; 54 keep, 6 candidates, 9 inconclusive |
| #391 query replacements | merged `a28f5c3`; two replacements, four documented deferrals |
| #392 S3 finalisation and S4 specification | open; specification needs R1 reconciliation |
| #393 S4 initial implementation | open at `ea4ab06`; title-fallback blocker fixed, re-review needed |
| #394 cleanup requirement and R1 plan | open; no runtime cleanup implemented |

## Decisions (owner unavailable; defaults adopted, change on this PR if wrong)

1. Five attempts in total per unit (1 try + 4 retries); back-off 30/60/120/180s.
2. Retries resume from the failed step (page or posting), not the whole source.
3. An exhausted scrape source is reported and the existing count/source thresholds decide the run.
4. Scrape budget about 30-40 minutes with a hard cap that fails open units with a message.
5. **Decided by the owner (2026-12-30): hard failure.** Publication evidence that is still
   missing after the engine's 5 attempts fails the run with the clear message (BAC-4 stands as
   written). The warning-and-publish-the-rest behaviour of #385/#386 is a temporary workaround
   only; S7 removes it completely rather than folding it in.
6. S2 fixed the useful-query rule: positive pool/shortlist/publication evidence protects queries;
   candidates require three distinct comparable healthy runs with known publication outcome.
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
| S3 | Replace or remove queries without useful yield, citing S2 | 7, 9, 10 | S2 | merged #391 `a28f5c3` |
| S4a | Scheduled per-page detail batching, one request per attempt, cache reuse, metadata/cap preservation; no cross-source claim | 1, 2, 7 | S1 | #393 open; revised R1, former S4 initial slice |
| S4b | Provider-origin detail probes use shared transport/cache and bounded requests; inventory remaining detail callers | 1, 2, 7, 11 | S4a | new R1; pending; S4 completes only after both slices |
| S5 | Expose resumable LinkedIn search/detail units to a shared source scheduler; nonblocking domain cooldowns and registry-order merge | 1, 2, 5, 7 | S3, S4b | revised R1; pending |
| S6 | Adapt html/json/provider discovery work to the shared scheduler so another board actually runs during LinkedIn cooldown | 1, 5, 7 | S5 | revised R1; pending; completes cross-source interleaving |
| S7 | Publication evidence through engine and hard failure; cache top-up for missing final shortlist pages; remove #385/#386 workaround | 3, 4 | S4b, S6 | pending |
| S8 | Failure and warning message in the job summary and the failure-notify issue; thin-list failures use the same format | 6 | S7 | pending |
| S10 | Retire superseded search/detail retry paths and obsolete breaker/helper/config/test/doc code after all callers migrate; preserve provider discovery and pacing | 7, 11 | S4b, S5, S6, S7, S8 | pending |
| S9 | Acceptance tests across the pipeline, docs reconcile, PRD acceptance | 1-11 | all implementation including S10 | pending |

S1–S3 are complete; do not restart them. Remaining activation is sequential because the shared
scraper surfaces overlap. Read-only fixture preparation may proceed independently, but do not
implement S5/S6 on unmerged branches or concurrently edit their shared orchestration.

## Dependencies

```mermaid
graph TD
  S1 --> S4a
  S2 --> S3
  S4a --> S4b
  S3 --> S5
  S4b --> S5
  S5 --> S6
  S6 --> S7
  S4b --> S7
  S7 --> S8
  S4b --> S10
  S5 --> S10
  S6 --> S10
  S7 --> S10
  S8 --> S10
  S10 --> S9
  S3 --> S9
```

## New and modified slice contracts

- **S4a (M, revised R1):** #393 is a bounded partial delivery, not full S4 acceptance.
  Keep own-page identity, metadata, card title fallback and independent caps. No empty failure
  payload or nested retries. The #392 spec must distinguish this from global scheduling.
- **S4b (M, new R1, slug `linkedin-provider-detail-engine`):** migrate provider/search-origin
  posting probes, including language-detection fallbacks, to shared detail transport. Tests
  prohibit legacy fetch while exercising provider-origin rows, cache and exhausted requests.
- **S5 (M per slice, revised R1):** separate preparation/activation if needed. A scheduled unit
  must yield control on cooldown; per-page nested engine calls do not satisfy this contract.
- **S6 (M per adapter, revised R1):** preserve provider fallback/discovery behaviour while
  executing ready boards in S5's scheduler. Verify actual mixed-domain execution, not just core
  queue tests. Do not delete search providers as a shortcut.
- **S10 (M per cleanup slice, new R1, slug `retire-legacy-fetch`):** inventory production,
  optional AI/second-pass, publication and helper callers; remove only superseded paths with
  zero remaining callers. Retire obsolete breaker/counter/retry knobs, tests and docs together.
  Keep pacing, supported parsers, caches and active provider discovery. Deletion is incremental
  and gated by migrated callers; no long-lived dual implementation at PRD acceptance.
- **S9 (M, revised R1):** acceptance covers all 11 BACs and requires S10 merged. S4a alone
  cannot establish interleaving, complete migration or retirement.

Each slice stays within 200 changed lines and three code/test/config files, SDLC excluded.
Sizing is provisional: split at specification if implementation plus tests exceed the limit.

## Test plan and BAC coverage

Names below are planned unless identified as existing; tests must be committed with their code.

| Test / evidence | Level / type | Risk mitigated | Stories | BACs |
|---|---|---|---|---|
| Existing core retry, ordering and terminal tests | Unit / functional | Unbounded retries, failure payloads, synthetic values | S1 | 1, 2, 3, 5, 8 |
| Existing analysis distinct-run/publication tests and corrected report | Unit / functional | Unsafe query removal, missing evidence treated as zero | S2 | 9, 10 |
| Existing replacement config/parser tests and dispositions | Unit / regression | Changed useful queries, invalid URLs | S3 | 7, 9, 10 |
| `test_prefetch_then_parse_handles_fallback_without_legacy_fetch` | Integration / regression | Scheduled parser bypasses engine | S4a | 2, 7 |
| `test_provider_probe_uses_engine_without_legacy_fetch` | Integration / functional | Provider-origin old retry path survives | S4b | 2, 7, 11 |
| `test_other_source_runs_during_linkedin_cooldown` | Integration / functional | Per-call batching falsely labelled cross-source scheduling | S5, S6 | 1, 5 |
| `test_healthy_scheduler_preserves_registry_order_and_metadata` | Integration / regression | Ordering, caps, healthy output drift | S4b, S5, S6 | 5, 7 |
| `test_publication_exhaustion_fails_without_issue_creation` | Integration / negative | Unverified publication, silent skipping | S7 | 2, 3, 4 |
| `test_failure_summary_and_notification_include_final_reason` | Integration / functional | Bare traceback or misleading success notification | S8 | 6 |
| Caller inventory plus `test_no_legacy_fetch_in_supported_pipeline_paths` | Integration / regression | Dead/dual paths survive cleanup | S10 | 7, 11 |
| Full offline suite and deterministic end-to-end fixtures | System / acceptance | Cross-stage regressions and real HTTP in tests | S9 | 1–11 |

## File overlap and sequencing

| Slice | Likely implementation surfaces | Sequencing |
|---|---|---|
| S4b | scrape_jobs.py, linkedin_details.py, provider-probe tests | Wait for #393; update caller adapters, not simultaneous S5 edits |
| S5 | scrape_jobs.py, fetch_engine.py, scheduler tests | After S4b; preparation/activation PRs if needed |
| S6 | scrape_jobs.py, provider/source helpers, adapter tests | After S5; split adapter families |
| S7 | digest_validation.py, linkedin_details.py, validation tests | After S6/S4b; preserve hard-failure policy |
| S8 | create_issue.py, workflows, notification tests | After S7 |
| S10 | Migrated helper modules, related config/tests/docs | After S4b–S8; remove per obsolete subsystem |

## Specification reconciliation

Completed S1–S3 specifications remain historical records, unchanged. #392's still-specified S4
task needs R1 re-specification to separate S4a/S4b and clarify S5/S6 scheduling ownership.
It is in an open PR, so this revision flags it here rather than overwriting another branch.
No S4b/S5/S6/S10 implementation specs exist yet; create them before building their slices.

## Risks to watch while building

- Cleanup is required, not an indefinite fallback. S4b owns provider detail migration; S5/S6
  own cross-source scheduling. S10 deletes old paths only after production/optional caller
  inventory proves they are unused, with regression tests and related docs/config cleanup.
- Respect small-PR limits: split retirement by coherent caller migration/obsolete subsystem,
  never delete still-used provider discovery or rate limiting just to reduce line count.

- S2 depends on run artifacts being available (retention). If the window is thin, the report says
  so and S3 prunes only on clear evidence (BAC-10).
- Splitting a LinkedIn source into steps must keep result order identical (BAC-5, BAC-7).
- The existing 429 tests expect one 60s wait and two calls; S7 changes them deliberately and must
  keep "a blocked page is never certified as no location".
- Run time: cool-downs add time; the budget cap bounds it.
- A persistent runner-IP block still ends in a clear report, never a silent skip. A different
  egress is a separate decision.

## Next action

Review #393's fallback fix and this #394 revision; reconcile #392 before Story 4 acceptance.
After #393 merges, specify and implement S4b. S3 replaced two broad Karriere queries and
retains four candidates with unresolved overlap/attribution. S2 analysed five retained runs: 69 historical variants, 54 keep,
6 candidates and 9 inconclusive after review: distinct run IDs and actual publication evidence
are required. Four previous candidates lack sufficient evidence and are now inconclusive.
Examine current definitions and deduplication overlap before changing the six candidate sources;
retain candidates whose attribution remains unknown. Do not prune the nine inconclusive variants.
Owner decision 7 (LinkedIn policy) remains open but does not block offline analysis.
