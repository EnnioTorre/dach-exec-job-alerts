# Findings: Copilot CLI probe (spike)

- **Run:** [43237422651](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43237422651)
  (2026-11-12). It ran on the throwaway branch `feat/copilot-cli-probe` (commit `a5901bb`) via a
  branch-scoped `push` trigger. Jobs: `probe` × model matrix (`""` = CLI default, `gpt-6.1sol`,
  `auto`) plus `probe-unpermitted`. PR #167 was closed unmerged (owner decision); no probe code is on
  `main`.
- **Artifacts:** `copilot-probe-results-0` (default), `-1` (gpt-6.1sol), `-2` (auto),
  `copilot-probe-unpermitted`. Retained 14 days.
- **Spec:** [spec.md](./spec.md). **Consumers:** Story 2 `copilot-client-transport` (classification
  table, output format, model, flags) and Story 8 `workflow-copilot-transport` (CLI and Node
  versions, auth, model).

## 1. Environment

| Item | Result |
|---|---|
| CLI version | `GitHub Copilot CLI 1.0.109.` (`copilot --version`) |
| Node | `v20.20.2` (`actions/setup-node`, `node-version: 20`). **Install and run work on Node 20**, so the main workflow's Node 20 is sufficient |
| Minimum CLI version for workflow-token auth | **Not measured**: a single pinned version was tested. Use `>= 1.0.109` (pin `1.0.109`) |

## 2. Auth path

