---
id: prd-ai-enrichment-reliability
status: closed
created: 2026-11-12
updated: 2026-12-29
phase: closeout
author: "EnnioTorre"
---

## Delivery closeout (2026-12-28)

The implementation backlog is closed: all accepted stories are delivered and
Story 13 remains rejected by owner decision. The [plan](plan.md) records the
merge and switch-on evidence. The presumed restriction on scheduled Copilot
use was not substantiated and is withdrawn as a closure blocker.
The [Actions billing documentation](https://docs.github.com/en/billing/concepts/product-billing/github-actions#how-use-of-github-actions-is-measured)
confirms free standard runners for public repositories; its AI-credit statement
concerns Copilot code review, not this pipeline's CLI enrichment calls.
This closeout does not claim that CLI AI usage is free or certify service terms.

# PRD: Working, Visible AI Enrichment (via GitHub Copilot)

## Problem / Opportunity

The pipeline has three AI stages:
- **AI pre-rank enrichment** (`ai_pre_rank_enrich.py`): corrects language, location, salary,
  relevance and URL quality before ranking. Its `ai_relevance = "reject"` verdict and its
  `ai_url_quality = search|listing` verdict are honoured by the role filter as hard rejects.
- **AI enrichment** (`ai_enrich.py`): re-ranks the top roles, writes a "why apply" line and rates
  each source. Only the source ratings reach the digest, as the "AI Quality" and "Recommendation"
  columns. The re-ranked list and "why apply" lines have not been rendered since 2026-07-03.
- **AI source suggestions** (`ai_suggest_sources.py`): proposes extra sources, but only when the
  first pass is thin (fewer than 8 listings or fewer than 2 ranked sources).

**The two AI stages that ran failed in every sampled run, and the runs still reported success.**
The suggestion stage was not triggered in those runs (results were not thin), but it uses the same
broken client.

Evidence (runs 42619629074 on 2026-11-09, 42816368185 on 11-10, 43014943353 on 11-11, and
[43088662099](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43088662099) on 11-11):

| Observation | Every sampled run |
|---|---|
| `AI pre-rank enrichment failed: Connection error.` | 6× (one per batch of 20 rows; 120-row cap) |
| `AI enrichment failed: Connection error.` | 1× |
| `AI pre-rank updates applied:` | 0 |
| AI source suggestions | not called ("Enough listings found … skipping AI source suggestions") |
| AI step result in the workflow | ✅ success (`continue-on-error: true`) |
| Digest | "AI pre-rank cleanup: ⚠️ No"; the AI source columns are silently absent |

Root cause, confirmed 2026-11-12:
1. **The provider is retired.**
   [GitHub docs](https://docs.github.com/en/github-models) state that *"As of July 30, 2026, GitHub
   Models has been fully retired … the inference API … [is] no longer available to any customer."*
2. **The legacy endpoint no longer exists.** The client
   ([`github_models.py`](../../../.github/scripts/github_models.py)) calls
   `https://models.inference.ai.azure.com`, which no longer resolves in DNS. The newer
   `models.github.ai/inference/chat/completions` endpoint answers with a plain `OK` instead of a
   chat completion.
3. **Failures are swallowed.** The OpenAI SDK already retries connection errors twice. After that,
   `complete_json` catches every exception, prints one line and returns `None`. The callers fall
   back to "no changes", and the workflow marks the steps `continue-on-error`. The failure-notify
   workflow only reacts to failed runs, so it never fires. Nothing alerts the maintainer, and the
   run looks healthy.

This contradicts accepted
[ADR-0002](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md). For AI/LLM
calls, ADR-0002 requires retrying transient failures, then failing the run rather than continuing
silently. It already lists aligning the AI stages as a follow-up. Meanwhile the role filter's AI
reject safety net has been off (see [it-role-classification](../it-role-classification/prd.md)).

**Governance context (CIG, 2026-11-12):** CIG ADR #359 *LLM Consumption (RBI LLM Gateway)* (L2,
Accepted, enforcement GOVERNANCE) requires that RBI teams' LLM calls go exclusively through the RBI
LLM Gateway. Its scope is "All Head Office teams and NWUs". **User decision (2026-11-12):** this
pipeline is deliberately kept **outside the RBI ecosystem** (personal, public github.com repository
on GitHub-hosted runners). The RBI LLM Gateway is therefore not used and CIG #359 is not applied. An
independent CIG check for GitHub Copilot returned **NO_COVERAGE** on 2026-12-03 for this
personal, external project. That is a scope finding, **not** approval for RBI use; reassess if
the project starts using RBI data, systems or infrastructure (see Open Decisions).

## Value Propositions

### User Value
The digest gets the AI improvements it is designed to show: corrected language and location
before ranking, AI rejection of irrelevant roles and of search/listing pages, and the AI
source-quality columns. When AI is unavailable, the maintainer is alerted by a failed run instead of
receiving a digest that silently lacks them. (Showing the AI re-ranked "top picks" and "why apply"
lines in the digest is out of scope; see Anti-Goals.)

### Technical Value
- Brings the AI stages into line with ADR-0002 (no silent failure for data-bearing external calls).
- Replaces a retired dependency with a supported GitHub-hosted one (GitHub Copilot).
- Defines a single, tested retry and recovery policy for every AI stage.

## Goals

- All AI stages call a working LLM through GitHub Copilot, and AI enrichment actually runs:
  pre-rank updates > 0 on a normal run, and the AI source-quality columns appear in the digest.
- Transient AI failures (timeout, connection error, server error, rate limit) are retried a bounded
  number of times. A run that recovers on retry behaves exactly like a run with no failure.
- A persistent AI failure is **never silent**. While AI is enabled, it appears as an error in the run
  log, the run fails (no digest that day), and the existing failure-notify workflow opens an alert
  issue. While AI is disabled (the default until the Copilot path is proven), the digest states that
  AI enrichment is disabled.
- Any skipped AI work is always surfaced: no stage drops or skips jobs without saying so.
- All three AI stages use one shared client and policy. No stage keeps its own swallow-and-continue
  path.

## Constraints

- **Hosting (user decision, 2026-11-12):** stay on github.com, the public repository
  `EnnioTorre/dach-exec-job-alerts` and GitHub-hosted `ubuntu-latest` runners. No integration with
  the RBI ecosystem: no RBI LLM Gateway, no move to code.rbi.tech, no self-hosted runner.
- **LLM access (user decision, 2026-11-12):** GitHub Copilot CLI inside the workflow on
  github.com, with no tools or MCP. The repo's earlier "Copilot agent + MCP" sketch
  ([dach-exec-job-sources-mcp.md](../../../.github/workflows/dach-exec-job-sources-mcp.md))
  never worked and is retired. CIG #359 is not applied to this personal project (see Problem);
  no claim is made for RBI use.
- **ADR-0002:** retry transient failures (bounded, policy-respecting spacing), then fail the run.
  Never substitute invented AI output. A successful "no change" answer from the model is a real
  answer, not a failure. An operator-disabled capability is a configured mode, not a failure, and
  must be visible.
- **Secrets:** no credential is committed. The preferred authentication is the built-in workflow
  token with the `copilot-requests: write` permission (no stored secret). A fine-grained PAT with
  the "Copilot Requests" permission, stored as an Actions secret, is the fallback. The AI stages'
  current `GITHUB_TOKEN` + `permissions: models: read` path is retired.
- **Untrusted input:** job-ad text is scraped from the web and goes into AI prompts. The Copilot
  agent must run without shell, file-write or MCP tools.
- AI input stays bounded (the pool cap exists to limit AI token use, per ADR-0003).
- Tests mock all LLM calls. No live Copilot calls in CI tests.
- Team delivery model per [shared.md](../../custom-extensions/shared.md): PRs of ≤200 lines and ≤3
  files. Trace the fail-loud policy through the workflow YAML, the validation loop and each
  `main()`. Reconcile documented invariants in the same PR.

## Anti-Goals

- Not changing what the AI stages do (prompts, fields, re-ranking logic). This PRD makes them run
  reliably and visibly on a new transport. Wrapping a prompt with output-format instructions that a
  new transport needs is allowed.
- **Not restoring the AI "top picks / why apply" rendering in the digest** (user decision,
  2026-11-12).
- Not making AI mandatory for the deterministic ranking formula. Scores stay computed by the shared
  scorer.
- Not integrating with the RBI ecosystem (RBI LLM Gateway, code.rbi.tech, RBI runners), and not
  adopting a direct LLM provider API (OpenAI, Azure AI Foundry, etc.).

## Solution

**Run all three AI stages through GitHub Copilot CLI in programmatic mode, with no tools, behind
one shared fail-loud client. Retire the repo's never-working "Copilot agent + MCP" sketch.**

- **Transport.** The workflow installs Copilot CLI on the GitHub-hosted runner. The shared client
  (replacing `github_models.py`) invokes it non-interactively for each AI request: `copilot -p`
  with the stage's prompt, `--no-ask-user -s --output-format json`, and the explicit model
  `gpt-6-luna` (probe recommendation; do not use the more expensive CLI default). It disables
  built-in MCPs and custom instructions and returns the last assistant answer to the existing
  per-stage parsing. The probe verified workflow-token auth with CLI 1.0.109 on Node 20; pin the
  CLI version and allow for a bounded per-call timeout.
  - The pre-rank and enrichment stages run with **no tools**.
  - The source-suggestion stage also runs with **no tools and no MCP server**. It keeps its current
    Python prompt (decided in `plan-prd`, 2026-11-12). The never-working prompt file
    [dach-exec-job-sources-mcp.md](../../../.github/workflows/dach-exec-job-sources-mcp.md) is
    deleted, and the no-op "MCP source suggestions" workflow steps are removed, leaving a single
    suggestion path.
- **Authentication.**
  - Preferred: `permissions: copilot-requests: write` with the workflow token. In a
    personally-owned repository, usage is billed to the repository owner's Copilot seat.
  - Fallback: a fine-grained PAT with "Copilot Requests" permission in an Actions secret
    (`COPILOT_GITHUB_TOKEN`).
  - Remove `permissions: models: read`.
- **One policy for every stage.**
  - Transient failures (timeout, connection error, server error, rate limit) are retried a bounded
    number of times with backoff, and any wait hint is honoured.
  - Configuration and entitlement errors fail fast. Positively identifiable allowance-exhausted
    errors also fail fast; the CLI did not expose a distinct exhaustion signal in the probe, so an
    unrecognized failure retries within the same bounded budget and then fails the run.
  - After retries are exhausted, the stage raises and the run fails. No partial or "enriched"
    output is written first.
  - A successful answer with no updates or no suggestions is a real result, not a failure.
  - An unreadable answer counts as a failed attempt.
  - The retry budget has its own environment knob (per shared.md).
- **Recovery policy (user decision (a)).** When an enabled AI stage still fails after retries, the
  run fails, for every AI stage:
  - remove `continue-on-error` from the AI pre-rank, AI source-suggestion and AI enrichment steps;
  - make `ai_suggest_sources.py` distinguish "AI failed" (fail) from "no suggestions" (succeed);
  - make each AI `main()` raise only after nothing misleading was written.
  The validation loop (`test_scraper_loop.py`) does not run AI stages, so it cannot swallow an AI
  failure. The second-pass `scrape_extra.py` keeps its `continue-on-error`: it is a scrape, and
  parsers never raise.
- **Operator "AI disabled" switch — disabled by default (user decision, 2026-11-12).** One
  documented, repository-level switch read by all three AI stages. The operator can flip it without
  a code change. Manual (`workflow_dispatch`) runs can override it for that run only. This is
  ADR-0002's "operator-disabled" boundary, so no ADR amendment is needed.
  - **While disabled (the default until the proof criteria below are met):** no AI request is made.
    AI cannot fail the run. The digest states "AI enrichment: disabled".
  - **Once enabled:** the ADR-0002 recovery policy above applies. Retries are exhausted → the run
    fails, and the failure-notify issue opens.
  - **Proof criteria for switching it on (operator checklist):**
    1. **3 consecutive** manual runs with AI enabled for that run only, each on the scheduled
       pipeline's normal inputs, end successfully.
    2. In each of those runs, every AI stage that was triggered returned a readable answer within
       the retry budget. AI pre-rank applied more than 0 updates, and AI enrichment produced the
       source-quality columns.
    3. At least one manual run exercises the source-suggestion stage, using a manual-run option that
       forces the thin-results path, and it returns valid suggestions or a valid "no suggestions"
       answer.
    4. Each proof run records the Copilot requests or AI credits it consumed. Before switching on,
       the owner checks the actual account allowance and budget against projected monthly use
       (probe estimate: 35–50 AI credits for 30 runs on `gpt-6-luna`, excluding retries and
       unmeasured suggestion calls). This is a go-live gate, not a PRD-finalisation gate.
    5. No credential value appears in any run log.
  - The switch also stays the sanctioned operator response if the Copilot allowance is exhausted
    before the monthly reset.
- **Alerting (user decision (a)).** A failed run plus the existing
  `dach-exec-job-alerts-failure-notify.yml` issue is the alert. Refresh its stale "Copilot/CAPI 429"
  wording so it points to the AI stage error and the disabled switch.
- **Digest.** The "AI pre-rank cleanup" header line reports ✅ only when AI work was applied. It
  reports "disabled" when AI is switched off (the default). A published digest is never presented as
  AI-enriched when it is not.

**Scope:**
- Reuses: the existing AI prompts and per-stage parsing; the ADR-0002 retry→raise pattern used by
  geolocation in `scoring.py`; the existing failure-notify workflow; the operator-disabled precedent
  (`RANK_GEOCODE=false`); Node.js already set up in the job (`actions/setup-node`).
- Requires new:
  - the shared Copilot CLI client with the retry/fail-fast/raise policy and the AI switch (disabled
    by default), and retirement of `github_models.py`;
  - manual-run options: enable AI for one run only, and force the thin-results path so source
    suggestions can be proven;
  - caller changes for the "no change" and "no suggestions" semantics;
  - workflow changes: install Copilot CLI, `copilot-requests: write`, remove `models: read`, remove
    `continue-on-error` on the AI steps, fold the no-op MCP step;
  - the digest header state;
  - the failure-notify wording;
  - updated tests (the current tests encode the swallow contract);
  - documentation reconciliation in the same PRs: `architecture.md`, `scenarios.md`,
    `building-blocks.md`, `infrastructure.md`, `overview.md`, `patterns.md`, `INDEX.md`, ADR-0002,
    the project instructions ("AI stages are optional/non-blocking", "GitHub Models via
    github_models.py"), `TIER2_IMPROVEMENTS.md` and `DACH_TIER2_QUICKSTART.md`;
  - deletion of the unused local tool `discover_sources_mcp.py`, which also calls the retired
    endpoint (user decision, 2026-11-12, plan-prd).
- Integration points: GitHub Copilot service (via Copilot CLI), GitHub Actions permissions and
  secrets, `rank_jobs.py` (reject and URL-quality verdicts), `create_issue.py` (header, AI columns),
  `scrape_extra.py` (consumes suggestions), the failure-notify workflow.

**External schemas/contracts:**
- [Copilot CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference):
  `-p`, `-s`, `--output-format`, `--model`, `--no-ask-user`, `--allow-tool`/`--deny-tool`,
  `--additional-mcp-config`, and the token precedence `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` >
  `GITHUB_TOKEN`.
- [Using Copilot CLI in GitHub Actions with GITHUB_TOKEN](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions)
  (`copilot-requests: write`; a recent CLI version is required).
- [Copilot CLI in GitHub Actions: authentication and billing](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/copilot-cli-in-github-actions).
- [Automating tasks with Copilot CLI and GitHub Actions](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/automate-with-actions)
  (PAT path).
- The stages' existing JSON output contracts (`jobs_raw_ai.json` fields, `jobs_enriched.json`
  `ai_enrichment.source_analysis`, `extra_sources.json`) stay unchanged.

**Rationale:**
- User decision: stay on github.com and outside the RBI ecosystem. The RBI LLM Gateway has no public
  DNS (internal only), so it is unreachable from GitHub-hosted runners anyway.
- Copilot CLI programmatic mode is GitHub's documented, currently supported way to run Copilot from
  an Actions step. It fits the pipeline's single job, which passes `/tmp/jobs/*.json` files between
  steps. The alternative is GitHub Agentic Workflows (`gh aw`), which GitHub recommends for
  guardrails. It compiles each agentic workflow into its own sandboxed jobs, so the mid-pipeline
  stages would need artifact hand-offs. It stays the fallback if direct CLI use proves unsafe or
  unworkable.
- One shared client plus removing `continue-on-error` delivers ADR-0002 end to end, as shared.md
  requires.

**Estimated complexity:** L. The companion plan breaks delivery into small PRs and operator
acceptance; the Copilot CLI probe is complete (findings only, no code merged). AI is switched on
after the proof criteria are met; no code change is needed for that.

## Business Acceptance Criteria

**BAC-1 [revised] — AI enrichment runs on a normal day:**
Given AI is enabled and the repository's Copilot access is valid with allowance remaining,
When the daily run executes,
Then the digest header shows "AI pre-rank cleanup: ✅ Yes" and the run log reports more than 0
pre-rank updates applied.

**BAC-2 — Transient failures are retried and recovered:**
Given the AI service fails transiently (connection error, timeout or server error) and then
succeeds within the retry budget,
When an AI stage runs,
Then the stage completes, the digest is the same as for a run without the failure, and the run log
shows each retry and its cause.

**BAC-3 [revised] — A persistent failure fails the run:**
Given AI is enabled and the AI service keeps failing after all retries,
When the daily run executes,
Then the run log contains an error that names the AI stage and the cause, the run is marked failed,
and no digest is published for that run.

**BAC-4 [revised] — While AI is disabled, the digest says so and AI cannot fail the run:**
Given AI is switched off (the default until the operator switches it on),
When the daily run executes,
Then no AI request is made, the run does not fail because of AI, and the digest header states "AI
enrichment: disabled" instead of "✅ Yes".

**BAC-5 — A legitimate "no change" answer is not a failure:**
Given the AI service responds successfully but proposes no updates for a batch,
When AI pre-rank enrichment runs,
Then that batch counts as processed with 0 updates, with no retry, no error and no failed run.

**BAC-6 [revised] — Access and configuration errors fail fast:**
Given AI is enabled but Copilot access is missing, not entitled or rejected,
When the daily run executes,
Then the run fails at the first AI request without retrying, and the log names the missing or
rejected setting without revealing any credential value.

**BAC-7 — All AI stages share one policy:**
Given any two AI stages hit the same kind of failure,
When they run,
Then their retry count, log wording and run outcome are identical.

**BAC-8 — A failed AI run raises an alert:**
Given a run fails because of an AI stage,
When the run finishes,
Then a failure issue is opened that links to the failed run and gives current guidance (no
reference to the retired "Copilot/CAPI" setup).

**BAC-9 — Rate-limit waits are respected:**
Given the AI service answers that requests are rate limited and asks the caller to wait,
When the stage retries,
Then the next attempt is not made before the requested wait, and the attempt counts toward the
retry budget.

**BAC-10 [revised] — Identifiable allowance exhaustion fails fast:**
Given Copilot positively identifies an exhausted AI-credit allowance for the billing account,
When an AI stage runs,
Then the run fails without retrying, and the log says the allowance is exhausted. If the failure
does not identify exhaustion, it is retried within the bounded budget and fails the run if it does
not recover; it must not be reported as confirmed allowance exhaustion.

**BAC-11 — An unreadable answer is not treated as an answer:**
Given the AI service returns a response from which no result can be read,
When an AI stage runs,
Then the attempt is treated as failed and retried, and if every attempt is unreadable the run
fails as in BAC-3.

**BAC-12 — Source-quality columns appear when AI enrichment succeeds:**
Given AI enrichment succeeds,
When the digest is published,
Then the source table includes the "AI Quality" and "Recommendation" columns.

**BAC-13 — Source suggestions are only requested when results are thin:**
Given the first pass has enough listings and enough ranked sources,
When the source-suggestion stage runs,
Then no AI request is made and the run continues without error. And given results are thin but
the AI successfully returns no suggestions, the run continues without error and without a second
scrape pass.

**BAC-14 — Nothing calls the retired provider:**
Given any run,
When it executes,
Then no request is made to the retired GitHub Models endpoints.

**BAC-15 — AI is off until the operator switches it on:**
Given the change is deployed and the operator has not switched AI on,
When the scheduled daily run executes,
Then it behaves as in BAC-4. After the operator switches AI on, the next run makes AI requests and
an unrecovered AI failure fails the run as in BAC-3.

**BAC-16 — A manual run can trial AI without switching it on:**
Given AI is switched off,
When the operator starts a manual run with AI enabled for that run only,
Then that run makes AI requests and follows the enabled behaviour (BAC-1, BAC-3), and later
scheduled runs remain disabled.

## Dependencies

**Upstream:**
- **GitHub Copilot service, reached via Copilot CLI** (owner: GitHub).
  - Available: an active Copilot plan with premium requests on the repository owner's account
    (`EnnioTorre`), confirmed by the user on 2026-11-12. Usage is billed to the owner's seat when
    using the workflow token in a personal repository. The account's actual monthly allowance
    and budget must be checked before enabling AI (Open Decision).
  - The probe's `auto` model resolved to `gpt-6-luna`, which returned parseable pre-rank and
    enrichment answers. The source-suggestion prompt was not probed.
  - Rate limits apply; GitHub does not publish numbers.
  - Per-run volume today: 6 pre-rank batches + 1 enrichment + 0–1 suggestion request.
- **Copilot CLI package** `@github/copilot` (npm); pin the probed version 1.0.109, which worked
  with the workflow token and Node 20.
- **Sibling PRDs:**
  - [it-role-classification](../it-role-classification/prd.md) stays the deterministic safety net
    for non-IT roles. AI reject complements it once this PRD lands.
  - [job-ad-location-accuracy](../job-ad-location-accuracy/prd.md): AI pre-rank can overwrite
    `location`, so the two must agree on precedence.

**Downstream:**
- `rank_jobs.py` consumes `ai_relevance` and `ai_url_quality` hard rejects, and AI-rewritten
  locations: more jobs may be rejected once AI runs again.
- `create_issue.py` gets the header state "✅ Yes / ⚠️ No / disabled" and the AI source columns.
- `scrape_extra.py` consumes suggestions.
- `dach-exec-job-alerts-failure-notify.yml` will now fire on AI failures.
- Digest readers: on a day with an unrecovered AI failure there is no digest (decision (a)).

**Cross-repo / deployment:** everything lives in **this repository** (`EnnioTorre/dach-exec-job-alerts`).
- Workflow `.github/workflows/dach-exec-job-alerts.yml`:
  - `permissions`: add `copilot-requests: write`, remove `models: read`;
  - install Copilot CLI;
  - remove `continue-on-error` on the AI steps;
  - add the AI switch as a repository-level setting (default: disabled) plus manual-run inputs
    (enable AI for this run; force the thin-results path);
  - fold the no-op MCP step.
- `.github/workflows/dach-exec-job-alerts-failure-notify.yml`: wording.
- Optional repository secret `COPILOT_GITHUB_TOKEN` (fine-grained PAT, "Copilot Requests"), set by
  the repo owner, only if the workflow-token path is unavailable.
- Account setting outside the repo: the owner's Copilot plan and any additional-usage budget (owner:
  EnnioTorre).
