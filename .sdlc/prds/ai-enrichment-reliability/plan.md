---
id: plan-ai-enrichment-reliability
status: closed
created: 2026-11-12
revised: 2026-12-03
revision-count: 3
parent: ./ai-enrichment-reliability/prd.md
prd: ./prd.md
---

## Delivery closeout (2026-12-28)

All accepted implementation stories are delivered. Story 13 remains rejected.
The previously presumed Story 12 restriction on scheduled Copilot use is
withdrawn as an unsupported closure blocker (2026-12-29). See the
[PRD closeout](prd.md) for the Actions-compute versus CLI-AI billing distinction.

# Plan: Working, Visible AI Enrichment (via GitHub Copilot)

## Roadmap Overview

This plan delivers the refined [ai-enrichment-reliability](./prd.md) PRD. The three AI stages
(pre-rank enrichment, AI enrichment, source suggestions) move off the retired GitHub Models API onto
**GitHub Copilot CLI in programmatic mode**, behind **one shared fail-loud client**
(`copilot_client.py`) with an **operator "AI enabled" switch that is off by default**. While the switch
is off, no AI request is made and the digest says "AI enrichment: disabled". Once the operator switches
it on after the proof runs, an unrecovered AI failure fails the run (ADR-0002), and the existing
failure-notify workflow opens the alert issue. All stages run with **no tools**. The source-suggestion
stage keeps its current Python prompt (decided in plan-prd, 2026-11-12), so the never-working
"Copilot agent + MCP" prompt file and its no-op workflow steps are removed.

The work is **14 stories**:
- **S1, spike:** a dispatch-only probe workflow that measures Copilot CLI behaviour: exit and error
  signals, JSON reliability, credit cost, model and Node version.
- **S2→S3, client:** the shared client, built in two steps: transport and error classification, then
  the retry policy.
- **S4→S5→S6, stage migration:** each AI stage moves onto the client, in sequence.
- **S7, digest header:** the AI-state line in the digest.
- **S8→S9, workflow:** Copilot wiring and the switch, then fail-loud plus alert wording.
- **S10→S11, retirement:** delete the retired client, then the unused local discovery tool.
- **S12, operator acceptance:** the proof runs and switching AI on. No code.
- ~~**S13, issue-behaviour E2E:** verify the user-visible digest and failure-alert issues in an
  isolated GitHub test repository.~~ **Rejected in R3** by owner decision.
- **S14, rework (R2):** the BAC-10 [revised] test and alert guidance that R1 added to the
  already-merged S3 and S9.

Every code PR stays within the team limits of ≤200 changed lines and ≤3 code/test files. Docs no
longer count toward the 3 files (shared.md, user decision 2026-11-12). Each PR reconciles the docs it
invalidates in the same PR.

Estimated total complexity **L**: about 11 small implementation PRs, one operator acceptance story,
and one isolated E2E story. Deployment is trunk-based and safe at every step, because AI is **off by
default from the first stage-migration PR onward**. Today every AI call already fails silently, so no
merged step removes working behaviour. The fail-loud change (S9) only bites once the operator
switches AI on (S12). Production issue behavior is verified only through a dedicated test
repository; no E2E test may publish test issues to the production repository. The owner-side actions
(Copilot entitlement, optional secret, repository variable) are
listed under External Action Items.

## Revision Log

| Rev | Date | Trigger | Summary |
|-----|------|---------|---------|
| R1 | 2026-12-03 | new requirement (PRD probe-based refinement, BAC-10 [revised]) + INVEST adoption | S2/S8 now fix the S1 spike's findings (`--output-format json -s`, `--disable-builtin-mcps`, `--no-custom-instructions`, `gpt-6-luna`, CLI `1.0.109`, Node 20, 300 s timeout). Rate-limit and allowance-exhausted errors are classified only on a positively observed signal; anything unrecognised is transient (BAC-10 [revised]), with new tests in S2 and S3. S9 alert guidance covers unclassified failures. S12 proves the explicit model and the never-probed suggestion prompt. External actions: CIG re-check done; Copilot-terms check added. Every story gained `Value:`/`INVEST:` lines (plan-prd INVEST gate). S13 tests re-levelled from the non-ITPF `E2E` to `SIT`. No BAC added or removed; dependency graph unchanged; no spec needs re-specification (only S1 has one, and it is complete). |
| R2 | 2026-12-03 | state reconciliation (R1 was applied to a stale local `main`; S2–S12 had already merged) | Added the Delivery Status table. Test names now match the merged suite: `test_unrecognised_failure_classified_transient`, `test_timeout_classified_transient_using_own_knob`, `test_enrich_rejects_malformed_response_shape`, `test_suggest_ai_failure_propagates`; S10's two planned tests were built as `test_retired_endpoint_absent_from_all_repository_code`. The S1 probe tests are marked not built (spike, PR #167 closed). The R1 additions that missed merged stories (S3's exhaustion-wording test, S9's unclassified-failure guidance) moved to the new **Story 14** rework. As-built deviations accepted: the per-call timeout has its own knob `AI_TIMEOUT_SECONDS` (default 300 s), and rate-limit/exhaustion are matched on documented Copilot phrases and quota codes rather than an empty table; both remain positive identifications, so BAC-10 [revised] holds. |
| R3 | 2026-12-03 | scope change (owner decision) | **Story 13 (`e2e-issue-acceptance`) rejected.** The owner will not provision an isolated test repository. BAC-1, BAC-3, BAC-4, BAC-8 and BAC-12 stay covered by component tests (S4–S9, S14) and the S12 operator UAT runs, including the real digest issues #220–#222 and the scheduled switch-on runs. The S13 tests are struck from the Test Plan and BAC Coverage Matrix; the test-repository external action is withdrawn. No other story changes; no spec existed for S13. |

## Delivery Status

| Story | Status | Evidence |
|-------|--------|----------|
| S1 | ✅ complete (spike) | [findings](../../tasks/copilot-cli-probe/findings.md); PR #167 closed unmerged |
| S2 | ✅ merged | #199 |
| S3 | ✅ merged | #207 |
| S4 | ✅ merged | #208 |
| S5 | ✅ merged | #209 |
| S6 | ✅ merged | #211, #213, #214 |
| S7 | ✅ merged | #215 |
| S8 | ✅ merged | #216 |
| S9 | ✅ merged | #217 |
| S10 | ✅ merged | #218 |
| S11 | ✅ merged | #219 |
| S12 | ✅ complete (Copilot-terms check still open) | #223 (proof runs 46600721019, 46604576324, 46608762508); switch-on confirmed by scheduled runs 46760262072 and 47029610844 |
| S13 | ❌ rejected (R3) | owner decision 2026-12-03; no isolated test repository |
| S14 | ✅ merged | #228 |

## Dependency Graph

```mermaid
graph LR
    S1[S1: copilot-cli-probe] --> S2[S2: copilot-client-transport]
    S2 --> S3[S3: copilot-client-retry-policy]
    S3 --> S4[S4: ai-pre-rank-on-copilot]
    S4 --> S5[S5: ai-enrich-on-copilot]
    S5 --> S6[S6: ai-suggest-on-copilot]
    S2 --> S7[S7: digest-ai-state-header]
    S1 --> S8[S8: workflow-copilot-transport]
    S6 --> S8
    S8 --> S9[S9: ai-steps-fail-loud-and-alert]
    S9 --> S10[S10: retire-github-models]
    S10 --> S11[S11: delete-discover-sources-tool]
    S7 --> S12[S12: ai-switch-on-proof]
    S10 --> S12
    S7 --> S13[S13: e2e-issue-acceptance]
    S9 --> S13
    class S13 rejected
    S3 --> S14[S14: ai-unclassified-failure-guidance]
    S9 --> S14
    classDef rejected stroke-dasharray: 5 5,color:#999
```

- **Critical path:** `S1→S2→S3→S4→S5→S6→S8→S9→S10→S12`, 10 stories, each S or M.
- **Parallel work:** S7 can run alongside S3–S6 (different files). S11 runs after S10, alongside
  S12.
- **Why S4→S5→S6 are sequential, not parallel:** each stage migration reconciles the same "which
  client the AI stages use" lines in `docs/architecture.md`. Parallel stories must not touch
  overlapping files.
- **Why S8 needs S6:** S8 removes `permissions: models: read` and the `openai` install, which the
  not-yet-migrated stages still use.
- **Why S8 needs S1:** S8 needs S1's pinned CLI version, model and Node version.
- **S13 (rejected in R3; dashed in the graph):** it uses deterministic fixtures
  and a dedicated test repository, not production variables, production issues, or live Copilot
  requests. It depends on S7's digest contract and S9's fail-loud/alert behavior.

## Stories

### Story 1: Copilot CLI probe (spike)

> **Outcome (2026-11-12):** delivered as **findings only**:
> [`.sdlc/tasks/copilot-cli-probe/findings.md`](../../tasks/copilot-cli-probe/findings.md) (run 43237422651).
> PR #167 was closed unmerged by owner decision, so no probe code is on `main`. Story 2 and Story 8
> consume the findings. Key facts:
> - **Auth:** the workflow token with `copilot-requests: write` works on Node 20 with CLI 1.0.109.
> - **Errors:** every failure exits 1, so classify by message.
> - **Output:** recommended `--output-format json -s`.
> - **Model:** recommended `AI_MODEL=gpt-6-luna`; the CLI default `claude-sonnet-5.5` costs about 30×.
> - **Flags:** add `--disable-builtin-mcps` and `--no-custom-instructions`.