| Path | Result |
|---|---|
| Workflow token + `permissions: copilot-requests: write` (personal repo; billed to the owner's plan) | **Works.** Every P1–P3 call on the default and `auto` models exited 0 with an answer |
| Token **without** `copilot-requests` (job-level `permissions: contents: read`, P7) | Rejected, exit 1, "Access denied by policy settings" (see §3) |
| No token (P5) | Rejected, exit 1, "No authentication information found." |
| PAT `COPILOT_GITHUB_TOKEN` (P6) | **Not configured; skipped.** Not needed, since the workflow token works |

## 3. Error-classification table (for Story 2, copy verbatim)

**Exit code alone cannot classify.** Every observed failure exits `1`, so classification must key on
the **message substring**. In json mode, query-time errors also appear as a `session.error` record,
and the final `result` record carries `exitCode`. Auth and policy errors go to **stderr** in both
modes.

| Class | Exit code | Signal (exact substring) | Where | Observed |
|---|---|---|---|---|
| `ok` | `0` | json: last `result` record has `"exitCode": 0`; answer = `data.content` of the **last** `assistant.message` record. text (`-s`): stdout is the answer | stdout | yes (P1/P3, default and `auto`) |
| `config` (model unavailable) | `1` | `Execution failed: Model "<id>" is not available.` | text: stderr. json: `session.error` record `{"errorType": "query", "message": "Execution failed: Model \"<id>\" is not available."}` plus `result.exitCode: 1`, `premiumRequests: 0` | yes (P4 `invalid-model-probe`; also `gpt-6.1sol`) |
| `unauthenticated` (no token) | `1` | `Error: No authentication information found.` | stderr (json mode: nothing on stdout) | yes (P5, text and json) |
| `unpermitted` / not entitled (token lacks `copilot-requests`, or plan/policy denies) | `1` | `Error: Access denied by policy settings` (followed by ` (Request ID: …)` and a pointer to `https://github.com/settings/copilot`) | stderr (json mode: a `session.start` record on stdout, then the error on stderr) | yes (P7, text and json) |
| `transient` (network / 5xx) | — | **not observed** | — | no |
| `rate_limited` (429) | — | **not observed**. `copilot help` has no rate-limit wording | — | no |
| `allowance_exhausted` | — | **not observed**. `copilot help` lists `--max-ai-credits <credits>` ("Set max AI credits for this session") and a `billing` command ("AI credit usage"), but not the exhaustion message | — | no |
| `unreadable` | `0` | exit 0 but no parsable answer: **not observed** (all answers parsed, see §4) | — | no |
| `hang` | `124` | from wrapping the call in `timeout <N>`: **not observed** (slowest call 43 s) | — | no |

**Classification rule for Story 2:**
- `config` / `unauthenticated` / `unpermitted` → `AIConfigError`, no retry.
- Unknown non-zero, or `124` → transient: retry, then fail (conservative).
- Exit 0 with no parsable answer → unreadable: retry.
- Allowance-exhausted cannot be distinguished yet, so it falls into "unknown non-zero → retry, then
  fail". Revisit when observed.

## 4. Output format and reliability

| Probe | Default (`claude-sonnet-5.5`) | `auto` (→ `gpt-6-luna`) |
|---|---|---|
| P1 pre-rank, `-s --output-format json` ×3: all 20 ids parsed by production `ai_pre_rank_enrich._extract_json_updates` | 3/3 (20/20 each) | 3/3 (20/20 each) |
| P1 pre-rank, `-s` text: 20/20 ids | yes (stdout = the JSON object) | yes |
| P3 enrichment, json: answer `json.loads`-able, with `source_analysis` | yes (50 rows) | yes (50 rows) |
| JSONL size (pre-rank / enrichment) | about 90 KB / 182 KB (`assistant.message_delta` events) | about 410–490 KB / 1.1 MB (also reasoning deltas) |
| Duration (pre-rank / enrichment) | 10–11 s / 21 s | 16–20 s / 43 s |

**JSONL contract observed** (`--output-format json -s`):
- **Records:** `session.start` (with `selectedModel` when `--model` is given), `session.model_change`
  or `session.auto_mode_resolved` (`chosenModel`), `assistant.message_delta` events,
  `assistant.message` (final content), `session.usage_checkpoint`, `assistant.idle` and a final
  `result`.
- **Usage fields:** `totalNanoAiu` (÷1e9 = AI credits; it matches the CLI's printed "AI Credits") and
  `totalPremiumRequests`, both on `session.usage_checkpoint`; `usage.premiumRequests` on `result`.
- **With `auto`:** there can be 2 `assistant.message` records, so take the **last**.

**Recommendation:** use `--output-format json` with `-s`.
- **Why:** it gives structured error (`session.error`), outcome (`result.exitCode`) and usage
  (`totalNanoAiu`) per call, and the answer is the last `assistant.message.data.content`. Parse it
  line by line; the output is large but bounded.
- **Alternative:** text `-s` is equally reliable for the answer, but has no usage or error structure.

## 5. Models

| Model input | Accepted | Model actually used | P1 parse success | Pre-rank duration | Notes |
|---|---|---|---|---|---|
| `""` (CLI default) | yes | `claude-sonnet-5.5` (reasoningEffort medium) | 3/3 | 10–11 s | Expensive (see §6) |
| `gpt-6.1sol` (the user's string, verbatim) | **no**, exit 1: `Model "gpt-6.1sol" is not available.` | — | 0/3 | — | Either a typo for `gpt-6.1-sol` or not on this plan. `gpt-6.1-sol` was **not** tested |
| `auto` | yes | `gpt-6-luna` ("Copilot Fusion selected GPT-6 Luna since the task has medium complexity"; `availableModels: ["gpt-6-luna"]`) | 3/3 | 16–20 s | Cheapest |

**Recommendation for `AI_MODEL`:** pin **`gpt-6-luna`** explicitly. It is what `auto` chose for every
call, and GitHub's docs recommend an explicit model for consistent behaviour. Keep `auto` as the
documented fallback. Do **not** run on the CLI default: same reliability, about 30× the cost.

## 6. Cost

Measured per call: `totalNanoAiu` ÷ 1e9 = AI credits. Each call = 1 premium request.

| Model | Pre-rank (per batch) | Enrichment | Per daily run (6 pre-rank + 1 enrichment + 0–1 suggestion) | Per month (×30) |
|---|---|---|---|---|
| `gpt-6-luna` (via `auto`) | 0.14–0.21 credits | 0.26 | about 1.1–1.6 credits | about 35–50 credits; about 210–240 premium requests |
| `claude-sonnet-5.5` (default) | 4.8–8.6 credits | 6.9 | about 36–60 credits | **about 1,100–1,800 credits**, over the Copilot Pro base allowance (1,000) |

## 7. Additional observations Story 2 must act on

- **Built-in MCP server loads:** under `-p`, `github-mcp-server` loads and connects, using the run's
  token (`session.mcp_servers_loaded`). There was no tool use (0 `toolRequests` across every answer),
  but add **`--disable-builtin-mcps`** to the client's argv.
- **Custom instructions are injected:** the CLI added repository and environment instructions
  (`instruction.update`), which inflates the prompt and may change answers. Add
  **`--no-custom-instructions`**.
- **Credit cap:** **`--max-ai-credits <credits>`** sets a per-session cap. It is useful as a cost
  guard per call, but its "cap exceeded" signal was not observed. If adopted, measure it first, or
  classify it as unknown non-zero.
- **`--deny-tool` comma list:** `--deny-tool='shell,write,read,url,memory'` was accepted without
  error. Whether the comma list denies each kind could not be proven, because no tool was attempted.
  `-p` mode denies non-pre-approved tools anyway. `copilot help` also offers
  `--available-tools [<tools>...]` ("Only these tools will be available"), a stricter allowlist to
  consider.
- **Per-call timeout:** wrap every call in a timeout (e.g. 300 s, mapping exit 124 to transient). The
  slowest observed call was 43 s.

## 8. Limits of this spike

- Transient, rate-limit, allowance-exhausted, unreadable and hang signals were **not observed** (§3).
  They cannot be produced safely. Story 2 must classify them conservatively.
- Only CLI `1.0.109` was tested, so there is no minimum version. Only Node 20 was tested.
- The prompts were sent without Story 2's planned "answer with the JSON object only" wrapper. The raw
  prompts already parsed 100%, so the wrapper is optional hardening.
- The source-suggestion prompt was not probed. Its JSON shape is the same kind of single object, so
  low risk is assumed.
