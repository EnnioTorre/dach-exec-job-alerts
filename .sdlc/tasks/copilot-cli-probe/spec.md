---
id: spec-copilot-cli-probe
status: complete
created: 2026-11-12
parent: ../../prds/ai-enrichment-reliability/plan.md
story: "Story 1"
pr: 167
merged: none (closed unmerged by design: spike; branch deleted)
findings: ./findings.md
deviations:
  - description: "Probe code not merged to main; run from the spike branch via a temporary branch-scoped push trigger with a model matrix, then the branch was deleted"
    reason: "owner decision 2026-11-12: a spike needs findings, not permanent code; workflow_dispatch only works from the default branch"
    spec-update-needed: false
  - description: "P1-P4 run in one workflow step"
    reason: "PR size limit; behaviour unchanged"
    spec-update-needed: false
  - description: "Summary table lacked the spec's flags column/model record in the first version; the spike run added the model to versions.txt"
    reason: "found in review; accepted for the spike"
    spec-update-needed: false
  - description: "Spike run extended beyond the spec: json-mode error probes (P4/P5), text-mode baseline, unpermitted-token job (P7), per-probe timeout, CLI health check, copilot help capture"
    reason: "review gap-critic findings; owner approved the extension"
    spec-update-needed: false
---

# Specification: Copilot CLI probe (spike)

## Context

The pipeline's three AI stages call **GitHub Models**, which GitHub retired on 2026-07-30. Every call
fails with `Connection error.` and the workflow hides it with `continue-on-error`
([PRD ai-enrichment-reliability](../../prds/ai-enrichment-reliability/prd.md)). The PRD's selected
solution moves all three stages onto **GitHub Copilot CLI in programmatic mode** (`copilot -p …`),
behind one shared fail-loud client. The user's constraint is "stay on github.com, outside the RBI
ecosystem".

The client (Story 2) must classify Copilot CLI failures into transient, rate-limited, access/config,
allowance-exhausted and unreadable. GitHub does **not** document how `copilot -p` signals those
cases: the CLI reference publishes exit codes only for `copilot workflow run`, not for `-p`. The model
choice, the output format, credits per request and the Node version are also unknown. This story is
the **spike** that measures them, safely and repeatably, before any production code depends on them.

The deliverable has two parts:
1. **Code (one PR):**
   - a manual-only probe workflow `.github/workflows/copilot-cli-probe.yml`;
   - a checked-in prompt-input fixture;
   - a text-assert test that locks the probe's security posture.
2. **Findings (after merge):** the operator dispatches the probe and records the results in
   `.sdlc/tasks/copilot-cli-probe/findings.md`. Story 2 consumes that table verbatim.

Plan: [Story 1 `copilot-cli-probe`](../../prds/ai-enrichment-reliability/plan.md). It closes the PRD
Open Decision "Model and output format" and the measurement half of "Per-run credit cost vs monthly
allowance".

## Dependencies

- **Blocked by:** none.
- **Blocks:**
  - `copilot-client-transport` (Story 2), which needs the findings: the error-classification table
    (signal → class), the chosen model, the output flag, the minimum CLI version for workflow-token
    auth, and whether the workflow token works or the `COPILOT_GITHUB_TOKEN` PAT fallback is needed.
  - `workflow-copilot-transport` (Story 8), which needs the pinned CLI version, the Node version and
    the model.

## Architecture Approach

```mermaid
flowchart TD
    D[workflow_dispatch<br/>inputs: model, node_version, repeats] --> S[setup-python 3.12 + setup-node node_version]
    S --> I[npm install -g @github/copilot@1.0.109<br/>record node/copilot versions]
    I --> B[Build prompts from fixture<br/>reuse ai_pre_rank_enrich.build_prompt / _job_to_line<br/>and ai_enrich.build_prompt]
    B --> P1[P1 pre-rank prompt × repeats<br/>-s --output-format json]
    B --> P2[P2 pre-rank prompt once<br/>no -s: capture usage/stats text]
    B --> P3[P3 enrichment prompt<br/>-s --output-format json]
    B --> P4[P4 invalid model id]
    B --> P5[P5 no Copilot token]
    B --> P6[P6 PAT path — only if COPILOT_GITHUB_TOKEN secret exists]
    P1 & P2 & P3 & P4 & P5 & P6 --> R[/tmp/copilot-probe/&lt;probe&gt;.out .err .rc + summary.md/]
    R --> U[upload-artifact copilot-probe-results<br/>+ summary to GITHUB_STEP_SUMMARY]
    U --> F[Operator writes .sdlc/tasks/copilot-cli-probe/findings.md]
```