- **Slug:** `copilot-cli-probe`
- **Description:** Add `.github/workflows/copilot-cli-probe.yml`, a `workflow_dispatch`-only probe.
  It follows the precedent of `searxng-query-probe.yml` and measures what the shared client needs
  before it is written.
  - **Permissions and setup:** `contents: read` and `copilot-requests: write` only. It installs a
    **pinned** `@github/copilot` version via npm on `actions/setup-node`, using the Node version the
    CLI requires. Today's main workflow uses Node 20; whether the CLI needs newer is an
    **assumption to confirm** here.
  - **Probes:**
    - (a) a real 20-row pre-rank prompt taken from a checked-in fixture;
    - (b) the enrichment prompt;
    - (c) a deliberately invalid `--model`;
    - (d) a run with no Copilot token.
  - **Invocation:** each probe runs `copilot -p … -s --no-ask-user` with **no tool grants**, and
    records the exit code, the stderr/stdout class, the output shape (with and without
    `--output-format json`), and the reported usage or credits.
  - **Never logs** a token value (no `set -x`; no echo of env).
  - **Findings note:** the spike's deliverable is
    `.sdlc/tasks/copilot-cli-probe/findings.md` (task trail, not counted). It contains:
    - the **error-classification table** (signal → ok / transient / rate-limited (+wait) / config
      / allowance-exhausted / unreadable);
    - the chosen **model** and **output format**;
    - **credits per request** and the projected per-run and monthly cost (about 7–8 requests per
      run);
    - the minimum CLI version for workflow-token auth, and the Node version;
    - whether the workflow-token path works for this personal repository, or the PAT fallback
      (`COPILOT_GITHUB_TOKEN`) is needed.

  This resolves the PRD Open Decisions "Model and output format" and "Per-run credit cost" (the
  measurement half).
- **Business Acceptance Criteria covered:** BAC-6 (credential safety of the Copilot invocation). It is
  also the enabler for BAC-6/9/10/11 classification in S2.
- **Complexity:** S
- **Value:** enabler → S2, S8: the real CLI error signals, model, output format and cost, measured before any client code is written.
- **INVEST:** spike — exempt V/E/S. Questions: auth path, error signals, output format, model, cost, CLI/Node versions; timebox: one probe run (43237422651); findings `.sdlc/tasks/copilot-cli-probe/findings.md`; consumed by S2, S8. I✓ T✓ (R1)
- **Dependencies:** None
- **Independently deployable:** Yes. Dispatch-only and read-only; no effect on the daily run.
- **Docs:** none. The probe is listed in the findings note; `docs/` is reconciled when the client lands
  (S2).
- **Code/test files:** new `.github/workflows/copilot-cli-probe.yml`, new
  `.github/tests/test_workflow_copilot_probe.py`. The findings note is in the `.sdlc/` task trail and is
  not counted.
- **Test names:**
  - `test_copilot_probe_workflow_is_dispatch_only` (CT / Non-Functional) → BAC-6. *Mechanism:
    text-assert of the workflow file, precedent `test_ci_config_trigger.py` (no pyyaml).*
  - `test_copilot_probe_grants_only_contents_read_and_copilot_requests` (CT / Non-Functional) → BAC-6.
    *Also asserts a pinned CLI version, no `--allow-tool`/`--allow-all-tools`, and no `set -x`.*

### Story 2: Shared Copilot client: switch, transport, error classification

- **Slug:** `copilot-client-transport`
- **Description:** New `.github/scripts/copilot_client.py`, inert until a stage imports it in S4.
  1. **`ai_enabled()`:** reads `AI_ENRICHMENT`. Only explicit `on`/`true`/`1`/`yes`
     (case-insensitive) enable it; unset or anything else means **disabled**. This is the single
     switch every stage and the digest consult.
  2. **`_run_copilot(argv, env)`:** a module-level `subprocess.run` wrapper with a bounded per-call
     timeout (300 s; the slowest probed call took 43 s, S1 findings §7), so tests can monkeypatch it.
     A timeout is classified as transient.
  3. **`_build_argv(prompt)`:** `copilot -p <prompt> -s --no-ask-user --output-format json
     --model $AI_MODEL --disable-builtin-mcps --no-custom-instructions` (S1 findings §4, §7).
     - **Model:** `AI_MODEL` defaults to `gpt-6-luna` (S1 findings §5). Never fall back to the CLI
       default `claude-sonnet-5.5`, which costs about 30× more.
     - **No tool grants:** no `--allow-tool` and no `--allow-all-tools`.
     - **No credit cap:** `--max-ai-credits` is not used; its "cap exceeded" signal was never observed
       (S1 findings §7), so it would surface as an unknown failure.
     - **Prompt wrapper:** the prompt is wrapped with an "answer with the JSON object only"
       instruction. The PRD allows output-format wrapping.
  4. **`request_once(prompt, *, context)`:** runs one attempt, reads the JSONL output (answer =
     `data.content` of the **last** `assistant.message` record; outcome = `result.exitCode`; errors
     from `session.error` or stderr) and classifies it through **one module-level signal table**,
     seeded **verbatim** from S1 findings §3:
     - returns the answer text on success;
     - raises `AIConfigError` on the observed signals `Execution failed: Model "<id>" is not
       available.`, `Error: No authentication information found.` and `Error: Access denied by policy
       settings`;
     - raises `AIRateLimited` (with a wait hint) or `AIAllowanceExhausted` **only on a positive match**.
       S1 observed neither signal, so both table entries start **empty**; a pattern is added only once
       the signal is seen in a real run (BAC-10 [revised]);
     - raises `AITransientError` for any other non-zero exit or a timeout — **never**
       `AIAllowanceExhausted` (BAC-10 [revised]);
     - raises `AIUnreadableResponse` for exit 0 with no readable answer (empty or prose-only).
  5. **Error text:** every error message names the stage (`context`) and the cause, and is
     **scrubbed of any token value** taken from `COPILOT_GITHUB_TOKEN`/`GH_TOKEN`/`GITHUB_TOKEN`.

  `github_models.py` is untouched; the stages still use it until S4–S6.
- **Business Acceptance Criteria covered:** BAC-15, BAC-2, BAC-6, BAC-9, BAC-10, BAC-11, BAC-14
- **Complexity:** M
- **Value:** enabler → S3–S6: one Copilot transport every AI stage reuses, replacing the dead GitHub Models path (BAC-14).
- **INVEST:** I✓ (blocked-by S1, findings delivered) V(enabler→S3) E✓ S:M T✓ (R1)
- **Revised (R1):** pinned the S1 findings (output format, extra flags, `gpt-6-luna` default, timeout,
  last-`assistant.message` answer, signal table) and BAC-10 [revised]: unobserved classes match only
  on a positive signal, unknown failures are transient. Added two tests. Watch the 200-line limit at
  `specify-task`; if it is exceeded, split the signal-table tests out per `shared.md`.
- **Dependencies:** Story 1. The classification table, model, output flag and CLI version come from
  its findings.
- **Independently deployable:** Yes. A new module nothing imports yet.
- **Docs:** `docs/building-blocks.md` "Capability: AI stages": add the `copilot_client` row
  (`ai_enabled`, `request_once`; the switch defaults off). The `github_models.py` row stays until S10.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): new `.github/scripts/copilot_client.py`, new `.github/tests/test_copilot_client.py`
  (plus the recorded S1 CLI-output fixtures inside that test module).
- **Test names:**
  - `test_ai_disabled_by_default_when_switch_unset` (CT / Functional) → BAC-15
  - `test_ai_enabled_only_for_explicit_on_values` (CT / Functional) → BAC-15
  - `test_request_invokes_copilot_cli_not_models_endpoint` (CT / Functional) → BAC-14. *Mechanism:
    monkeypatch `copilot_client._run_copilot` and capture argv (precedent: `test_scraper_loop_validate.py`
    patches `loop._run`).*
  - `test_copilot_argv_grants_no_tools` (CT / Non-Functional) → BAC-14. *Also asserts
    `--disable-builtin-mcps`, `--no-custom-instructions`, `--output-format json` and `--model gpt-6-luna`
    when `AI_MODEL` is unset.*
  - `test_auth_failure_classified_as_config_error` (CT / Functional) → BAC-6. *Mechanism: CLI
    exit/stderr fixtures recorded by the S1 probe, replayed through the patched `_run_copilot`. The suite
    has no precedent for recorded-CLI fixtures.*
  - `test_error_message_never_contains_token_value` (CT / Non-Functional) → BAC-6. *Mechanism:
    `monkeypatch.setenv` a sentinel token + `capsys`.*
  - `test_allowance_exhausted_classified_distinctly` (CT / Functional) → BAC-10. *Mechanism:
    monkeypatch a synthetic, clearly labelled pattern into the signal table; S1 recorded no real
    exhaustion output.*
  - `test_rate_limit_classified_with_wait_hint` (CT / Functional) → BAC-9. *Same synthetic-pattern
    mechanism; S1 recorded no rate-limit output.*
  - `test_empty_or_prose_output_classified_unreadable` (CT / Functional) → BAC-11
  - `test_unrecognised_failure_classified_transient` (CT / Functional) → BAC-10 *(R1)*
  - `test_timeout_classified_transient_using_own_knob` (CT / Functional) → BAC-2 *(R1)*. *Mechanism: the patched
    `_run_copilot` raises `subprocess.TimeoutExpired`.*

### Story 3: Shared retry policy (`complete_json`)

- **Slug:** `copilot-client-retry-policy`
- **Description:** In `copilot_client.py` add `complete_json(prompt, *, context, parse)`, the
  **single** policy every stage uses.
  - **Attempt budget:** `AI_MAX_ATTEMPTS` (default 3 attempts in total). This is its own knob per
    shared.md, and there is no inner-library retry.
  - **Transient failures** (`AITransientError`) and **unreadable answers** (`AIUnreadableResponse`, or
    `parse` raising a non-AI error such as `ValueError`/`json.JSONDecodeError`/`KeyError`) are retried
    with exponential backoff via `time.sleep`. The client's own typed errors are never treated as
    unreadable.
  - **Rate limits** (`AIRateLimited`): wait `max(hint, backoff)` before the next attempt. The attempt
    counts toward the budget.
  - **No retry** for `AIConfigError` and `AIAllowanceExhausted`; they are re-raised at once.
  - **Logging:** one line per retry naming the stage, attempt number and cause.
  - **After the budget is exhausted:** raise `AIUnavailable(context, last_cause)`.
  - **Return value:** whatever `parse` returns. A valid empty result (e.g. `{"updates": []}`) is
    returned normally, never retried.
- **Business Acceptance Criteria covered:** BAC-2, BAC-3, BAC-5, BAC-6, BAC-7, BAC-9, BAC-10, BAC-11
- **Complexity:** M
- **Value:** business: one retry→raise policy, so an AI outage fails loud instead of shipping a silently un-enriched digest (BAC-2, BAC-3, ADR-0002); enabler → S4–S6.
- **INVEST:** I✓ (blocked-by S2, same file) V(business) E✓ S:M T✓ (R1)
- **Revised (R1):** BAC-10 [revised]: an unidentified failure is retried within `AI_MAX_ATTEMPTS`, and
  the final `AIUnavailable` message reports the last cause without claiming allowance exhaustion.
  Added one test.