- Tests run in this repo (`.github/workflows/tests.yml`, `pytest`, mocks only).

## Risk Analysis

| Risk | Likelihood (L/M/H) | Impact (L/M/H) | Mitigation |
|------|---------------------|-----------------|------------|
| The repo's "Copilot agent + MCP" pattern has never worked: `github/copilot-agent` does not exist, so a new mechanism must be built and proven | H (confirmed) | M | Build on documented Copilot CLI programmatic mode; AI disabled by default; switch on only after the proof criteria (3 consecutive successful manual runs); `gh aw` as fallback |
| `copilot-requests` access via the workflow token stops working for this personal repo, so AI cannot run | L | M | Probe confirmed access on 2026-11-12; re-prove it in the manual runs; PAT fallback; BAC-6 fails fast with a clear message |
| AI stays disabled indefinitely because the proof criteria are never met, so AI value is still not delivered | M | M | Proof checklist in Solution; digest shows "disabled" on every run, so the gap is visible |
| AI-credit allowance exhausted mid-month → every run fails (policy (a)), no digests until reset | M | H | Explicit model choice, per-run request count bounded by the pool cap, owner budget for additional usage, operator disabled switch |
| Copilot CLI exposes exit code 1 for observed errors; allowance, rate-limit and transient signals were not observed, so classification may be unreliable | H | M | Use the probe's observed auth/config signals; classify unknown failures conservatively (retry then fail); do not claim exhaustion without a positive signal |
| Copilot CLI is an agent, not a JSON-mode completion API: output may include prose or be truncated; no temperature/max-tokens control | M | M | Wrap prompts with output-only instructions; tolerant parsing; unreadable → BAC-11 |
| Prompt injection from scraped job-ad text steers the agent | M | M | No shell/write/MCP tools; triggers stay `schedule`/`workflow_dispatch` only (no PR triggers); output validated against the stage's field contract |
| Governance scope changes if RBI data, infrastructure or team use is introduced | M | H | CIG check returned NO_COVERAGE for the personal external use case; reassess before any RBI integration, without treating this as approval for RBI use |
| Unpinned Copilot CLI package changes behaviour or is compromised (supply chain) | M | M | Pin the probed version; GitHub's own guidance warns that direct CLI steps get broad access to the job environment |
| AI reject verdicts return and remove more roles than before (the safety net was off since about July) | M | L | Watch the first runs' reject counts; it-role-classification BACs bound the deterministic side |
| Fail-loud undermined by an outer layer (`continue-on-error`, save-before-raise) | M | M | Trace through workflow, `main()` ordering and validation loop (shared.md); a test asserts no `continue-on-error` on AI steps |