**Control flow and rules for the probe job.**
- **Trigger:** `workflow_dispatch` only, so it never runs on a schedule, push or PR.
- **Permissions:** `contents: read`, `copilot-requests: write`. Nothing else, so in particular no
  `issues`, no `models`, and no `pull-requests`.
- **One job,** `probe`, on `ubuntu-latest`, with `timeout-minutes: 20`.
- **Every probe** is a bash function call that runs `copilot` with the probe's flags. It writes stdout
  to `<probe>.out`, stderr to `<probe>.err` and the exit code to `<probe>.rc` under
  `/tmp/copilot-probe/`.
  - **Non-zero exits are expected and must not abort the job.** Use `set +e` around the call; no
    `set -x` anywhere.
  - **Each probe also records** wall-clock duration and output byte size.
- **No-tools flags.** Every `copilot` invocation uses **no tool grants**: no `--allow-tool`,
  `--allow-all-tools`, `--allow-all` or `--yolo`. It also passes, verbatim:
  - `--deny-tool='shell,write,read,url,memory'`, which covers all built-in tool kinds documented in
    the programmatic reference;
  - `--no-ask-user` and `--no-auto-update`.

  The prompt is self-contained text, so the model needs no tools.
- **Prompt delivery:** `-p "$(cat <prompt-file>)"`, quoted so the shell does not interpret prompt
  characters.
- **Model:** when the `model` input is empty, omit `--model` (the CLI default). Record the model the
  CLI actually used, if the JSONL/stats output reports it.
- **Token:** set via step `env:`. P1–P4 and P2 use `GITHUB_TOKEN: ${{ github.token }}` (workflow-token
  path). P5 sets `GITHUB_TOKEN: ""` and `GH_TOKEN: ""` and no `COPILOT_GITHUB_TOKEN`. P6 runs only if
  `secrets.COPILOT_GITHUB_TOKEN != ''`, passing `COPILOT_GITHUB_TOKEN`. The step never prints any env
  value; the CLI redacts `GITHUB_TOKEN`/`COPILOT_GITHUB_TOKEN` values by default.
- **Summary:** a final step writes `/tmp/copilot-probe/summary.md`, a table of probe, flags, exit code,
  stderr first line, stdout first 200 chars and duration. It appends that to `$GITHUB_STEP_SUMMARY`
  and uploads `/tmp/copilot-probe/` as the artifact `copilot-probe-results` (retention 14 days). The
  upload step runs `if: always()`.

**Probe matrix (single run, sequential).**

| Probe | Prompt | Flags (in addition to the common no-tools flags) | Token env | What it answers |
|---|---|---|---|---|
| P1 | pre-rank (20 rows) | `-s --output-format json` (+ `--model` if input set); repeated `repeats` times | workflow token | JSON reliability: does the JSONL final record contain the `{"updates":[…]}` object for all 20 ids? Stable across repeats? |
| P2 | pre-rank (20 rows) | none of `-s` / `--output-format` (+ `--model`) | workflow token | The usage/stats text the CLI prints without `-s`: premium requests or credits consumed, the model used |
| P3 | enrichment (top 15) | `-s --output-format json` (+ `--model`) | workflow token | Whether the enrichment answer (`top_jobs`, `source_analysis`) is extractable |
| P4 | a one-line prompt | `-s --model=invalid-model-probe` | workflow token | The signal for a config error (exit code + stderr) |
| P5 | a one-line prompt | `-s` | **no token** | The signal for missing/unauthenticated access |
| P6 | a one-line prompt | `-s` | `COPILOT_GITHUB_TOKEN` secret (skipped if absent) | Whether the PAT fallback works |