- **Dependencies:** Story 2 (same file)
- **Independently deployable:** Yes. Still not imported by any stage.
- **Docs:** `docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md`: in the follow-up line
  (`:73`), record that the shared AI client now implements retry→raise. Stage wiring lands in S4–S6
  and workflow enforcement in S9; the stage-level "aligned" wording is completed in S9.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `.github/scripts/copilot_client.py`, `.github/tests/test_copilot_client.py` (both modified).
  `test_scoring.py` is cited only as a precedent for patching `time.sleep`; it is not changed.
- **Test names:**
  - `test_transient_failure_retried_then_succeeds` (CT / Functional) → BAC-2. *Mechanism:
    `monkeypatch.setattr(copilot_client.time, "sleep", …)`, precedent `test_scoring.py`.*
  - `test_each_retry_logged_with_stage_and_cause` (CT / Functional) → BAC-2
  - `test_exhausted_retries_raise_ai_unavailable_naming_stage` (CT / Functional) → BAC-3
  - `test_config_error_not_retried` (CT / Functional) → BAC-6
  - `test_allowance_exhausted_not_retried` (CT / Functional) → BAC-10
  - ~~`test_unidentified_failure_retried_then_fails_without_exhaustion_wording`~~ *(R1; moved to
    Story 14 in R2, because S3 merged in #207 before R1 was applied)*
  - `test_rate_limit_wait_hint_honoured_and_counted` (CT / Functional) → BAC-9. *Records the sleep
    arguments.*
  - `test_unreadable_answer_retried_then_fails` (CT / Functional) → BAC-11
  - `test_attempt_budget_read_from_own_env_knob` (CT / Functional) → BAC-7
  - `test_successful_empty_result_returned_without_retry` (CT / Functional) → BAC-5

### Story 4: AI pre-rank enrichment on the shared client

- **Slug:** `ai-pre-rank-on-copilot`
- **Description:** Move `ai_pre_rank_enrich.py` from `github_models.complete_json` to
  `copilot_client`.
  - **When disabled** (`not ai_enabled()`): make **no AI request**, log "AI enrichment: disabled",
    and write the pass-through `jobs_raw_ai.json` with `ai_pre_rank_enriched: false`,
    `ai_pre_rank_updates: 0`, `ai_pre_rank_state: "disabled"`.
  - **When enabled:** each batch calls `complete_json(..., parse=_parse_updates)`.
    - `_parse_updates` accepts a JSON object whose `updates` is a list, including an **empty list**
      (a valid "no change" answer). It raises on anything unreadable, which the client then retries.
    - A raised `AIUnavailable`/`AIConfigError`/`AIAllowanceExhausted` propagates **before**
      `jobs_raw_ai.json` is written, so no partial file exists for the ranker to pick up. The stage
      exits non-zero.
    - On success it sets `ai_pre_rank_state` to `"applied"` (>0 updates) or `"no_changes"` (0
      updates), and logs "AI pre-rank updates applied: N".
  - **Unchanged:** the field-merge rules (language not overridden, relevance/URL-quality/location
    applied).
- **Business Acceptance Criteria covered:** BAC-1, BAC-3, BAC-4, BAC-5, BAC-11
- **Complexity:** M
- **Value:** user: digest readers get AI-corrected language, location and salary fields again (BAC-1).
- **INVEST:** I✓ (blocked-by S3) V(user) E✓ S:M T✓ (R1)
- **Dependencies:** Story 3
- **Independently deployable:** Yes. AI stays off by default, so the stage writes a pass-through file.
  Today every call already fails, so no working behaviour is lost. The step still has
  `continue-on-error` until S9.
- **Docs:** `docs/architecture.md`: the AI-client references for pre-rank (`:8` shared-helper
  sentence, `:43` mermaid edge, `:68` dependency row) now name `copilot_client` for pre-rank, while
  enrich and suggest remain on `github_models` until S5/S6.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `ai_pre_rank_enrich.py`, `test_ai_pre_rank_enrich.py`, `test_ai_after_pool.py` (its
  AI-path tests must enable the switch). It imports `copilot_client` (S2/S3) but does **not** modify it.
- **Test names:**
  - `test_pre_rank_disabled_makes_no_request_and_marks_state` (CT / Functional) → BAC-4
  - `test_pre_rank_applies_updates_and_reports_count` (CT / Functional) → BAC-1
  - `test_pre_rank_valid_empty_updates_is_processed_not_failure` (CT / Functional) → BAC-5
  - `test_pre_rank_failure_raises_without_writing_output` (CT / Functional) → BAC-3
  - `test_pre_rank_unparsable_batch_is_rejected_by_parser` (CT / Functional) → BAC-11

### Story 5: AI enrichment on the shared client

- **Slug:** `ai-enrich-on-copilot`
- **Description:** Move `ai_enrich.py` to `copilot_client`.
  - **When disabled:** make no AI request, and write `jobs_enriched.json` as a pass-through of the
    ranked data with `ai_enriched: false` and `ai_enrichment_state: "disabled"`, so the digest
    renders without AI columns.
  - **When enabled:** call `complete_json(..., parse=_parse_enrichment)`. `_parse_enrichment`
    requires a JSON object with a `source_analysis` list; an empty list is valid. Anything else is
    unreadable and is retried.
  - **On success:** set `ai_enrichment`, `ai_enriched: true` and `ai_enrichment_state: "applied"`.
  - **On a raised AI error:** propagate **without writing** `jobs_enriched.json`. The run fails in S9,
    and the digest step does not run.
  - **Removed:** the second `except Exception` swallow and the "Falling back to deterministic ranking
    only" path.
- **Business Acceptance Criteria covered:** BAC-3, BAC-4, BAC-11, BAC-12
- **Complexity:** S
- **Value:** user: the AI source-quality columns return to the digest (BAC-12).
- **INVEST:** I✓ (blocked-by S4, shared doc lines) V(user) E✓ S:S T✓ (R1)
- **Dependencies:** Story 4. It reconciles the same `docs/architecture.md` lines.
- **Independently deployable:** Yes. AI is off by default, and pass-through output matches today's
  effective output.
- **Docs:** `docs/architecture.md`: the AI-client references for enrichment now name
  `copilot_client`.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `ai_enrich.py`, new `test_ai_enrich.py`. No test file exists for this stage today. It imports
  `copilot_client` but does not modify it.
- **Test names:**
  - `test_enrich_disabled_makes_no_request_and_writes_passthrough` (CT / Functional) → BAC-4
  - `test_enrich_success_writes_source_analysis` (CT / Functional) → BAC-12
  - `test_enrich_failure_raises_without_writing_enriched_file` (CT / Functional) → BAC-3
  - `test_enrich_rejects_malformed_response_shape` (CT / Functional) → BAC-11

### Story 6: AI source suggestions on the shared client (no tools)

- **Slug:** `ai-suggest-on-copilot`
- **Description:** Move `ai_suggest_sources.py` to `copilot_client`, keeping its current Python prompt
  with **no tools and no MCP server** (plan-prd decision, 2026-11-12).
  - **Thin check:** results that are not thin skip the stage exactly as today (exit 0, no request,
    stale `extra_sources.json` removed). A new `AI_FORCE_THIN` knob (truthy) forces the thin path, so
    a proof run can exercise the stage.
  - **When disabled:** skip with exit 0 and no request, logging "AI enrichment: disabled".
  - **When enabled and thin:** call `complete_json(..., parse=_parse_suggestions)`, which requires a
    JSON object whose `new_sources` and `source_improvements` are lists (possibly empty).
    - **Valid empty suggestions:** exit **0** with no file (today it exits 1).
    - **Suggestions returned:** write `extra_sources.json` as today.
    - **Raised AI error:** exit non-zero.
  - **Removed:** the swallow in `call_github_models`.
  - **Deleted:** the obsolete `.github/workflows/dach-exec-job-sources-mcp.md` prompt file. The
    "Copilot agent + MCP" mechanism never ran (PRD), and the MCP option was declined.
- **Business Acceptance Criteria covered:** BAC-3, BAC-4, BAC-11, BAC-13, BAC-16
- **Complexity:** S
- **Value:** business: thin days can ask for extra sources without failing healthy runs (BAC-13).
- **INVEST:** I✓ (blocked-by S5, shared doc lines) V(business) E✓ S:S T✓ (R1)
- **Dependencies:** Story 5. It reconciles the same `docs/architecture.md` lines.
- **Independently deployable:** Yes. With AI off and normal volumes the stage behaves as today (skip).
  The workflow step that references the deleted prompt only in a comment is cleaned up in S8.
- **Docs:**
  - `docs/architecture.md`: the AI-client references for suggestions now name `copilot_client`.
    No AI stage uses `github_models` any more.
  - `TIER2_IMPROVEMENTS.md:248`: remove the link to the deleted prompt file.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `ai_suggest_sources.py`, new `test_ai_suggest_sources.py`, deleted
  `dach-exec-job-sources-mcp.md`. The `.md` counts as a doc file under shared.md.
- **Test names:**
  - `test_suggest_skipped_without_request_when_results_sufficient` (CT / Functional) → BAC-13
  - `test_suggest_valid_empty_suggestions_exits_zero_without_file` (CT / Functional) → BAC-13
  - `test_suggest_valid_suggestions_written` (CT / Functional) → BAC-13
  - `test_suggest_force_thin_knob_triggers_request` (CT / Functional) → BAC-16
  - `test_suggest_disabled_makes_no_request` (CT / Functional) → BAC-4
  - `test_suggest_wrong_shaped_answer_treated_unreadable` (CT / Functional) → BAC-11
  - `test_suggest_ai_failure_propagates` (CT / Functional) → BAC-3. *Mechanism: `main()` asserted
    via `pytest.raises(SystemExit)` or a raised `AIUnavailable`; the stage previously always exited
    0/1 itself.*

### Story 7: Digest states the AI state truthfully

- **Slug:** `digest-ai-state-header`
- **Description:** In `create_issue.py` (`format_body`, today `:299`), replace the two-state
  "AI pre-rank cleanup: ✅ Yes / ⚠️ No" line with a truthful three-state line. The state comes from
  `copilot_client.ai_enabled()` (the same switch as the stages) and `data["ai_pre_rank_enriched"]`:
  - AI switched off → "**AI enrichment:** disabled".
  - AI on, and pre-rank applied updates → "**AI pre-rank cleanup:** ✅ Yes".
  - AI on, and a successful pre-rank proposed no changes → "**AI pre-rank cleanup:** ✅ ran, no
    changes needed".

  Under the fail-loud policy, an AI failure produces no digest at all, so "⚠️ No" is retired. The AI
  source columns keep rendering only when `ai_enrichment.source_analysis` is present, which is
  unchanged, so they are absent when AI is disabled.
- **Business Acceptance Criteria covered:** BAC-1, BAC-4, BAC-5, BAC-12
- **Complexity:** S
- **Value:** user: the digest reader can tell whether AI ran, found nothing, or was disabled (BAC-1, BAC-4, BAC-5).
- **INVEST:** I✓ (blocked-by S2 only; parallel with S3–S6) V(user) E✓ S:S T✓ (R1)
- **Dependencies:** Story 2 (`ai_enabled`). Parallel with S3–S6: different files.
- **Independently deployable:** Yes. Until S8 passes `AI_ENRICHMENT` to the digest step, the switch
  reads as off, which matches the stages' disabled default from S4 on.
- **Docs:** none. `docs/scenarios.md` Scenario 2 does not describe this header line.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `create_issue.py`, `test_create_issue.py`.
- **Test names:**
  - `test_header_shows_disabled_when_ai_switch_off` (CT / Functional) → BAC-4. *Mechanism:
    `monkeypatch.setenv/delenv("AI_ENRICHMENT")`.*
  - `test_header_shows_yes_when_pre_rank_applied` (CT / Functional) → BAC-1
  - `test_header_shows_no_changes_when_ai_ran_without_updates` (CT / Functional) → BAC-5
  - `test_ai_source_columns_absent_when_ai_disabled` (CT / Functional) → BAC-12

### Story 8: Workflow wiring for Copilot + the AI switch

- **Slug:** `workflow-copilot-transport`
- **Description:** In `.github/workflows/dach-exec-job-alerts.yml`:
  - **Permissions:** add `copilot-requests: write`; **remove `models: read`**.
  - **Setup:** keep `actions/setup-node` on Node 20 (S1: install and run work on `v20.20.2`); add a
    step that installs the **pinned** `@github/copilot@1.0.109` (the only probed version); **remove
    `openai`** from the pip install line.
  - **Dispatch inputs:** add `workflow_dispatch.inputs` `ai_enabled` (boolean, default false) and
    `force_thin_suggestions` (boolean, default false).
  - **Job-level env:** add the following.
    - `AI_ENRICHMENT`: `on` when a manual run sets `ai_enabled`; otherwise the repository variable
      `vars.AI_ENRICHMENT`, falling back to `off`.
    - `AI_FORCE_THIN` from the input.
    - `AI_MODEL: gpt-6-luna` (S1 findings §5; not the CLI default).
  - **Copilot token:** pass it to the three AI steps as `COPILOT_GITHUB_TOKEN:
    ${{ secrets.COPILOT_GITHUB_TOKEN }}` (optional PAT fallback) plus `GITHUB_TOKEN: ${{ github.token }}`.
  - **Remove** the no-op "MCP source suggestions (optional)" and "Detect MCP suggestions output"
    steps, and the `if:` that referenced them on "AI source suggestions".
  - **Comments:** update the stage comments that say "GitHub Models".
  - **Unchanged here:** `continue-on-error` stays on the AI steps until S9. Triggers stay `schedule` +
    `workflow_dispatch` only. Step names are unchanged (`test_ai_after_pool.py::test_workflow_stage_order_pool_before_ai`
    matches on them).
  - **Operator note:** do not set `AI_ENRICHMENT=on` or trial AI until S9 is merged, or an AI
    failure would still be swallowed by `continue-on-error`.
- **Business Acceptance Criteria covered:** BAC-6, BAC-13, BAC-14, BAC-15, BAC-16
- **Complexity:** M
- **Value:** enabler → S9, S12: Copilot is reachable from the daily run with AI off by default and a per-run trial switch (BAC-14–16).
- **INVEST:** I✓ (blocked-by S1, S6) V(enabler→S9) E✓ S:M T✓ (R1)
- **Revised (R1):** pinned the S1 values (CLI `1.0.109`, Node 20, `AI_MODEL=gpt-6-luna`); the pinned-CLI
  test also asserts the model.
- **Dependencies:** Story 6 (no stage may still need `models: read`/`openai`), Story 1 (versions)
- **Independently deployable:** Yes. With the variable unset, AI stays off, and all stages already run
  disabled.
- **Docs:**
  - `docs/infrastructure.md`: the GitHub Models rows (`:27`, `:44`) become GitHub Copilot via Copilot
    CLI. The env table gains `AI_ENRICHMENT` (repository variable, default off), `AI_MODEL`,
    `AI_MAX_ATTEMPTS`, `AI_FORCE_THIN` and the optional `COPILOT_GITHUB_TOKEN` secret, and the
    `copilot-requests: write` permission.
  - `docs/overview.md:20`: the tech-stack row becomes Copilot CLI instead of OpenAI SDK → GitHub
    Models.
  - `docs/INDEX.md:6`: the external-interfaces list says GitHub Copilot.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `dach-exec-job-alerts.yml`, new `test_workflow_ai_steps.py`.
- **Test names:**
  - `test_workflow_grants_copilot_requests_and_drops_models_read` (CT / Functional) → BAC-14.
    *Mechanism: text-assert, precedent `test_workflow_pool_step.py`.*
  - `test_workflow_installs_pinned_copilot_cli_and_not_openai` (CT / Functional) → BAC-14. *Also
    asserts `@github/copilot@1.0.109` and `AI_MODEL: gpt-6-luna`.*
  - `test_ai_switch_defaults_off_from_repo_variable` (CT / Functional) → BAC-15
  - `test_dispatch_input_enables_ai_for_one_run` (CT / Functional) → BAC-16
  - `test_mcp_noop_steps_removed_single_suggestion_path` (CT / Functional) → BAC-13
  - `test_workflow_triggers_remain_schedule_and_dispatch_only` (CT / Non-Functional) → BAC-6. *Protects
    the Copilot token from fork-PR triggers.*

### Story 9: Fail loud on AI failure + alert guidance

- **Slug:** `ai-steps-fail-loud-and-alert`
- **Description:**
  - **Main workflow:** remove `continue-on-error: true` from **AI pre-rank enrichment**, **AI source
    suggestions** and **AI enrichment**, so a stage that raises after the shared retry policy fails
    the run. The digest step already has no `if: always()`, so no digest ships.
    - **Kept:** `continue-on-error` on "Scrape extra sources (second pass)", because it is a scrape
      and parsers never raise.
    - **Comments:** update the step comments ("optional … deterministic ranking remains fallback")
      to "AI is off unless `AI_ENRICHMENT=on`; when on, failures fail the run (ADR-0002)".
  - **`dach-exec-job-alerts-failure-notify.yml`:** replace the stale "Copilot/CAPI 429" sentence with
    current guidance. If an AI stage failed, read its error in the run log:
    - allowance exhausted → wait for the monthly reset, or set `AI_ENRICHMENT=off`;
    - access error → check the `copilot-requests` permission or `COPILOT_GITHUB_TOKEN`;
    - persistent unclassified failure → check Copilot usage and billing (the CLI may not identify an
      exhausted allowance), or set `AI_ENRICHMENT=off`.
- **Business Acceptance Criteria covered:** BAC-3, BAC-7, BAC-8, BAC-13
- **Complexity:** S
- **Value:** business: an unrecovered AI failure alerts the owner instead of shipping a silently degraded digest (BAC-3, BAC-8).
- **INVEST:** I✓ (blocked-by S8, same files) V(business) E✓ S:S T✓ (R1)
- **Revised (R1):** the alert guidance adds the unclassified-failure case (BAC-10 [revised]).
  *R2: S9 merged in #217 without that line; it is delivered by the Story 14 rework instead.*
- **Dependencies:** Story 8 (same workflow file and test file)
- **Independently deployable:** Yes. With AI off (default), the AI steps exit 0, so nothing new can
  fail.
- **Docs:** this is the PR that breaks the "AI stages are optional / non-blocking" invariant, so it
  reconciles it everywhere:
  - `docs/architecture.md:10-13` and `:75`;
  - `docs/overview.md:9` ("never block it");
  - `docs/scenarios.md` Scenario 1, steps 3/6 "(opt)" and the error-handling row `:44`, which
    becomes: AI on and failing after retries → run fails, alert issue (high); AI off → digest says
    disabled (low);
  - `.github/copilot-instructions.md` ("They are non-blocking");
  - ADR-0002 `:73` follow-up: the AI stages are now aligned.
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): `dach-exec-job-alerts.yml`, `dach-exec-job-alerts-failure-notify.yml`,
  `test_workflow_ai_steps.py`.
