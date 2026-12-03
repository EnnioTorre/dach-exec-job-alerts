## Source of truth

- **Ticket:** none — spec is the source of truth
- **Spec:** `.sdlc/tasks/copilot-cli-probe/spec.md`
- **Plan:** `.sdlc/prds/ai-enrichment-reliability/plan.md` (Story 1, `copilot-cli-probe`)

## Changes

- **`.github/workflows/copilot-cli-probe.yml`:** a manual-only spike that measures how Copilot CLI
  behaves in programmatic mode before the shared AI client (Story 2) depends on it.
  - **Trigger and permissions:** `workflow_dispatch` only, with `contents: read` and
    `copilot-requests: write`.
  - **Pinned CLI:** `@github/copilot@1.0.109`.
  - **No tools:** every `copilot -p` call passes `--deny-tool='shell,write,read,url,memory'`,
    `--no-ask-user` and `--no-auto-update`, with no tool grants.
  - **Probes:**
    - P1: JSON reliability over `repeats` runs;
    - P2: usage/stats output;
    - P3: enrichment JSON;
    - P4: invalid model;
    - P5: no token;
    - P6: the `COPILOT_GITHUB_TOKEN` PAT path, skipped when the secret is absent.
  - **Output:** a step summary plus the `copilot-probe-results` artifact (14 days).
- **`.github/tests/fixtures/copilot_probe_input.json`:** 20 pool rows and the top-15 ranked rows
  from run 43088662099, with public job-posting fields only. The prompts are built by the real stage
  builders.
- **`.github/tests/test_workflow_copilot_probe.py`:** text-assert guards (BAC-6) for the
  dispatch-only trigger, minimal permissions, pinned CLI, no tool grants and no credential echo.

## Verification

**Evidence pack:** `.sdlc/tasks/copilot-cli-probe/evidence.md` (revision `2fa4a73`)

| Check | Result |
|---|---|
| Lint | pass (ruff, the new Python file) |
| Build | **not run**: not applicable (no build step) |
| Tests | 364 passed, 0 failed (2 new) |
| Coverage | no threshold enforced |
| Dependency CVE scan | **not wired**. No Python dependency is added; npm `@github/copilot` is pinned and runner-only |
| Secret scan | **not run locally**: gitleaks runs in CI (`quality.yml`) |

Also verified locally (not CI lanes):
- **Mutation check:** 11 insecure mutations of the workflow, all caught by the 2 tests.
- **Dry run:** every `run:` block executed with a fake `copilot` covered prompt building, clamping
  `repeats`, the P4/P5 error signals, skipping P6 without the secret, and the summary. A sentinel
  token appeared in no output.

**Not verified:**
- **Real Copilot CLI behaviour:** that is the probe's job. It can only be dispatched once this is on
  `main`.
- **Workflow linting:** actionlint is not wired.
- **SAST:** not enabled.

## Deviations from the spec

- **Probe steps:** P1–P4 run in **one** step, because they share the workflow token. The spec
  diagram drew them as separate probes. Each probe still writes its own `.out`, `.err`, `.rc` and
  `.secs` files and its own summary row. This was done to keep the PR within the 200-line limit;
  behaviour is unchanged.

## Review notes

- **Size:** workflow and test total 198 lines. The fixture is 46 further lines of **generated** data
  (a reproducible extraction from the run artifacts). shared.md excludes generated files from the
  thresholds; please confirm you agree it counts as generated.
- **After merge (spec "Manual verification"):** dispatch the probe three times: `model` empty,
  `gpt-6.1sol` and `auto`, with Node 20 and `repeats=3`. Then write
  `.sdlc/tasks/copilot-cli-probe/findings.md`; Story 2 is blocked on it. `gpt-6.1sol` is recorded
  verbatim as the user wrote it and may be a typo for `gpt-6.1-sol`; the probe will show which the
  CLI accepts.
- **Cost:** each dispatch spends roughly 6–8 Copilot requests on the owner's plan.