## Open Decisions

- [x] **LLM access path.** Decided 2026-11-12 (user): **GitHub Copilot CLI in programmatic mode
  on github.com**, with no tools/MCP; the earlier "Copilot agent + MCP" sketch is retired. The
  pipeline stays outside the RBI ecosystem, so the RBI LLM Gateway, a move to code.rbi.tech and
  self-hosted runners are all rejected. CIG #359 is not applied to this use case.
- [x] **Recovery policy after retries are exhausted.** Decided (user): **(a) fail the run, for every
  AI stage**, per ADR-0002. No digest that day; failure-notify alerts. No ADR-0002 amendment needed.
- [x] **Retry budget.** Resolved as a technical default, numbers final in `specify-task`:
  - one explicit budget with its own environment knob, about 3 attempts in total with exponential
    backoff;
  - honour wait hints;
  - no retry on access, configuration or positively identified allowance errors; unknown CLI
    failures retry then fail;
  - no double retries from an inner library.
- [x] **Alerting.** Decided (user): **(a) failed run + existing failure-notify issue**. Refresh its
  stale text.
- [x] **AI "top picks / why apply" in the digest.** Decided (user): **out of scope**.
- [x] **Operator "AI disabled" switch.** Decided 2026-11-12 (user): **keep it, with AI disabled by
  default** until the Copilot CLI path is proven. The operator then switches it on, following the
  proof criteria in Solution: 3 consecutive successful manual runs with readable answers from every
  triggered stage, one run that exercises source suggestions, and measured credit use. While
  disabled, the digest says so and AI cannot fail the run. Once enabled, ADR-0002 recovery (fail the
  run) applies.