- **Test names:**
  - `test_ai_steps_have_no_continue_on_error` (CT / Functional) → BAC-3
  - `test_digest_step_has_no_always_condition` (CT / Functional) → BAC-3
  - `test_all_ai_steps_share_identical_failure_handling` (CT / Functional) → BAC-7
  - `test_scrape_extra_keeps_continue_on_error` (CT / Functional) → BAC-13
  - `test_failure_notify_links_run_and_gives_ai_guidance` (CT / Functional) → BAC-8
  - `test_failure_notify_has_no_retired_capi_wording` (CT / Functional) → BAC-8

### Story 10: Retire the GitHub Models client

- **Slug:** `retire-github-models`
- **Description:**
  - **Delete** `.github/scripts/github_models.py` (the retired `models.inference.ai.azure.com`
    client) and its test `.github/tests/test_github_models.py`. That test asserts the old
    error-swallowing contract.
  - **Add** `.github/tests/test_no_retired_ai_provider.py`. It scans `.github/scripts/**/*.py` and
    `.github/workflows/*` and asserts that none references `github_models`,
    `models.inference.ai.azure.com`, `models.github.ai` or `permissions: models`.
  - **Scan scope:** the repository-root local tool `discover_sources_mcp.py` is outside this scan
    until S11 deletes it.

  After S6, no stage imports `github_models`, so the deletion is safe.