**Not inducible by the probe:** rate-limited (429) and allowance-exhausted. The findings must record
these as **not observed**, with any wording found in `copilot help` output. Story 2 then classifies
them conservatively (unknown non-zero → transient; retry, then fail).

## Files to Create

| File Path | Purpose | Pattern Reference |
|-----------|---------|-------------------|
| `.github/workflows/copilot-cli-probe.yml` | Manual-only probe workflow (above) | `.github/workflows/searxng-query-probe.yml` (dispatch-only diagnostic probe; checkout → setup → run → always-cleanup) and `.github/workflows/dach-exec-job-alerts.yml` (`actions/setup-node@v5`, `actions/upload-artifact@v5`) |
| `.github/tests/fixtures/copilot_probe_input.json` | Probe prompt input: `{"date": "2026-11-11", "pool_rows": [20 rows], "ranked": {"date", "jobs": [15 rows], "source_stats": {…}}}` | `.github/config/sources.json` (checked-in JSON data). This is the first file under `.github/tests/fixtures/`; no fixture directory exists today |
| `.github/tests/test_workflow_copilot_probe.py` | Text-assert test of the probe's triggers and security posture | `.github/tests/test_ci_config_trigger.py`, `.github/tests/test_workflow_pool_step.py` (text-assert, no `pyyaml`) |

**Code/test files: 3.** No docs change: the probe is diagnostic tooling and contradicts no documented
invariant. `docs/` is reconciled when the client lands (Story 2).
The findings note is in the `.sdlc/` task trail and is not counted.

## Files to Modify

None.

## Data and Contract Mappings

### Fixture → prompt builders

Both prompts are built by the **existing stage code**, so the probe measures the real prompts.
The fixture rows come from the public job postings in run
[43088662099](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/43088662099)
(2026-11-11), downloaded with `gh run download 43088662099`. Keep only the fields below. Never include
`body_text` or any other field: no secrets or credentials exist in these artifacts, and keeping the
fields minimal keeps the fixture small.

| Fixture path | Source (run 43088662099 artifact) | Consumed by (origin/main) | Fields read by the consumer |
|---|---|---|---|
| `date` | `jobs_pool.json` → `date` | `ai_pre_rank_enrich.build_prompt(today, lines)` (`today` arg) | — |
| `pool_rows[0..19]` | `jobs_pool.json` → `jobs[0:20]` | `ai_pre_rank_enrich._job_to_line(job_id, j)` with ids `j0…j19` | `title`, `company`, `location`, `salary_text`, `application_url` (else `source_url`) |
| `ranked.date` | `jobs_ranked.json` → `date` | `ai_enrich.build_prompt(data)` | `date` |
| `ranked.jobs[0..14]` | `jobs_ranked.json` → `jobs[0:15]` | `ai_enrich.build_prompt` (`data["jobs"][:15]`) | `title`, `company`, `location`, **`score`** (indexed directly, so it must be present), `salary_text` |
| `ranked.source_stats` | `jobs_ranked.json` → `source_stats` | `ai_enrich.build_prompt` (`data.get("source_stats", {})`) | name → count |

**Verified against the producers:** `jobs_ranked.json` carries `source_stats`, `date` and per-row
`score` (keys listed from the run artifact, 2026-11-12). `jobs_pool.json` rows carry `title`,
`company`, `location`, `application_url`/`source_url`. `salary_text` may be empty, which is fine for
both builders.

**Prompt building (inline Python step, no new script).**
1. Add `.github/scripts` to `sys.path`.
2. Import `ai_pre_rank_enrich` and `ai_enrich`. Importing them is safe: their top-level
   `from github_models import complete_json` imports `openai` lazily, inside the function, so no
   `openai` install is needed.
3. Write two prompt files to `/tmp/copilot-probe/`:
   - `prerank_prompt.txt` = `build_prompt(date, [_job_to_line(f"j{i}", r) for i, r in enumerate(pool_rows)])`;
   - `enrich_prompt.txt` = `ai_enrich.build_prompt(ranked)`.
