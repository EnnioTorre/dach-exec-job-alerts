---
id: spec-ai-unclassified-failure-guidance
status: complete
created: 2026-12-03
story: "Story 14"
type: rework
reworks: ["copilot-client-retry-policy", "ai-steps-fail-loud-and-alert"]
deviations: []
---

# Specification: Unclassified AI failures are never reported as exhausted allowance

## Context

PRD [ai-enrichment-reliability](../../prds/ai-enrichment-reliability/prd.md) revised **BAC-10** on
2026-12-03: allowance exhaustion fails fast only when Copilot **positively identifies** it; any other
failure is retried within the bounded budget and fails the run **without** being reported as
confirmed exhaustion. The Copilot CLI probe
([findings](../copilot-cli-probe/findings.md) §3, §8) never observed an exhaustion signal, so an
exhausted allowance may surface as an unclassified failure.

Stories 3 (`copilot-client-retry-policy`, PR #207) and 9 (`ai-steps-fail-loud-and-alert`, PR #217)
are complete. As built, `copilot_client.request_once` already maps unrecognised non-zero exits to
`AITransientError` (`test_unrecognised_failure_classified_transient`), but:

1. no test proves the **retry path** ends in `AIUnavailable` without exhaustion wording; and
2. the failure-notify issue only guides the *identified* exhaustion and access cases, leaving the
   owner without a next step for a persistent unclassified failure.

## Change

- `.github/workflows/dach-exec-job-alerts-failure-notify.yml`: add one guidance line — if the AI error
  is unclassified and persists, check Copilot usage and billing (the CLI may not report an exhausted
  allowance) or set `AI_ENRICHMENT=off`.
- No production Python change.

## Tests

| Test | BAC | ITPF Level / Type | Verifies |
|---|---|---|---|
| `test_unidentified_failure_retried_then_fails_without_exhaustion_wording` (`test_copilot_client.py`) | BAC-10 | CT / Functional | An unrecognised exit-1 failure is attempted `AI_MAX_ATTEMPTS` (3) times, ends in `AIUnavailable` naming the stage and cause, and neither the error nor the retry log says "allowance" or "exhausted". |
| `test_failure_notify_guides_unclassified_ai_failure` (`test_workflow_ai_steps.py`) | BAC-8, BAC-10 | CT / Functional | The failure issue body tells the owner to check Copilot usage and billing for a persistent unclassified AI error. |

## Size

3 code/test files, about 25 added lines — within `shared.md` limits.

## Blast radius

The notify body is consumed only by humans reading the failure issue. `test_failure_notify_links_run_and_gives_ai_guidance`
and `test_failure_notify_has_no_retired_capi_wording` keep passing (existing lines unchanged).