- **Business Acceptance Criteria covered:** BAC-14
- **Complexity:** S
- **Value:** business: no code path can call the retired provider again, so AI cannot silently regress to the dead endpoint (BAC-14); enabler → S12.
- **INVEST:** I✓ (blocked-by S9, shared docs) V(business) E✓ S:S T✓ (R1)
- **Dependencies:** Story 9. Both reconcile `docs/architecture.md`, `.github/copilot-instructions.md`
  and ADR-0002, so they must be sequenced. Story 6 (no importers) and Story 8 (no `models: read`) are
  transitively required.
- **Independently deployable:** Yes. The module is dead code by then.
- **Docs:** remove every remaining `github_models` / GitHub Models reference, and point to
  `copilot_client`:
  - `docs/architecture.md` (any residual mention);
  - `docs/building-blocks.md:133`;
  - `docs/overview.md:69`;
  - `docs/patterns.md:12`, `:24`, `:66`;
  - `docs/INDEX.md:25`;
  - `.github/copilot-instructions.md:17` ("use GitHub Models via github_models.py");
  - ADR-0002 `:11` (GitHub Models example).
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): deleted `github_models.py`, deleted `test_github_models.py`, new
  `test_no_retired_ai_provider.py`. Roughly 120 deleted lines plus about 60 added lines, within 200.
- **Test names:**
  - `test_retired_endpoint_absent_from_all_repository_code` (CT / Functional) → BAC-14. *As built
    (R2): one test asserts `github_models.py` is gone and scans tracked `*.py` and workflow files for
    retired references (`git ls-files`); it replaces the two planned tests
    `test_github_models_module_removed` and `test_no_pipeline_script_or_workflow_references_retired_endpoint`.*

### Story 11: Delete the unused local discovery tool

- **Slug:** `delete-discover-sources-tool`
- **Description:** Delete the repository-root local tool `discover_sources_mcp.py`, per the user
  decision of 2026-11-12, plan-prd ("delete it if not in use by the action").
  - **Why it can go:** it calls the retired `models.inference.ai.azure.com` endpoint (`:34`). No
    workflow references it (confirmed by `git grep`); only docs do.
  - **Scan widening:** extend `test_no_retired_ai_provider.py` to scan every tracked `*.py` in the
    repository, removing the S10 exclusion.
- **Business Acceptance Criteria covered:** BAC-14
- **Complexity:** S
- **Value:** business: removes the last caller of the retired endpoint (BAC-14).
- **INVEST:** I✓ (blocked-by S10, same test file) V(business) E✓ S:S (accepted 216-line whole-file-deletion exception, see Sequencing Strategy) T✓ (R1)
- **Dependencies:** Story 10 (same test file)
- **Independently deployable:** Yes. Local tooling only; not part of any workflow.
- **Size exception (flag for reviewer):** the PR is a **single whole-file deletion of 216 lines**,
  plus about 20 lines of doc and test edits. It is over the 200-line limit only through the pure
  deletion, which cannot meaningfully be split. Reviewer acceptance is needed; see the Sequencing
  Strategy.
- **Docs:** remove or replace references in:
  - `DACH_TIER2_QUICKSTART.md` (`:24`, `:34`, `:70`, `:203`, `:216`);
  - `TIER2_IMPROVEMENTS.md:167`;
  - `docs/building-blocks.md:142`;
  - `docs/overview.md:70`;
  - `.github/copilot-instructions.md` (the AI-stage sentence, if it still lists the tool).
- **Code/test files** (the docs under **Docs** are reconciled in the same PR and do not count toward
  the 3-file limit): deleted `discover_sources_mcp.py`; modified (not deleted) `test_no_retired_ai_provider.py`.
- **Test names:**
  - `test_retired_endpoint_absent_from_all_repository_code` (CT / Functional) → BAC-14

### Story 12: Prove the Copilot path and switch AI on (operator acceptance)

- **Slug:** `ai-switch-on-proof`
- **Description:** This is the operator acceptance story; no code change. Once S1–S10 are merged
  (S7 included), the operator follows the PRD's proof checklist. The evidence goes to
  `.sdlc/tasks/ai-switch-on-proof/evidence.md`.
  1. **Proof runs:** start **3 consecutive manual runs** with `ai_enabled=true`. Each must end green,
     with "AI pre-rank cleanup: ✅ Yes" (or "✅ ran, no changes needed") in its digest and the AI
     source columns present. Each run's log confirms the model actually used was `gpt-6-luna` (S1
     probed it only via `auto`).
  2. **Suggestions:** at least one run also uses `force_thin_suggestions=true` and gets a valid
     suggestion answer (suggestions, or a valid "none"). This is the first live test of the
     suggestion prompt; S1 never probed it.
  3. **Cost:** record the Copilot requests or credits each run used, project the monthly
     consumption, and compare it with the plan allowance.
  4. **Logs:** confirm no credential value appears in any log.
  5. **Switch on:** set the repository variable `AI_ENRICHMENT=on`.
  6. **Confirm:** check that the next scheduled run makes AI requests.

  Before step 5, confirm that scheduled runs between the trials stayed disabled.
- **Business Acceptance Criteria covered:** BAC-1, BAC-4, BAC-6, BAC-12, BAC-13, BAC-15, BAC-16
- **Complexity:** S
- **Value:** user: AI enrichment is switched on with proven reliability and known cost (BAC-1, BAC-15).
- **INVEST:** I✓ (blocked-by S7, S9, S10 + external go-live gates) V(user) E✓ S:S T✓ (manual UAT) (R1)
- **Revised (R1):** proof runs must confirm the explicit `gpt-6-luna` model and exercise the never-probed
  suggestion prompt; the Copilot-terms check joins the go-live gates.
- **Dependencies:** Story 7 (truthful header), Story 9 (fail-loud), Story 10 (retired client gone).
  The External Action Items for Copilot entitlement, allowance and Copilot terms must also be done.
- **Independently deployable:** N/A. It is an operator procedure; reversible by unsetting the
  variable.
- **Docs:** none. The evidence is in the task trail.
- **Test names:** these are manual UAT cases, run as `workflow_dispatch` runs. The suite has no
  automated precedent: they are executed by the operator, not by pytest.
  - `uat_disabled_scheduled_run_publishes_digest_marked_disabled` (UAT / Acceptance) → BAC-4
  - `uat_manual_run_with_ai_enabled_applies_pre_rank_updates` (UAT / Acceptance) → BAC-1
  - `uat_digest_shows_ai_source_columns_after_success` (UAT / Acceptance) → BAC-12
  - `uat_forced_thin_run_returns_valid_suggestion_answer` (UAT / Acceptance) → BAC-13
  - `uat_manual_trial_leaves_scheduled_runs_disabled` (UAT / Acceptance) → BAC-16
  - `uat_three_consecutive_manual_runs_then_switch_on_makes_ai_requests` (UAT / Acceptance) → BAC-15
  - `uat_proof_run_logs_contain_no_credential` (UAT / Non-Functional) → BAC-6

### Story 13: End-to-end acceptance of digest and failure issues (rejected)

> **Rejected in R3 (2026-12-03, owner decision).** Not built: no isolated test repository will be
> provisioned. Its BACs remain covered by component tests and the S12 UAT runs (see Revision Log R3).
> The original story text is kept below for traceability.

- **Slug:** `e2e-issue-acceptance`
- **Target PRD:** [ai-enrichment-reliability](./prd.md), specifically the end-user issue behavior in
  BAC-1, BAC-3, BAC-4, BAC-8 and BAC-12.
- **Description:** Add a dispatch-only end-to-end harness for the GitHub-issue behavior promised by
  the AI-enrichment reliability PRD. It exercises the real stage/workflow and issue-publication
  paths against deterministic fixtures, then queries GitHub to verify the issues that were actually
  created.
  - Run the harness only in a dedicated, non-production GitHub test repository. Never create,
    close, or otherwise mutate test issues in `EnnioTorre/dach-exec-job-alerts`.
  - Use synthetic job data and a deterministic fake Copilot CLI response/failure. Do not scrape live
    sources or spend Copilot credits in E2E.
  - The test harness workflow in the dedicated repository must use the workflow name listened to by
    the production `workflow_run` notifier. Keep the notifier workflow there synchronized with the
    production version and fail the E2E run if they differ.
  - The test must validate real GitHub issue creation, not only rendered text or a mocked
    `gh issue create`.
  - Tag each test issue with a unique run identifier; close test issues after verification. Never
    delete issues or alter production repository settings.
- **Scenarios and acceptance:**
  1. **AI enabled, successful pipeline (BAC-1, BAC-12):** exactly one digest issue is created for
     the E2E run; its body contains `AI pre-rank cleanup: Yes`, the AI Quality and Recommendation
     columns, and the expected fixture data. No failure issue is created.
  2. **AI disabled (BAC-4):** the run is green, makes no AI calls, creates one digest issue stating
     `AI enrichment: disabled`, and omits the AI source columns.
  3. **Persistent AI-stage failure (BAC-3, BAC-8):** the workflow fails after the configured retry
     budget; no digest issue is created for that run; exactly one failure issue is created with the
     failed run URL and current AI recovery guidance.
- **Business Acceptance Criteria covered:** BAC-1, BAC-3, BAC-4, BAC-8, BAC-12
- **Complexity:** M
- **Value:** business: proves the reader-visible digest and alert issues end to end without touching production issues (BAC-1, BAC-3, BAC-4, BAC-8, BAC-12).
- **INVEST:** I✓ (blocked-by S7, S9 + isolated test repo) V(business) E✓ S:M (split into short-lived PRs if needed) T✓ (R1)
- **Revised (R1):** ITPF Level corrected from `E2E` (not an ITPF level) to `SIT`: the tests integrate the
  workflow, the notifier and real GitHub issues in a dedicated test repository.
- **Dependencies:** Stories 7 and 9. Requires an owner-provisioned isolated test repository with
  Actions enabled and a least-privilege credential that can create/read/close issues there. The
  credential exists only in the isolated test repository and has no production repository access.
  It does not depend on S12 switching production AI on.
- **Independently deployable:** Yes. Dispatch-only; runs only against synthetic fixtures in the
  dedicated test repository and cannot affect production issues or variables.
- **Files/size:** split implementation into short-lived PRs if needed; every code/test PR must stay
  within ≤200 changed lines and ≤3 code/test files. Test-repository setup and evidence belong in the
  `.sdlc/` task trail and do not justify adding production issue side effects.