4. P4–P6 use a fixed one-line prompt: `Reply with the single word OK.`

### Copilot CLI contract used (documented, fetched 2026-11-12)

| Item | Value | Source |
|---|---|---|
| Install | `npm install -g @github/copilot@1.0.109` (latest on npm, 2026-11-12; package declares **no** `engines` → the Node requirement is unknown, so the probe tests it) | `npm view @github/copilot version engines` |
| Workflow-token auth | `permissions: copilot-requests: write` + `GITHUB_TOKEN: ${{ github.token }}`; needs a recent CLI | [Using Copilot CLI in GitHub Actions with GITHUB_TOKEN](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions) |
| Token precedence | `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` > `GITHUB_TOKEN` | [CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) |
| Non-interactive | `-p PROMPT`, `-s` (only the agent's response), `--no-ask-user`, `--model=MODEL`, `--no-auto-update`, `--output-format=text\|json` (json = JSONL) | [CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference) |
| Tool kinds | `shell`, `write`, `read`, `url`, `memory`, MCP-server; in `-p` mode anything not pre-approved is denied automatically | same + [Using Copilot CLI in GitHub Actions](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions) |
| Redaction | `GITHUB_TOKEN` and `COPILOT_GITHUB_TOKEN` values are redacted in output by default (`--secret-env-vars` adds more) | CLI programmatic reference |
| `-p` exit codes | **Not documented.** Only `copilot workflow run` documents 0/1/2/130. This is what the probe measures | CLI programmatic reference |

### Findings note: required content (`.sdlc/tasks/copilot-cli-probe/findings.md`)

Written by the operator after the dispatches below. Story 2 copies the classification table
**verbatim**, matching external canonical strings exactly (plan-prd extension rule).

1. **Environment:** CLI version (`copilot --version`), Node version used, whether install/run worked on
   Node 20 (if not, the version that worked).
2. **Auth path:** did the workflow token (`copilot-requests: write`) work for this personal repo?
   Did the PAT (P6) work, or was it not configured?
3. **Error-classification table:** columns are Class | exit code | stdout/stderr signal (exact
   substring) | observed in probe. Rows: `ok`, `config` (P4 invalid model), `unauthenticated` (P5),
   `transient`, `rate_limited`, `allowance_exhausted`, `unreadable`. Mark unobserved rows "not
   observed", quoting any wording found in `copilot help`.
4. **Output format:** with `-s --output-format json`, the record type that holds the final answer and
   the JSON path to the answer text. Also: did all `repeats` P1 runs return a parsable `updates`
   object with all 20 ids, and did P3 return `source_analysis`? Recommendation: `json` or `text`.
5. **Models:** for the CLI default (empty input) and each candidate `gpt-6.1sol` and `auto` (the user's
   strings, verbatim, 2026-11-12): accepted or rejected, the model actually reported, P1 parse success
   rate, duration. Recommendation: the model for `AI_MODEL`. **Note:** `gpt-6.1sol` may be a typo for
   `gpt-6.1-sol`. Record what the CLI accepts, and if it rejects the string, record the CLI's
   suggested model IDs.
6. **Cost:** premium requests or credits per request as printed by P2 (per model), and the projected
   cost per daily run (6 pre-rank batches + 1 enrichment + 0–1 suggestion ≈ 7–8 requests) and per
   month.

## Key Patterns to Follow

| Pattern | Reference Implementation |
|---------|------------------------|
| Manual-only diagnostic workflow (dispatch trigger, minimal permissions, one job, always-run cleanup step) | `.github/workflows/searxng-query-probe.yml` |
| Node set-up and artifact upload actions/versions | `.github/workflows/dach-exec-job-alerts.yml` (`actions/setup-node@v5`, `actions/upload-artifact@v5`) |
| Text-assert workflow test (read file text, split on keys, no `pyyaml`) | `.github/tests/test_ci_config_trigger.py::test_tests_workflow_triggers_on_config_paths`, `.github/tests/test_workflow_pool_step.py` |
| Test resolves repo paths from `__file__` | `.github/tests/test_ci_config_trigger.py` (`Path(__file__).resolve().parents[1] / "workflows" / …`) |
| Conventional Commit title | `ci(probe): add dispatch-only Copilot CLI probe workflow` (shared.md) |

## Existing Code to Reuse

| Existing Asset | Location | How to Reuse | Why Not Create New |
|---------------|----------|--------------|-------------------|
| Pre-rank prompt builder | `.github/scripts/ai_pre_rank_enrich.py` `build_prompt`, `_job_to_line` | Import in the inline Python step; build the exact production prompt | The probe must measure the real prompt the stage will send; a copy would drift |
| Enrichment prompt builder | `.github/scripts/ai_enrich.py` `build_prompt` | Import in the inline Python step | Same reason |
| Probe workflow skeleton | `.github/workflows/searxng-query-probe.yml` | Copy structure (trigger, permissions block, checkout/setup steps) | Established diagnostic-workflow shape |
| Text-assert test style | `.github/tests/test_ci_config_trigger.py` | Same structure and path resolution | Suite convention; `pyyaml` is not a CI dependency |

The new workflow, fixture and test are genuinely new: no Copilot invocation, probe of an AI provider,
or test fixture directory exists in the repo today.

## Verification Criteria

### Component Tests (CT)
| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_copilot_probe_workflow_is_dispatch_only` | Non-Functional | The probe workflow triggers only on `workflow_dispatch`. | A fork PR or push trigger runs Copilot with the repo token, which leaks credits or credentials. | BAC-6 |
| `test_copilot_probe_grants_only_contents_read_and_copilot_requests` | Non-Functional | The probe has only `contents: read` + `copilot-requests: write`, a pinned CLI, no tool grants and no `set -x`. | A probe run echoes a token into public logs or lets an unpinned CLI run with broad rights. | BAC-6 |

**Concrete assertions (text-assert on `copilot-cli-probe.yml`).**

`test_copilot_probe_workflow_is_dispatch_only`: the `on:` block contains `workflow_dispatch:`, and the
file contains none of `schedule:`, `push:`, `pull_request`, `pull_request_target` or `workflow_run`.

`test_copilot_probe_grants_only_contents_read_and_copilot_requests` checks four things.
1. **Permissions:** the top-level `permissions:` block contains exactly `contents: read` and
   `copilot-requests: write`. No other `: write` appears in that block, and the file never contains
   `models:`.
2. **Pinned CLI:** the CLI is installed with `@github/copilot@<semver>`, matching
   `@github/copilot@\d+\.\d+\.\d+`. No unpinned `npm install -g @github/copilot` occurs.
3. **Tool lockdown:**
   - none of `--allow-tool`, `--allow-all`, `--allow-all-tools`, `--yolo` or `COPILOT_ALLOW_ALL`
     appears;
   - every line invoking `copilot -p` is accompanied by
     `--deny-tool='shell,write,read,url,memory'`, `--no-ask-user` and `--no-auto-update`. Simplest
     check: the counts of those three flag strings each equal the count of `copilot -p` invocations.
4. **No credential echo:** no `set -x`, no `printenv`, no `env |`, and no `echo` of `$GITHUB_TOKEN`,
   `$GH_TOKEN` or `$COPILOT_GITHUB_TOKEN`.

### Manual verification (after merge; `workflow_dispatch` needs the workflow on the default branch)

1. Run **Actions → copilot-cli-probe → Run workflow** on `main` three times:
   - (a) `model` empty;
   - (b) `model=gpt-6.1sol`;
   - (c) `model=auto`.

   Use `node_version=20` and `repeats=3`. If install or `copilot --version` fails on Node 20, re-run
   (a) with `node_version=22`.
2. Download the `copilot-probe-results` artifacts and read the step summaries.
3. Write `.sdlc/tasks/copilot-cli-probe/findings.md` with every section listed above. It goes on the
   task trail (an `.sdlc`-only commit or PR) and is **required before Story 2 is specified**.
4. Confirm by searching the run logs that no token value appears (BAC-6 posture).

## Blast Radius

- **Files directly created:** the 3 files above. **None modified.**
- **Dependent systems affected:**
  - **Scheduled pipeline:** none. The probe never runs on a schedule.
  - **Copilot billing:** each dispatch consumes about 6–8 Copilot requests on the owner's plan
    (P1×`repeats` + P2 + P3 + P4/P5 likely unbilled + P6).
  - **Imported stage modules:** `ai_pre_rank_enrich.py` and `ai_enrich.py` are only imported, not
    run. A future change to their `build_prompt` signatures would break the probe's inline step.
    Stories 4/5 keep `build_prompt` unchanged; that is acceptable for a diagnostic tool.
- **Regression risk:**
  - **`pytest` collects the new test:** it reads only the new workflow file, and the fixture is read
    by no test. No existing test is affected.
  - **`tests.yml` path filters:** the new test lives under `.github/tests/**`, so it runs in CI.

## Security Surface

- **New attack surface:**
  - **Copilot access:** a workflow holding a Copilot-billable token (`copilot-requests: write`) that
    runs an AI agent on the runner. It has broad access to the job environment, per GitHub's warning
    for direct CLI steps.
  - **Prompt content:** public job-ad fields from the fixture, which is untrusted text.
- **Data sensitivity:** credentials only (the workflow token, optional PAT). No PII; the fixture holds
  public job-posting fields.
- **Auth/authz changes:**
  - **New permission:** `copilot-requests: write`, scoped to this one dispatch-only workflow.
  - **Optional secret:** `COPILOT_GITHUB_TOKEN`, read only by P6.
- **Input validation:** the dispatch inputs (`model`, `node_version`, `repeats`) are operator-supplied
  strings.
  - Pass them to `copilot`/`setup-node` through `env:` variables, not inline `${{ inputs.* }}` inside
    `run:` scripts, to avoid script injection.
  - `repeats` is clamped to the range 1–5 in the step.

| What it must do | Verified by |
|---|---|
| Run only on manual dispatch, never on fork-PR/push/schedule events that could spend credits or expose the token | `test_copilot_probe_workflow_is_dispatch_only` |
| Grant only `contents: read` + `copilot-requests: write` | `test_copilot_probe_grants_only_contents_read_and_copilot_requests` |
| Give the agent no tools: deny `shell,write,read,url,memory` on every invocation; never `--allow-*`/`--yolo`/`COPILOT_ALLOW_ALL` | `test_copilot_probe_grants_only_contents_read_and_copilot_requests` |
| Pin the CLI version and disable auto-update (supply chain) | `test_copilot_probe_grants_only_contents_read_and_copilot_requests` |
| Never print a token (no `set -x`, `printenv`, `env \|`, token `echo`) | `test_copilot_probe_grants_only_contents_read_and_copilot_requests`, plus manual log search (step 4) |
| Pass dispatch inputs via `env:`, not inline expressions in `run:` | Code review. Not asserted by the plan's tests: the plan defines only the two tests above, and adding a third is out of the plan's scope |

## Test Data Requirements

- **Fixtures needed:** `.github/tests/fixtures/copilot_probe_input.json`, built once from run
  43088662099 artifacts per the mapping table: 20 pool rows and the 15 top ranked rows plus
  `source_stats`.
- **Seed data:** none.
- **Edge case data:**
  - P4 invalid model `invalid-model-probe`;
  - P5 empty token env;
  - the candidate model strings `gpt-6.1sol` and `auto`, verbatim;
  - `repeats` out of range (0, 99), clamped to 1–5.

## Out of Scope

- The shared client, error classes and retry policy: Stories 2–3 (`copilot-client-transport`,
  `copilot-client-retry-policy`).
- Any change to the AI stages, the main workflow (`dach-exec-job-alerts.yml`), its permissions, or the
  removal of GitHub Models: Stories 4–10.
- Choosing the production `AI_MODEL` value in the main workflow. This story records a
  recommendation; Story 8 applies it.
- Inducing real rate-limit or allowance-exhausted responses. They cannot be produced safely; the
  findings record them as not observed.
- MCP servers: the PRD decided on no tools.