- [x] **Copilot entitlement.** Confirmed 2026-11-12 (user): `EnnioTorre` has an active Copilot plan
  with premium requests. Authentication: the workflow token with `copilot-requests: write`
  (recommended); a PAT only if that path does not work.
- [x] **Per-run credit estimate; account allowance remains a go-live gate.** Probe measured about
  1.1–1.6 AI credits for 6 pre-rank calls and one enrichment call on `gpt-6-luna`, or about
  35–50 credits for 30 daily runs, excluding retries and the unprobed suggestion call. The owner
  must check the actual account allowance and budget against proof-run usage before enabling AI;
  that check does not block PRD finalisation (user decision, 2026-12-03).
- [x] **Governance scope for the stated personal project.** Re-run of `cig-mcp`
  `check_compliance("GitHub Copilot", personal external pipeline)` on 2026-12-03 returned
  **NO_COVERAGE**, action required: none. This is not a Copilot approval for RBI use. CIG #359
  remains inapplicable only while this project stays outside the RBI ecosystem; reassess if scope
  changes.
- [x] **Source-suggestion stage: MCP or not.** Decided 2026-11-12 (user, in `plan-prd`): **Option 1,
  no tools.** Keep the current Python suggestion prompt and add no MCP package.
  `dach-exec-job-sources-mcp.md` and the no-op MCP workflow steps are removed.