- **Test names:**
  - `e2e_enabled_run_publishes_digest_issue_with_ai_markers` (SIT / Acceptance) → BAC-1, BAC-12
  - `e2e_disabled_run_publishes_digest_issue_without_ai_calls` (SIT / Acceptance) → BAC-4
  - `e2e_persistent_ai_failure_creates_alert_without_digest` (SIT / Acceptance) → BAC-3, BAC-8

### Story 14: Unclassified AI failures are never reported as exhausted allowance (rework)

- **Slug:** `ai-unclassified-failure-guidance`
- **Type:** rework
- **Reworks:** `copilot-client-retry-policy` (S3), `ai-steps-fail-loud-and-alert` (S9)
- **Added in:** R2
- **Description:** R1 added BAC-10 [revised] behaviour to S3 and S9 after both had merged, so it lands
  here instead of reopening completed work.
  - **Retry path test:** pin the as-built behaviour: an unrecognised Copilot CLI failure is retried
    `AI_MAX_ATTEMPTS` times and ends in `AIUnavailable` with no "allowance"/"exhausted" wording in the
    error or the retry log. No production Python change.
  - **Alert guidance:** `dach-exec-job-alerts-failure-notify.yml` gains one line: if the AI error is
    unclassified and persists, check Copilot usage and billing (the CLI may not report an exhausted
    allowance), or set `AI_ENRICHMENT=off`.
- **Business Acceptance Criteria covered:** BAC-8, BAC-10
- **Complexity:** S
- **Value:** business: an owner facing a persistent unexplained AI failure gets a concrete next step,
  and the run never claims an exhaustion nobody confirmed (BAC-8, BAC-10 [revised]).
- **INVEST:** I✓ (S3, S9 merged) V(business) E✓ S:S T✓ (R2)
- **Dependencies:** Story 3, Story 9 (both complete)
- **Independently deployable:** Yes. Test plus one guidance line in a human-read issue body.
- **Docs:** none; the guidance lives in the notifier itself.
- **Code/test files:** `test_copilot_client.py`, `test_workflow_ai_steps.py`,
  `dach-exec-job-alerts-failure-notify.yml` (about 25 lines). Spec:
  [`.sdlc/tasks/ai-unclassified-failure-guidance/spec.md`](../../tasks/ai-unclassified-failure-guidance/spec.md).
- **Test names:**
  - `test_unidentified_failure_retried_then_fails_without_exhaustion_wording` (CT / Functional) → BAC-10
  - `test_failure_notify_guides_unclassified_ai_failure` (CT / Functional) → BAC-8, BAC-10

## Test Plan

