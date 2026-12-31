---
id: resilient-fetch-engine
status: draft-for-owner-confirmation
created: 2026-12-30
---

# Resilient fetch engine (429 handling, interleaving, clear failures)

## Problem

Run 52743287864 (30 Dec) failed with `Cannot verify final own-ad evidence (HTTP 429)`.
LinkedIn throttled the runner IP all run (about 103 HTTP 429s). The scraper is one
sequential loop, 31 of 50 sources are LinkedIn searches in one block, and a back-off is a
blocking `time.sleep` with one retry. A page that hit 429 during the scrape was never cached,
so publication re-fetched it while the IP was still throttled and the run aborted with a bare
traceback. Other open-source scrapers report the same pattern (JobSpy #497/#458/#445);
LinkedIn sends no `Retry-After`, so back-off must be chosen by us.

## Goals

1. Fetch each source until it succeeds without error, then move to the next.
2. Retry a source at most 5 attempts in total, with growing cool-downs.
3. While a domain cools down, run units of other domains (interleaving) instead of sleeping.
4. Never skip or certify an unverifiable page: a required page still failing after its
   attempts fails the run.
5. Every failure names the cause, postings, statuses and attempts in one clear message
   (log, job summary and the existing failure-notify issue).

## Owner decisions (defaults used until confirmed)

| # | Question | Default |
|---|---|---|
| 1 | "No more than 5 times" | 5 attempts in total (1 try + 4 retries) |
| 2 | Retry scope | Resume from the failed step (page or posting), not the whole source |
| 3 | Exhausted scrape source | Recorded and reported; existing count/source thresholds decide the run. Missing publication evidence always fails the run |
| 4 | Time budget | About 30-40 minutes for the scrape; a hard overall cap fails a real outage |

## Design

- A unit is a source, or for LinkedIn one search page or one posting detail fetch.
- Single-threaded scheduler with a queue ordered by "ready at" time. Per-domain cool-down
  state: a 429 cools the whole domain; other domains keep running.
- Transient: 429, 5xx, timeout, empty page where content is expected. Back-off 30s, 60s,
  120s, 180s with jitter; no reliance on `Retry-After`.
- Permanent: 404/410 is done (posting gone); 403 recorded as blocked after one short probe.
- Results merged in registry order so ranking and tests stay deterministic.
- A per-source report (attempts, final status, reason) feeds the failure message.
- No auth bypass, no CAPTCHA solving, no proxy or cookie tricks. `/jobs-guest/` is disallowed
  in LinkedIn's robots.txt and hiQ lost on terms of service: a policy risk to keep documented.

## Stories (each a small PR, at most 200 changed code/test lines and 3 code/test files)

1. Engine core: units, attempts, per-domain cool-down, report; offline fake-clock tests.
2. LinkedIn search and detail fetches on the engine; cache every shortlist page.
3. Remaining sources on the engine; registry-order merge.
4. Publication evidence on the engine (interleaved, 5 attempts) plus the clear failure
   message in the log, job summary and failure issue. Thin-list failures get the same format.

## Query usefulness (added 2026-12-30)

Before queries run through the engine, analyse the existing ones offline from recent run
artifacts (per-source funnel: fetched, passed role gate, reached pool, shortlisted, published).
A query with no useful yield over the analysed window is replaced or removed, with evidence
committed. This reduces LinkedIn volume and run time. Stories S8 (analysis) and S9 (replacement)
precede the LinkedIn engine story.

## Acceptance (draft)

- Given LinkedIn 429 then 200, the engine continues with other domains during the cool-down and
  retries LinkedIn after it, with no blocking sleep.
- Given a source failing 5 times, it is reported failed with its last status and not retried.
- Given a required evidence page still 429 after 5 attempts, the run fails with a message naming
  the posting, status and attempts; nothing is published.
- Given the same inputs, the merged output order is identical to registry order.
- No live HTTP in tests; time is faked.

## Legacy retirement

Legacy search/detail retirement is now explicitly in scope (owner request, 2026-12-31).
S4b migrates provider-origin probes; S10 removes obsolete retry/breaker/helper branches after
all production and optional callers migrate. Preserve discovery providers, metadata parsing,
cache contracts and rate limiting. BAC-11 in the PRD defines completion evidence.

## Out of scope

Proxies or residential egress, browser automation, cookie replay, any CAPTCHA or auth handling,
the earlier skip-on-429 approach (rejected by the owner).