- [x] **Model and output format.** Use explicit `gpt-6-luna` and `-s --output-format json` on
  probed CLI 1.0.109 (probe findings, 2026-11-12). The probe tested `auto` resolving to
  `gpt-6-luna`, not an explicit `--model gpt-6-luna` invocation; verify the pinned choice in the
  implementation's manual proof runs.

## References

_User input (verbal), split from the 2026-11-12 request: "Resolve the 'AI enrichment failed:
Connection error' issue so AI enrichment runs instead of being skipped. Connection failures should
be visible in logs and should not silently cause jobs to be skipped. Define the appropriate retry
and recovery behavior."_

_User decisions (verbal, 2026-11-12, refine-prd): use GitHub Copilot in Actions via the repo's
Copilot agent + MCP stage pattern, configured to run on github.com, "do not integrate into the RBI
ecosystem"; stay on the current runner; recovery (a) fail the run; alerting (a); AI top picks / why
apply out of scope._

_User decisions (verbal, 2026-11-12, refine-prd follow-up): keep the operator AI switch with AI
disabled by default until the Copilot CLI path is proven; Copilot entitlement confirmed (active plan
with premium requests on `EnnioTorre`)._

- [GitHub Models retirement notice](https://docs.github.com/en/github-models)
- [Workflow run 43088662099 (2026-11-11): AI failure log lines](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43088662099)
- [Digest #154 (2026-11-11): "AI pre-rank cleanup: ⚠️ No"](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/154)
- [ADR-0002: No synthetic fallback for external resources](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md)
- [ADR-0003: Merit-based ranking pipeline (bounded AI input)](../../../docs/adrs/ADR-0003-merit-based-ranking-pipeline.md)
- CIG ADR #359: LLM Consumption (RBI LLM Gateway), plus #153 (GitHub Actions) and #66 (GitHub SCM)
- [github_models.py](../../../.github/scripts/github_models.py), [ai_pre_rank_enrich.py](../../../.github/scripts/ai_pre_rank_enrich.py), [ai_enrich.py](../../../.github/scripts/ai_enrich.py), [ai_suggest_sources.py](../../../.github/scripts/ai_suggest_sources.py)
- [Main workflow dach-exec-job-alerts.yml](../../../.github/workflows/dach-exec-job-alerts.yml), [failure-notify workflow](../../../.github/workflows/dach-exec-job-alerts-failure-notify.yml), [Copilot + MCP prompt file dach-exec-job-sources-mcp.md](../../../.github/workflows/dach-exec-job-sources-mcp.md)
- [Run 28453415940 (2026-06-30): "Unable to resolve action `github/copilot-agent`, not found"](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/28453415940)
- [Automating tasks with Copilot CLI and GitHub Actions](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/automate-with-actions)
- [Using Copilot CLI in GitHub Actions with GITHUB_TOKEN](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions)
- [Copilot CLI in GitHub Actions: authentication and billing](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/copilot-cli-in-github-actions)
- [Copilot CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)
- [Running Copilot CLI programmatically](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically)
- [GitHub Agentic Workflows (gh-aw)](https://github.com/github/gh-aw), [gh-aw authentication reference](https://github.github.com/gh-aw/reference/auth/), [gh-aw engines reference](https://github.github.com/gh-aw/reference/engines/)
- [Copilot plans (AI-credit allowances)](https://docs.github.com/en/copilot/get-started/plans), [Copilot rate limits](https://docs.github.com/en/copilot/concepts/rate-limits), [Requests in Copilot (legacy premium-request billing)](https://docs.github.com/en/copilot/concepts/billing/copilot-requests)
- [OpenAI Python SDK README: default retries](https://github.com/openai/openai-python/blob/main/README.md)
- [Sibling PRD: it-role-classification](../it-role-classification/prd.md), [Sibling PRD: job-ad-location-accuracy](../job-ad-location-accuracy/prd.md)
- RBI LLM Gateway (context for the rejected path), Confluence:
  [RBI GenAI LLM Gateway](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043833),
  [Onboarding and Access](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043850),
  [Architecture and Integrations](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043851),
  [Environments and Release Management](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043852),
  [Security, Data and Compliance](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043853),
  [Operations, Support and Service Levels](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5450043854),
  [Requesting RBI LLM gateway access](https://wiki.rbinternational.com/confluence/pages/viewpage.action?pageId=5459476995)

## Revision History

| Date | Trigger | Changes |
|------|---------|---------|
| 2026-11-12 | factual correction | Claimed: the docs to reconcile are `architecture.md`, `scenarios.md`, `building-blocks.md`, `infrastructure.md`, the ADR-0002 scope and the project instructions. Actually, `github_models`/GitHub Models/MCP-prompt references also appear in `overview.md` (`:9`, `:20`, `:69`, `:70`), `patterns.md` (`:12`, `:24`, `:66`), `INDEX.md` (`:6`, `:25`), ADR-0002 `:11`, `TIER2_IMPROVEMENTS.md` (`:167`, `:248`) and `DACH_TIER2_QUICKSTART.md` (source: `git grep` on `origin/main`, 2026-11-12). Scope list corrected; no BAC changed. |
| 2026-11-12 | new requirement | User decisions in `plan-prd`: (1) the suggestion stage uses **no tools/MCP** (Open Decision closed); (2) **delete** the unused local tool `discover_sources_mcp.py`, which calls the retired `models.inference.ai.azure.com` (`:34`) and is referenced by no workflow. Covered by the existing BAC-14 (no retired-provider calls); no BAC added or revised. |
| 2026-12-03 | probe-based refinement | Incorporated the completed Copilot CLI probe: `gpt-6-luna`, structured output, working workflow-token auth and measured cost; revised BAC-10 for unrecognized exhaustion signals (user decision); account allowance remains a go-live gate, not a PRD blocker (user decision). A fresh CIG check returned NO_COVERAGE for the stated personal external project, not approval for RBI use. Removed obsolete MCP dependencies. The companion plan needs reconciliation before Story 2. |

## Consistency Notes

All code references are to `origin/main` @ `8f15a58` (2026-11-12).

**AI stages and run evidence**
- **Confirmed (run logs, `gh run view --log`):** runs 42619629074, 42816368185, 43014943353 and
  43088662099 each logged 6× pre-rank and 1× enrichment `Connection error`, with 0 pre-rank updates
  applied. The steps ended green. In all four, AI source suggestions were skipped ("Enough listings
  found … skipping AI source suggestions"), not failed.
- **Confirmed (code):** `ai_pre_rank_enrich.py:34-35` caps at 120 rows in batches of 20 (= 6 log
  lines). `:187-188` silently skips a failed batch. `:152-155` treats a successful "no updates"
  response on the same path as a failure, so BAC-5 is new behaviour.
- **Confirmed (code):** `ai_suggest_sources.py:140` and `:147` exit 1 for both "AI failed" and "no
  suggestions". Its trigger is `ENOUGH_THRESHOLD = 8` and `MIN_SOURCE_DIVERSITY = 2` (`:32-33`).
- **Confirmed (code):** `ai_enrich.py:86-88` swallows a second time and `:108` falls back
  silently.

**Provider and client**
- **Confirmed (DNS/HTTP probe, 2026-11-12):** `models.inference.ai.azure.com` has no DNS record.
  `models.github.ai/inference/chat/completions` returns `200`, not a completion.
- **Confirmed (GitHub docs):** GitHub Models has been fully retired since 2026-07-30.
- **Assumed:** the failures date from about 2026-07-30. Logs that old are not available to confirm
  it.
- **Confirmed (code):** `github_models.py:16-17` sets the endpoint and model. `:52-54` swallows all
  exceptions.
- **Confirmed (OpenAI SDK README):** connection errors, 408, 409, 429 and 5xx are retried 2× by
  default, so each logged error is 3 attempts. The SDK is installed unpinned
  (`dach-exec-job-alerts.yml:50`).

**Workflow, alerting and digest**
- **Confirmed (workflow):** `continue-on-error: true` is set on **four** steps:
  - AI pre-rank (`:138-142`);
  - AI source suggestions (`:213-218`);
  - scrape extra (`:225-227`);
  - AI enrichment (`:254-258`).
  `permissions: models: read` is at `:16`. Triggers are `schedule` and `workflow_dispatch` only
  (`:3-11`).
- **Confirmed (workflow):** `dach-exec-job-alerts-failure-notify.yml:15` fires only on run
  conclusion `failure`, `timed_out` or `cancelled`, so it never fires for AI failures today. Its
  `:42` text about "Copilot/CAPI 429" is stale.
- **Confirmed (code):** `test_scraper_loop.py:165, :175` re-runs only scrape and rank, not the AI
  stages.
- **Confirmed (code and git):** `create_issue.py` renders only `ai_enrichment.source_analysis`
  (`:119-130`, `:190-195`) and the header `:299`. The `why_apply` rendering was removed in commit
  `c12f925` (2026-07-03). The draft's claim that the re-ranked list and "why apply" reach the reader
  was wrong. The user put restoring them out of scope.
- **Confirmed (tests):** `.github/tests/test_github_models.py` asserts the error-swallowing
  contract. `test_ai_pre_rank_enrich.py` and `test_ai_after_pool.py` also cover AI behaviour. These
  tests must change.

**Copilot feasibility (Option D)**
- **Confirmed (repo history):** the "Copilot agent + MCP" stage has **never run successfully**.
  - `github/copilot-agent@v1` was added in `0c9c164` (2026-06-30).
  - Run 28453415940 then failed at "Set up job" with "Unable to resolve action
    `github/copilot-agent`, not found".
  - The step was replaced by a no-op in `956a96d` the same day; it is now
    `dach-exec-job-alerts.yml:189-194`, commented "github/copilot-agent is not available on this
    runner/repository scope".
  - `gh api repos/github/copilot-agent` → 404.
  - Only the prompt file `dach-exec-job-sources-mcp.md` remains, so the mechanism must be built
    new.
- **Confirmed (GitHub docs, fetched 2026-11-12):**
  - Copilot CLI can run in Actions in programmatic mode (`copilot -p … --no-ask-user`).
  - It authenticates with the workflow token plus `permissions: copilot-requests: write`; in a
    **personally-owned** repository usage is billed to the owner's Copilot seat. A recent CLI is
    required.
  - The alternative is a fine-grained PAT with "Copilot Requests" permission in
    `COPILOT_GITHUB_TOKEN`.
  - MCP servers can be attached per session with `--additional-mcp-config`.
  - GitHub recommends GitHub Agentic Workflows for guardrails, and warns that direct CLI steps get
    broad access to the job environment.
- **Confirmed (GitHub docs):** a Copilot CLI prompt consumes AI credits; Copilot Pro includes 1,000
  base credits per month and Pro+ 3,900. Rate limits exist but no numbers are published.
- **Confirmed (probe, 2026-11-12):** `auto` selected `gpt-6-luna`; six pre-rank calls plus one
  enrichment call were estimated at 1.1–1.6 AI credits/day, about 35–50 per 30 runs without
  retries. The source-suggestion prompt and explicit model flag were not probed. The owner's
  actual monthly allowance and budget remain a go-live check, together with proof-run usage.
- **Confirmed (user, 2026-11-12):** `EnnioTorre` has an active Copilot plan with premium requests.
- **User decision (2026-11-12):** the AI switch is kept and AI is disabled by default until the
  operator switches it on after the proof criteria are met. This is ADR-0002's operator-disabled
  boundary (`:40-42`), so no amendment is needed.
- **Confirmed (probe):** observed auth, permission and model errors exited 1 with distinguishable
  messages. Transient, rate-limit and allowance-exhausted errors were not observed; unknown errors
  must be retried within the bounded budget and then fail without an invented classification.
- **Confirmed (probe):** `--output-format json -s` yielded parseable pre-rank and enrichment
  answers; an explicit `gpt-6-luna` call and source suggestions still need proof-run validation.
- **Closeout correction (2026-12-29):** no restriction on scheduled daily batch use
  was established. The previously presumed terms check is withdrawn as a delivery
  blocker, not reported as legal approval. Successful AI-enabled workflow runs
  demonstrate configured access, not a guarantee of free AI usage.

**Governance**
- **Confirmed (cig-mcp `get_adr_detail`, 2026-11-12):** CIG #359 is L2, Accepted, enforcement
  GOVERNANCE. Its scope is "All Head Office teams and NWUs". It excludes AICO-approved SaaS that
  brings its own AI.
- **User decision:** the pipeline is outside the RBI ecosystem, so #359 is not applied.
- **Confirmed (cig-mcp `check_compliance`, 2026-12-03):** GitHub Copilot in this personal,
  external pipeline returned `NO_COVERAGE`, `action_required: none`. The prior HTTP 503 did not
  provide a verdict. This is not Copilot approval for RBI use; reassess on any RBI integration.
- **Confirmed (public DNS via dns.google and cloudflare-dns, 2026-11-12):** the RBI LLM Gateway
  `genai.rbi.tech` is a CNAME to an internal Mercury route with no public A record, so it is
  unreachable from GitHub-hosted runners. This is context for the rejected path.
- **Confirmed (`gh repo view`):** the repository is PUBLIC and personally owned.

**Documentation conflicts (resolved by this PRD)**
- **Conflict (resolved):** the project convention "AI stages are optional, non-blocking"
  (`docs/architecture.md:10-13, :75`, `scenarios.md:44`, project instructions) contradicts ADR-0002.
  The user chose ADR-0002's fail-the-run, so these invariants must be reconciled in the
  implementing PRs (shared.md). ADR-0002 needs no amendment. Its "operator-disabled" boundary
  (`:40-42`) covers the disabled switch. Its scope section (`:71-75`) should be updated to record
  the AI stages as aligned and to replace "GitHub Models" with Copilot.
- **Business-flow impact (docs/scenarios.md, Scenario 1):** the error-handling row "AI stage fails /
  no `GITHUB_TOKEN` → continue-on-error; deterministic output used (low)" changes. It becomes: AI
  stage fails after retries → run fails, alert issue opened (high), and AI disabled → digest states
  "disabled" (low).

**Title and scope changes**
- **Title change:** "Policy-Compliant" was dropped from the title because a CIG scope finding
  for a personal project is not approval for RBI use. ADR-0002 alignment remains a goal.
- **Sizing history:** the earlier estimate of about 2–3 stories rose to about 5–6 small PRs (L)
  when the Copilot transport had to be built from scratch under the ≤3-code-file PR rule.
  The companion plan now lists 13 stories, including the completed findings-only probe and
  operator acceptance. Entitlement was confirmed by the user and workflow-token auth by the probe.