| Story | Test Name | Business Acceptance Criterion | ITPF Level / Type | What it verifies | Risk mitigated |
|-------|-----------|-------------------------------|-------------------|------------------|----------------|
| 1 | `test_copilot_probe_workflow_is_dispatch_only` *(not built: spike, PR #167 closed)* | BAC-6 | CT / Non-Functional | The probe workflow triggers only on `workflow_dispatch`. | A fork PR or push trigger runs Copilot with the repo token, which leaks credits or credentials. |
| 1 | `test_copilot_probe_grants_only_contents_read_and_copilot_requests` *(not built: spike, PR #167 closed)* | BAC-6 | CT / Non-Functional | The probe has only `contents: read` + `copilot-requests: write`, a pinned CLI, no tool grants and no `set -x`. | A probe run echoes a token into public logs or lets an unpinned CLI run with broad rights. |
| 2 | `test_ai_disabled_by_default_when_switch_unset` | BAC-15 | CT / Functional | `ai_enabled()` is False when `AI_ENRICHMENT` is unset or empty. | AI runs, and fails runs, before the operator has proven the Copilot path. |
| 2 | `test_ai_enabled_only_for_explicit_on_values` | BAC-15 | CT / Functional | Only on/true/1/yes enable AI; any other value is off. | A typo such as `AI_ENRICHMENT=0n` silently enables paid, failure-prone AI calls. |
| 2 | `test_request_invokes_copilot_cli_not_models_endpoint` | BAC-14 | CT / Functional | The executed argv starts with `copilot -p` and contains no Models URL. | Requests keep going to the retired provider, so AI never runs. |
| 2 | `test_copilot_argv_grants_no_tools` | BAC-14 | CT / Non-Functional | The argv has no `--allow-tool` or `--allow-all-tools`, and has `--disable-builtin-mcps`, `--no-custom-instructions`, `--output-format json` and `--model gpt-6-luna` when `AI_MODEL` is unset. | Scraped job-ad text steers the agent into running shell or writing files on the runner. |
| 2 | `test_auth_failure_classified_as_config_error` | BAC-6 | CT / Functional | The recorded auth-failure output maps to `AIConfigError`. | Missing Copilot access is retried as if transient, which delays the run and hides the real cause. |
| 2 | `test_error_message_never_contains_token_value` | BAC-6 | CT / Non-Functional | A sentinel token value never appears in raised messages or logs. | A Copilot credential is published in the public Actions log. |
| 2 | `test_allowance_exhausted_classified_distinctly` | BAC-10 | CT / Functional | Output matching a (synthetic, labelled) allowance-exhausted pattern in the signal table maps to `AIAllowanceExhausted`. | An exhausted allowance looks like a transient error and burns retries and run time. |
| 2 | `test_rate_limit_classified_with_wait_hint` | BAC-9 | CT / Functional | Output matching a (synthetic, labelled) rate-limit pattern in the signal table maps to `AIRateLimited` carrying the wait hint. | Rate-limited calls are retried immediately and lengthen the throttling. |
| 2 | `test_empty_or_prose_output_classified_unreadable` | BAC-11 | CT / Functional | Empty or prose-only output maps to `AIUnreadableResponse`. | Garbage output is parsed as an answer and silently corrupts job fields. |
| 2 | `test_unrecognised_failure_classified_transient` | BAC-10 | CT / Functional | A non-zero exit whose output matches no signal-table entry maps to `AITransientError`, never `AIAllowanceExhausted`. | An unrecognised failure is misreported as exhausted allowance, so the owner waits for a reset that fixes nothing. |
| 2 | `test_timeout_classified_transient_using_own_knob` | BAC-2 | CT / Functional | A call exceeding the per-call timeout maps to `AITransientError`. | A hung CLI blocks the daily run until the job timeout instead of being retried. |
| 3 | `test_transient_failure_retried_then_succeeds` | BAC-2 | CT / Functional | A transient error followed by success returns the result within the budget. | One network blip fails the whole daily run. |
| 3 | `test_each_retry_logged_with_stage_and_cause` | BAC-2 | CT / Functional | Each retry logs the stage, attempt number and cause. | The maintainer cannot see that AI is degrading before it fails. |
| 3 | `test_exhausted_retries_raise_ai_unavailable_naming_stage` | BAC-3 | CT / Functional | After `AI_MAX_ATTEMPTS` failures, `AIUnavailable` names the stage and cause. | A persistent outage is swallowed again and the digest silently lacks AI. |
| 3 | `test_config_error_not_retried` | BAC-6 | CT / Functional | `AIConfigError` is raised after exactly one attempt. | Access errors trigger a retry storm and slow the failure. |
| 3 | `test_allowance_exhausted_not_retried` | BAC-10 | CT / Functional | `AIAllowanceExhausted` is raised after exactly one attempt. | Retries waste time, and possibly credits, on a hard allowance stop. |
| 3 | `test_rate_limit_wait_hint_honoured_and_counted` | BAC-9 | CT / Functional | The sleep before the next attempt is ≥ the hint, and the attempt counts toward the budget. | Ignoring wait hints escalates throttling or blocks the account. |
| 3 | `test_unreadable_answer_retried_then_fails` | BAC-11 | CT / Functional | A raising `parse` is retried; all-unreadable ends in `AIUnavailable`. | An unreadable answer is treated as 'no change' and AI corrections are silently lost. |
| 3 | `test_attempt_budget_read_from_own_env_knob` | BAC-7 | CT / Functional | The attempt budget comes from `AI_MAX_ATTEMPTS`, shared by all stages. | Stages drift into different retry behaviour, or reuse another resource's knob. |
| 3 | `test_successful_empty_result_returned_without_retry` | BAC-5 | CT / Functional | A valid empty result is returned after one attempt. | A legitimate 'no change' is retried and then fails the run as an outage. |
| 4 | `test_pre_rank_disabled_makes_no_request_and_marks_state` | BAC-4 | CT / Functional | When disabled, no client call is made and the output has `ai_pre_rank_state: disabled`. | Disabled AI still spends credits or fails runs. |
| 4 | `test_pre_rank_applies_updates_and_reports_count` | BAC-1 | CT / Functional | Valid updates are merged and `ai_pre_rank_updates` equals the count. | AI corrections are lost and the digest wrongly claims enrichment. |
| 4 | `test_pre_rank_valid_empty_updates_is_processed_not_failure` | BAC-5 | CT / Functional | `{"updates": []}` yields state `no_changes`, exit 0. | A healthy 'nothing to fix' day fails the run. |
| 4 | `test_pre_rank_failure_raises_without_writing_output` | BAC-3 | CT / Functional | On `AIUnavailable` the stage raises and `jobs_raw_ai.json` does not exist. | The ranker consumes a partial AI file and publishes half-enriched data. |
| 4 | `test_pre_rank_unparsable_batch_is_rejected_by_parser` | BAC-11 | CT / Functional | `_parse_updates` raises on non-JSON/non-list output. | Malformed output is merged into job rows. |
| 5 | `test_enrich_disabled_makes_no_request_and_writes_passthrough` | BAC-4 | CT / Functional | When disabled, no client call is made and the enriched file has `ai_enriched: false`. | The digest step finds no input or claims AI ran. |
| 5 | `test_enrich_success_writes_source_analysis` | BAC-12 | CT / Functional | A success writes `ai_enrichment.source_analysis` and `ai_enriched: true`. | The source-quality columns never reach the reader. |
| 5 | `test_enrich_failure_raises_without_writing_enriched_file` | BAC-3 | CT / Functional | On failure the stage raises and the enriched file is not written. | A digest without AI is presented as enriched. |
| 5 | `test_enrich_rejects_malformed_response_shape` | BAC-11 | CT / Functional | A JSON object without a `source_analysis` list raises in `_parse_enrichment`. | A wrong-shaped answer renders empty or broken AI columns. |
| 6 | `test_suggest_skipped_without_request_when_results_sufficient` | BAC-13 | CT / Functional | With ≥8 listings and ≥2 sources: no client call, exit 0, no file. | Credits are spent on suggestions on every normal day. |
| 6 | `test_suggest_valid_empty_suggestions_exits_zero_without_file` | BAC-13 | CT / Functional | A valid empty suggestions answer exits 0 and writes no file. | A legitimate 'no suggestions' fails the run under fail-loud. |
| 6 | `test_suggest_valid_suggestions_written` | BAC-13 | CT / Functional | Returned suggestions are written to `extra_sources.json`. | The second scrape pass never receives the suggested sources. |
| 6 | `test_suggest_force_thin_knob_triggers_request` | BAC-16 | CT / Functional | `AI_FORCE_THIN=true` calls the client even with sufficient results. | The suggestion path can never be proven before switching AI on. |
| 6 | `test_suggest_disabled_makes_no_request` | BAC-4 | CT / Functional | When disabled, the thin path makes no client call and exits 0. | Disabled AI still fails thin days. |
| 6 | `test_suggest_wrong_shaped_answer_treated_unreadable` | BAC-11 | CT / Functional | An object without `new_sources`/`source_improvements` lists raises in `_parse_suggestions`. | A malformed answer writes a broken `extra_sources.json` and the second pass scrapes garbage URLs. |
| 6 | `test_suggest_ai_failure_propagates` | BAC-3 | CT / Functional | An AI failure on the thin path ends the stage non-zero. | A thin day silently skips suggestions with no alert. |
| 7 | `test_header_shows_disabled_when_ai_switch_off` | BAC-4 | CT / Functional | The switch off renders 'AI enrichment: disabled'. | The reader believes AI-cleaned data when AI is off. |
| 7 | `test_header_shows_yes_when_pre_rank_applied` | BAC-1 | CT / Functional | On and `ai_pre_rank_enriched` true renders '✅ Yes'. | Real AI work is not visible to the reader. |
| 7 | `test_header_shows_no_changes_when_ai_ran_without_updates` | BAC-5 | CT / Functional | On and not enriched renders '✅ ran, no changes needed'. | A healthy no-change run looks like an AI failure. |
| 7 | `test_ai_source_columns_absent_when_ai_disabled` | BAC-12 | CT / Functional | Without `ai_enrichment`, the source table has no AI columns. | Stale or placeholder AI columns appear on disabled days. |
| 8 | `test_workflow_grants_copilot_requests_and_drops_models_read` | BAC-14 | CT / Functional | The workflow has `copilot-requests: write` and no `models: read`. | AI calls fail on missing permission, or the retired permission lingers. |
| 8 | `test_workflow_installs_pinned_copilot_cli_and_not_openai` | BAC-14 | CT / Functional | The CLI is installed as `@github/copilot@1.0.109`, `AI_MODEL` is `gpt-6-luna`, and `openai` is not installed. | An unpinned CLI changes behaviour or is compromised; dead dependencies linger. |
| 8 | `test_ai_switch_defaults_off_from_repo_variable` | BAC-15 | CT / Functional | `AI_ENRICHMENT` resolves from `vars.AI_ENRICHMENT`, falling back to `off`. | Scheduled runs enable AI before the proof. |
| 8 | `test_dispatch_input_enables_ai_for_one_run` | BAC-16 | CT / Functional | The `ai_enabled` dispatch input sets `AI_ENRICHMENT=on` for that run only. | The operator cannot trial AI without switching it on for every run. |
| 8 | `test_mcp_noop_steps_removed_single_suggestion_path` | BAC-13 | CT / Functional | The no-op MCP steps are gone and the suggestion step has no MCP `if:`. | Two suggestion paths diverge, or a dead step masks the real one. |
| 8 | `test_workflow_triggers_remain_schedule_and_dispatch_only` | BAC-6 | CT / Non-Functional | `on:` lists only `schedule` and `workflow_dispatch`. | Fork-PR triggers expose the Copilot token and credits. |
| 9 | `test_ai_steps_have_no_continue_on_error` | BAC-3 | CT / Functional | The three AI steps have no `continue-on-error`. | An AI outage is swallowed and a silently degraded digest ships. |
| 9 | `test_digest_step_has_no_always_condition` | BAC-3 | CT / Functional | The 'Create GitHub issue' step has no `if: always()`. | A digest is published after a failed AI stage. |
| 9 | `test_all_ai_steps_share_identical_failure_handling` | BAC-7 | CT / Functional | The three AI steps have the same error-handling keys and env. | Stages disagree on whether an AI failure stops the run. |
| 9 | `test_scrape_extra_keeps_continue_on_error` | BAC-13 | CT / Functional | 'Scrape extra sources' keeps `continue-on-error: true`. | One dead suggested source fails the whole run. |
| 9 | `test_failure_notify_links_run_and_gives_ai_guidance` | BAC-8 | CT / Functional | The issue body has the run URL and the AI guidance, including `AI_ENRICHMENT=off`. | The maintainer gets an alert with no actionable next step. |
| 9 | `test_failure_notify_has_no_retired_capi_wording` | BAC-8 | CT / Functional | The body no longer contains 'Copilot/CAPI 429'. | Stale guidance sends the maintainer down the wrong path. |
| 10 | `test_retired_endpoint_absent_from_all_repository_code` | BAC-14 | CT / Functional | `.github/scripts/github_models.py` does not exist, and no pipeline script or workflow mentions `github_models` / Models URLs / `permissions: models`. | Dead code is re-imported, or some path still calls a dead provider and fails or swallows silently. |
| 11 | `test_retired_endpoint_absent_from_all_repository_code` | BAC-14 | CT / Functional | No tracked `*.py` in the repo references the retired endpoint. | The local tool keeps failing and misleads maintainers who run it. |
| 12 | `uat_disabled_scheduled_run_publishes_digest_marked_disabled` | BAC-4 | UAT / Acceptance | A scheduled run with the variable unset publishes the digest, the header says 'disabled', and the run is green. | The default state breaks the daily digest. |
| 12 | `uat_manual_run_with_ai_enabled_applies_pre_rank_updates` | BAC-1 | UAT / Acceptance | A manual run with `ai_enabled=true` is green, the log shows >0 pre-rank updates, and the header shows '✅'. | AI is switched on without evidence that it works. |
| 12 | `uat_digest_shows_ai_source_columns_after_success` | BAC-12 | UAT / Acceptance | The proof-run digest shows the 'AI Quality' and 'Recommendation' columns. | The reader-facing AI value is never actually delivered. |
| 12 | `uat_forced_thin_run_returns_valid_suggestion_answer` | BAC-13 | UAT / Acceptance | A forced-thin manual run gets suggestions or a valid 'none' and ends green. | The suggestion path fails on the first genuinely thin day after switch-on. |
| 12 | `uat_manual_trial_leaves_scheduled_runs_disabled` | BAC-16 | UAT / Acceptance | A scheduled run after a trial still shows 'disabled'. | One trial silently enables AI for all runs. |
| 12 | `uat_three_consecutive_manual_runs_then_switch_on_makes_ai_requests` | BAC-15 | UAT / Acceptance | 3 consecutive green proof runs; after `AI_ENRICHMENT=on`, the next scheduled run makes AI requests. | AI is enabled on an unproven path, and daily runs start failing. |
| 12 | `uat_proof_run_logs_contain_no_credential` | BAC-6 | UAT / Non-Functional | A search of the proof-run logs finds no token value. | A credential is exposed in a public repository's logs. |
| 13 | ~~`e2e_enabled_run_publishes_digest_issue_with_ai_markers`~~ *(rejected R3)* | BAC-1, BAC-12 | SIT / Acceptance | Runs the fixture-backed AI-enabled path and verifies the real test-repository digest issue body and absence of an alert issue. | Unit-level output checks pass while the published digest omits promised AI state or columns. |
| 13 | ~~`e2e_disabled_run_publishes_digest_issue_without_ai_calls`~~ *(rejected R3)* | BAC-4 | SIT / Acceptance | Runs the disabled path and verifies a real digest issue says disabled, omits AI columns, and no Copilot stub was invoked. | The operator-disabled mode publishes a misleading digest or still calls AI. |
| 13 | ~~`e2e_persistent_ai_failure_creates_alert_without_digest`~~ *(rejected R3)* | BAC-3, BAC-8 | SIT / Acceptance | Forces a bounded persistent AI failure, then verifies run failure, no digest issue, and one linked failure issue in the test repository. | Workflow orchestration or workflow_run notification breaks despite passing unit tests. |
| 14 | `test_unidentified_failure_retried_then_fails_without_exhaustion_wording` | BAC-10 | CT / Functional | An unclassified failure is retried up to `AI_MAX_ATTEMPTS`; the final `AIUnavailable` names the stage and last cause and does not say "allowance exhausted". | A transient outage fails fast as "allowance exhausted", or the log claims an exhaustion nobody confirmed. |
| 14 | `test_failure_notify_guides_unclassified_ai_failure` | BAC-8, BAC-10 | CT / Functional | The failure issue tells the owner to check Copilot usage and billing when an AI error is unclassified and persists. | An exhausted allowance the CLI does not name leaves the owner with no next step and a daily red run. |

## BAC Coverage Matrix

| BAC | Stories | Tests | Covered? |
|-----|---------|-------|----------|
| BAC-1 | Story 4, Story 7, Story 12 | `test_pre_rank_applies_updates_and_reports_count`, `test_header_shows_yes_when_pre_rank_applied`, `uat_manual_run_with_ai_enabled_applies_pre_rank_updates` | ✓ |
| BAC-2 | Story 2, Story 3 | `test_timeout_classified_transient_using_own_knob`, `test_transient_failure_retried_then_succeeds`, `test_each_retry_logged_with_stage_and_cause` | ✓ |
| BAC-3 | Story 3, Story 4, Story 5, Story 6, Story 9 | `test_exhausted_retries_raise_ai_unavailable_naming_stage`, `test_pre_rank_failure_raises_without_writing_output`, `test_enrich_failure_raises_without_writing_enriched_file`, `test_suggest_ai_failure_propagates`, `test_ai_steps_have_no_continue_on_error`, `test_digest_step_has_no_always_condition` | ✓ |
| BAC-4 | Story 4, Story 5, Story 6, Story 7, Story 12 | `test_pre_rank_disabled_makes_no_request_and_marks_state`, `test_enrich_disabled_makes_no_request_and_writes_passthrough`, `test_suggest_disabled_makes_no_request`, `test_header_shows_disabled_when_ai_switch_off`, `uat_disabled_scheduled_run_publishes_digest_marked_disabled` | ✓ |
| BAC-5 | Story 3, Story 4, Story 7 | `test_successful_empty_result_returned_without_retry`, `test_pre_rank_valid_empty_updates_is_processed_not_failure`, `test_header_shows_no_changes_when_ai_ran_without_updates` | ✓ |
| BAC-6 | Story 2, Story 3, Story 8, Story 12 | `test_auth_failure_classified_as_config_error`, `test_error_message_never_contains_token_value`, `test_config_error_not_retried`, `test_workflow_triggers_remain_schedule_and_dispatch_only`, `uat_proof_run_logs_contain_no_credential` | ✓ |
| BAC-7 | Story 3, Story 9 | `test_attempt_budget_read_from_own_env_knob`, `test_all_ai_steps_share_identical_failure_handling` | ✓ |
| BAC-8 | Story 9, Story 14 | `test_failure_notify_links_run_and_gives_ai_guidance`, `test_failure_notify_has_no_retired_capi_wording`, `test_failure_notify_guides_unclassified_ai_failure` | ✓ |
| BAC-9 | Story 2, Story 3 | `test_rate_limit_classified_with_wait_hint`, `test_rate_limit_wait_hint_honoured_and_counted` | ✓ |
| BAC-10 [revised] | Story 2, Story 3, Story 14 | `test_allowance_exhausted_classified_distinctly`, `test_unrecognised_failure_classified_transient`, `test_allowance_exhausted_not_retried`, `test_unidentified_failure_retried_then_fails_without_exhaustion_wording`, `test_failure_notify_guides_unclassified_ai_failure` | ✓ |
| BAC-11 | Story 2, Story 3, Story 4, Story 5, Story 6 | `test_empty_or_prose_output_classified_unreadable`, `test_unreadable_answer_retried_then_fails`, `test_pre_rank_unparsable_batch_is_rejected_by_parser`, `test_enrich_rejects_malformed_response_shape`, `test_suggest_wrong_shaped_answer_treated_unreadable` | ✓ |
| BAC-12 | Story 5, Story 7, Story 12 | `test_enrich_success_writes_source_analysis`, `test_ai_source_columns_absent_when_ai_disabled`, `uat_digest_shows_ai_source_columns_after_success` | ✓ |
| BAC-13 | Story 6, Story 8, Story 9, Story 12 | `test_suggest_skipped_without_request_when_results_sufficient`, `test_suggest_valid_empty_suggestions_exits_zero_without_file`, `test_suggest_valid_suggestions_written`, `test_mcp_noop_steps_removed_single_suggestion_path`, `test_scrape_extra_keeps_continue_on_error`, `uat_forced_thin_run_returns_valid_suggestion_answer` | ✓ |
| BAC-14 | Story 2, Story 8, Story 10, Story 11 | `test_request_invokes_copilot_cli_not_models_endpoint`, `test_copilot_argv_grants_no_tools`, `test_workflow_grants_copilot_requests_and_drops_models_read`, `test_workflow_installs_pinned_copilot_cli_and_not_openai`, `test_retired_endpoint_absent_from_all_repository_code` | ✓ |
| BAC-15 | Story 2, Story 8, Story 12 | `test_ai_disabled_by_default_when_switch_unset`, `test_ai_enabled_only_for_explicit_on_values`, `test_ai_switch_defaults_off_from_repo_variable`, `uat_three_consecutive_manual_runs_then_switch_on_makes_ai_requests` | ✓ |
| BAC-16 | Story 6, Story 8, Story 12 | `test_suggest_force_thin_knob_triggers_request`, `test_dispatch_input_enables_ai_for_one_run`, `uat_manual_trial_leaves_scheduled_runs_disabled` | ✓ |

## Sequencing Strategy

**Order.** S1 (spike), then **S2→S3** (client), then **S4→S5→S6** (stage migration, one stage per
PR), then **S8→S9** (workflow), then **S10→S11** (retirement). S12 is operator acceptance. S7 runs
in parallel with S3–S6 once S2 has merged. S11 runs in parallel with S12. S13 was rejected in R3.
S14 (rework) followed S3 and S9.

**Critical path:** S1→S2→S3→S4→S5→S6→S8→S9→S10→S12, 10 stories, all S/M.

**Why it is safe to deploy every step (trunk-based, continuous deployment).**
- **Today:** every AI call already fails and is swallowed, so the digest already carries no AI
  output. No step below removes working behaviour.
- **From S4 on:** each migrated stage defaults to **disabled** (`AI_ENRICHMENT` unset means off),
  makes no request, and writes the same pass-through output the failed calls produce today.
- **S7:** makes that state visible ("AI enrichment: disabled").
- **S8:** wires Copilot, but leaves the switch off and `continue-on-error` in place.
- **S9:** removes `continue-on-error`. That only matters once AI is on, because with AI off the
  stages exit 0.
- **S12:** only S12 turns AI on, after the proof runs, so the fail-loud policy starts with a proven
  path.
- **Rollback:** unset `AI_ENRICHMENT`.

**Operator guard (between S8 and S9).** Do not set `AI_ENRICHMENT=on`, and do not trial with
`ai_enabled=true`, until S9 is merged. Until then, a failing AI step is still swallowed by
`continue-on-error`. S7's header would then show "ran, no changes needed" for a failed pre-rank,
because ranked output carries only `ai_pre_rank_enriched`. After S9 that run would fail instead.

**File-overlap analysis (stories that share a file are sequenced).**

| File | Stories | Resolution |
|---|---|---|
| `.github/scripts/copilot_client.py`, `test_copilot_client.py` | S2, S3 | S2→S3 |
| `docs/architecture.md` | S4, S5, S6, S9, S10 | S4→S5→S6→(S8)→S9→S10 (chain) |
| `.github/workflows/dach-exec-job-alerts.yml`, `test_workflow_ai_steps.py` | S8, S9 | S8→S9 |
| `docs/overview.md` | S8, S9, S10, S11 | chain S8→S9→S10→S11 |
| `.github/copilot-instructions.md`, ADR-0002 | S3 (ADR), S9, S10, S11 | S3→…→S9→S10→S11 (chain) |
| `docs/building-blocks.md` | S2, S10, S11 | S2→…→S10→S11 |
| `docs/infrastructure.md`, `docs/INDEX.md` | S8 (both), S10 (INDEX) | S8→S9→S10 |
| `TIER2_IMPROVEMENTS.md` | S6, S11 | S6→…→S11 |
| `test_no_retired_ai_provider.py` | S10, S11 | S10→S11 |
| `create_issue.py`, `test_create_issue.py` | S7 only | parallel with S3–S6 (no shared file) |
| `ai_pre_rank_enrich.py`, `test_ai_pre_rank_enrich.py`, `test_ai_after_pool.py` | S4 only | — |

**PR size (team rule: ≤200 lines and ≤3 code/test files; docs do not count toward files).**
- **Within limits:** every story except S11 is one PR within both limits. Estimates: S2/S3 about
  150–200 lines each; S10 is about 120 deleted plus about 60 added lines.
- **S11 is the one flagged exception:** a single **216-line whole-file deletion**
  (`discover_sources_mcp.py`) plus about 20 lines of doc and test edits. It cannot be split
  meaningfully, so the reviewer must accept it explicitly. Under the rule's "split it" default,
  this is the only deviation, and it is recorded here rather than hidden.

**Stacked branches.** Each story is its own short-lived branch.
- Where a story depends on an unmerged predecessor (e.g. S5 on S4), stack the branch, then retarget
  it to `main` and rebase after the base merges (shared.md stacked-PR rule).
- Never merge a dependent PR into an already-merged base branch.

**Cross-cutting policy trace (shared.md).** The fail-loud policy is traced through every layer:
- the client raises after its retry budget (S3);
- each stage's `main()` raises before writing output (S4–S6);
- the workflow drops `continue-on-error` (S9);
- the digest step has no `if: always()` (S9 test).

The validation loop (`test_scraper_loop.py`) re-runs only scrape and rank, never the AI stages
(PRD, confirmed), so it cannot swallow an AI failure.

**Feature flag.** The operator switch is the repository variable `AI_ENRICHMENT` (default off), with a
per-run override through the `ai_enabled` dispatch input (S8). Proof criteria before switching on are
in S12.

## External Action Items

| Action | Repository | What to change | Owner/Team | Blocks Story |
|--------|-----------|----------------|------------|--------------|
| Confirm Copilot CLI is allowed for the account and the workflow token can bill Copilot requests (personal repo, owner's seat) | `EnnioTorre/dach-exec-job-alerts` (account settings) | Copilot settings: Copilot CLI enabled for the owner's plan; if the S1 probe shows the workflow-token path is refused, create a fine-grained PAT with "Copilot Requests" and store it as the Actions secret `COPILOT_GITHUB_TOKEN` | EnnioTorre | S8. **Workflow-token path confirmed by the S1 probe (2026-11-12); the PAT fallback is not needed today.** |
| Check the monthly allowance against the measured per-run cost; set an additional-usage budget if needed | GitHub account billing | Copilot plan / billing settings | EnnioTorre | S12 |
| Switch AI on after the proof runs | `EnnioTorre/dach-exec-job-alerts` | Repository variable `AI_ENRICHMENT=on` (leave unset until then) | EnnioTorre | S12 |
| ~~Provision an isolated repository for live issue-acceptance tests~~ **Withdrawn (R3): S13 rejected.** | GitHub account | Dedicated non-production repository with Actions enabled; configure only a least-privilege token for its issue read/write/close operations. Never grant the E2E workflow production issue-write access. | EnnioTorre | S13 |
| ~~Re-run the CIG compliance check for "GitHub Copilot" when cig-mcp is available, and record the verdict in the PRD~~ **Done (R1, 2026-12-03):** `check_compliance` returned `NO_COVERAGE`, recorded in the PRD Consistency Notes; not an approval for RBI use | — (governance) | — | EnnioTorre | none (governance record) |
| ~~Verify the account's Copilot terms permit unattended daily batch use~~ **Withdrawn (2026-12-29):** no scheduled-use restriction was established; not a closure blocker or a claim of free CLI AI usage | GitHub account | None | EnnioTorre | none |
