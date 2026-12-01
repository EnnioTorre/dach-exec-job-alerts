# Story 12: Copilot proof and switch-on evidence

## Status

All three consecutive AI-enabled manual runs completed successfully, including the forced
source-suggestions trial. The per-run request counts and monthly cost projection are recorded below.
No repository-variable update was made during this work; scheduled switch-on confirmation remains
pending.

## Manual runs

| Trial | Run | Inputs | Result | Digest |
|---|---|---|---|---|
| 1 | [46600721019](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46600721019) | `ai_enabled=true`, `force_thin_suggestions=false` | Green; AI pre-rank applied 120 updates; final enrichment completed; suggestions skipped because results were not thin; **7 Copilot requests** | [Issue #220](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/220) |
| 2 | [46604576324](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46604576324) | `ai_enabled=true`, `force_thin_suggestions=false` | Green; AI pre-rank applied 120 updates; final enrichment re-ranked 7 jobs; suggestions skipped because results were not thin; **7 Copilot requests** | [Issue #221](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/221) |
| 3 | [46608762508](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46608762508) | `ai_enabled=true`, `force_thin_suggestions=true` | Green; AI pre-rank applied 120 updates; final enrichment re-ranked 8 jobs; source suggestions returned 4 new sources and 0 improvements; **8 Copilot requests** | [Issue #222](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/222) |

All three digests say **“AI pre-rank cleanup: Yes”** and include the AI source columns
(`AI Quality` and `Recommendation`). The forced source-suggestion answer passed validation, and the
second scrape/rank pass completed successfully.

## Credentials and scheduled state

- Scanned all three completed Actions logs for unmasked token-shaped values: none found. GitHub's log
  rendering masks `GITHUB_TOKEN`; `COPILOT_GITHUB_TOKEN` was empty in the logged environment.
- The latest scheduled run before these trials was run
  [46447937108](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/46447937108)
  on 2026-11-30; its log says **“AI enrichment: disabled.”**
- No scheduled run occurred during the three manual trials; the run history still shows the
  2026-11-30 scheduled run as the latest scheduled event.
- The current token cannot read repository Actions variables (`gh variable list` returned HTTP 403).
  No variable update was issued; verify its state and scheduled behavior before switch-on.

## Usage and allowance

Request counts are derived from the run inputs and code path: the pre-ranker processes at most 120
rows in batches of 20 (six calls), final enrichment makes one call, and the forced suggestion stage
makes one additional call. The completed logs contain no AI retry entries. Thus the runs used
7, 7, and 8 Copilot requests, respectively.

The Story 1 probe measured about 1.1–1.6 AI credits and 7–8 premium requests per daily run, or about
35–50 credits and 210–240 requests per month. This estimate is 3.5–5% of the 1,000-credit Copilot
Pro base allowance recorded in the PRD. The Actions logs and uploaded job-data artifacts do not
expose actual credit totals, so the credit projection uses the probe's measured per-run range rather
than claiming an exact billed amount for these trials.

## Remaining acceptance actions

1. Confirm or set repository variable `AI_ENRICHMENT=on` after reviewing the recorded allowance
   projection. The current token lacks Actions variable access (HTTP 403); the owner must update it
   through GitHub settings or provide a suitably scoped token.
2. Verify that the next scheduled run makes AI requests.
