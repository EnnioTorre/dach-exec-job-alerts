# StepStone Reachability Spike Findings

**Completed:** 2026-12-07
**Timebox used:** approximately 15 minutes
**New probe runs:** 0
**Evidence window:** latest 14 successful workflow runs available on 2026-12-07
**Recommendation:** no production change from this spike; keep current direct sources and search
sources, and seek clarification on applicable terms before any new direct probing.

## Executive Summary

The direct StepStone sources produced rows in **2 of the latest 14 workflow runs (14%)**. In the
other 12 runs the first Austria URL exhausted three 25-second read timeouts and the shared
StepStone breaker skipped both remaining URLs. Therefore, the failure evidence is about the
StepStone brand from the runner, not an independent test of each of the three URLs.

The configured search sources `google_stepstone_at` and `google_stepstone_de` each returned 20
StepStone-hosted postings in all 14 runs. In the five retained artifacts inspected, each produced
20 distinct application URLs per run. In the two runs where direct sources returned, their
deduplicated raw rows contained 59 and 60 distinct direct URLs, with no URL overlap against the
40 search-source URLs in the corresponding artifacts. The search sources therefore provided
complementary coverage during those samples, but this does not establish that all results were
current, complete, or equally relevant.

No new HTTP requests were sent to StepStone or search providers. The accessible robots.txt files
do not disallow the configured `/jobs/cto` and `/jobs/head-of-engineering` paths. The official
Austria advertising-customer AGB page was accessible, while the corresponding Germany URL
returned 404; the general `/agb` pages returned HTTP 403 for both markets. The applicable general
terms for automated access could not be verified. In line with the spike's no-bypass rule, no
alternate URL, identity, proxy, or access path was tried.

## Question 1 — Direct reachability from the runner

The latest 14 workflow runs show direct source rows in 2 runs and zero direct rows in 12 runs.
On the 12 failed runs, logs show three 25-second read timeouts for the first URL,
`stepstone_at_cto`; the shared `stepstone` breaker then skipped `stepstone_at_hoe` and
`stepstone_de_hoe`. Those skips are not independent requests and cannot be interpreted as
failures of the corresponding endpoints.

In the two successful runs, the scrape stats reported 25 rows for each direct source. The raw
artifacts contained 25 rows for `stepstone_at_cto`, 24–25 for `stepstone_at_hoe`, and 23–25 for
`stepstone_de_hoe` after cross-source deduplication.

| Workflow run | Started (UTC) | Event | Direct source stats | Result |
|---|---:|---|---:|---|
| [47654016423](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47654016423) | 2026-12-06 13:16 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [47523792150](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47523792150) | 2026-12-05 13:13 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [47356117475](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47356117475) | 2026-12-04 14:38 | dispatch | 0 / 0 / 0 | timeout, then same-brand skips |
| [47271513730](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47271513730) | 2026-12-04 05:07 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [47029610844](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/47029610844) | 2026-12-03 03:41 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [46760262072](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46760262072) | 2026-12-01 22:29 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [46659160255](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46659160255) | 2026-12-01 13:42 | dispatch | 0 / 0 / 0 | timeout, then same-brand skips |
| [46640090880](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46640090880) | 2026-12-01 11:49 | dispatch | 0 / 0 / 0 | timeout, then same-brand skips |
| [46608762508](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46608762508) | 2026-12-01 08:38 | dispatch | 0 / 0 / 0 | timeout, then same-brand skips |
| [46604576324](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46604576324) | 2026-12-01 08:10 | dispatch | 25 / 25 / 25 | all direct sources returned rows |
| [46600721019](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46600721019) | 2026-12-01 07:43 | dispatch | 0 / 0 / 0 | timeout, then same-brand skips |
| [46447937108](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46447937108) | 2026-11-30 15:14 | schedule | 25 / 25 / 25 | all direct sources returned rows |
| [46266437757](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46266437757) | 2026-11-29 13:14 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |
| [46146845578](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46146845578) | 2026-11-28 12:53 | schedule | 0 / 0 / 0 | timeout, then same-brand skips |

Two successes occurred at different times of day, but 14 observations with only two successes
are not enough to establish a time-of-day pattern. The logs do not independently test the German
URL on the failed runs.

## Question 2 — Permitted alternative coverage

The two already-configured search sources returned 20 rows each (40 total) in every one of the
14 runs. In five retained `jobs_raw.json` artifacts, the application URLs were unique within each
source and on the expected StepStone country domain. In the two successful direct-source artifacts:

| Workflow run | Direct raw rows after dedup | Search-source rows | Direct/search URL overlap |
|---|---:|---:|---:|
| 46447937108 | 72 (59 distinct direct URLs) | 40 (40 distinct URLs) | 0 |
| 46604576324 | 74 (60 distinct direct URLs) | 40 (40 distinct URLs) | 0 |

The search-source results were complementary in these two snapshots, not duplicates of the direct
results. Search results may be stale or may represent different query coverage; these artifacts do
not prove freshness, completeness, or parity with direct result pages. No new search query was
issued for this spike.

The StepStone Austria and Germany [robots.txt](https://www.stepstone.at/robots.txt) /
[robots.txt](https://www.stepstone.de/robots.txt) files were read. Their disallow rules do not
match the configured `/jobs/cto` or `/jobs/head-of-engineering` paths. The robots.txt text also
requires compliance with the robots exclusion standard. Austria's
[`/e-recruiting/agb`](https://www.stepstone.at/e-recruiting/agb) page was accessible but describes
contractual terms for advertising customers; the corresponding
[Germany URL](https://www.stepstone.de/e-recruiting/agb) returned 404. The general
[`/agb`](https://www.stepstone.at/agb) pages returned HTTP 403 for both markets
([Germany](https://www.stepstone.de/agb)). No general terms governing automated access to public
listings could therefore be verified. This spike makes no legal conclusion and sends no new
direct requests.

## Question 3 — Timeout cost

On failed runs, the first direct source makes three attempts with a 25-second read timeout each:
up to **75 seconds of read-timeout budget** before the shared breaker skips the other two
StepStone URLs. This is a timeout-budget estimate, not wall-clock elapsed time; rate limiting,
retry sleeps, scheduling, and later pipeline stages add time. Successful-run logs do not provide
per-source elapsed durations, so there is insufficient evidence to select a shorter timeout.

## Decision and Next Steps

- Make no production changes to the direct-source timeout, retry policy, headers, or URLs from this
  spike.
- Keep the configured search sources; they consistently returned StepStone-domain results and
  supplied complementary URLs in the retained successful direct-source samples.
- Continue using the blocked-source digest when direct requests fail.
- Before any new direct probe or request-policy change, obtain or locate an accessible authoritative
  statement of the applicable terms for automated access. Do not evade blocks or robots rules.
- If an authorized, focused test later establishes a compliant timeout improvement or direct
  coverage change, propose it as a separate story through `revise-plan`.

The spike used historical workflow evidence only and stayed below its four-hour limit. No
temporary probe code or workflow was created, and no new provider or StepStone request was sent.
