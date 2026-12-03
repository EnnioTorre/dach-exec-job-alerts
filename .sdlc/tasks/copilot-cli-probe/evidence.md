---
id: evidence-copilot-cli-probe
spec: ./spec.md
status: pass
created: 2026-11-12
revision: 2fa4a73
---

# Evidence Pack: Copilot CLI probe (spike)

## Verdict

**Overall:** pass. 2 of the project's 4 check lanes ran locally (lint, tests). Secret scan runs in CI
only. Build, coverage and dependency CVE scan are not applicable or not wired (see below).

## Checks that ran

| Check | Tool | Result | Detail |
|-------|------|--------|--------|
| Lint | ruff 0.17.4 (`quality.yml` lane, advisory in CI) | pass | `ruff check .github/tests/test_workflow_copilot_probe.py` → "All checks passed!" (the only Python file added) |
| Tests (new) | pytest | pass | `test_workflow_copilot_probe.py`: 2 passed |
| Tests (full suite) | pytest (`tests.yml`) | pass | `364 passed in 0.88s` at `2fa4a73` worktree |
| Test falsifiability | ad-hoc mutation run (not committed) | pass | 11 insecure mutations of the workflow, each caught by ≥1 of the 2 tests, 0 survivors: push trigger, `pull_request_target`, extra `issues: write`, `models: read`, unpinned CLI, `--allow-all-tools`, dropped `--deny-tool`, second `copilot -p` without flags, `set -x`, `echo "$COPILOT_GITHUB_TOKEN"`, `env \| sort`. Re-run after the line trim: 7 mutations, 0 survivors |
| Workflow YAML parse | PyYAML `safe_load` (local only) | pass | Triggers `{workflow_dispatch}`, permissions `{contents: read, copilot-requests: write}`, 10 steps in the spec's order |
| Workflow script dry run | bash, with a fake `copilot` on PATH plus a `python` shim (local only) | pass | Each `run:` block executed in order. Results: <ul><li>prompts built by the real builders (20 `jN \|` pre-rank lines; enrichment prompt with the 15 numbered jobs);</li><li>`repeats=99` → clamped to 5 (`abc`/empty → 3, `0` → 1);</li><li>P4 invalid model → exit 1 recorded; P5 tokens blanked → exit 2 recorded; P6 runs with the secret and skips cleanly (exit 0) without it;</li><li>`--deny-tool=shell,write,read,url,memory` reaches `copilot` as one argv;</li><li>the summary table renders; a sentinel token value appears in **no** output, artifact or summary file.</li></ul> |

No failures.

## Not verified

| Lane | Why | Where it would be caught instead |
|------|-----|--------------------------------|
| Real Copilot CLI behaviour | The probe's entire purpose; it needs a Copilot-entitled token and can only be dispatched once the workflow is on `main` | Spec "Manual verification": operator dispatches (model empty / `gpt-6.1sol` / `auto`) and writes `findings.md` |
| Secret scan | `gitleaks` not installed locally. **CI result on PR #167: pass** (`quality.yml` gitleaks job, run 43232136434) | — (ran in CI) |
| Workflow linting (actionlint) | Not wired in the repo; not installed locally | Nowhere automated; GitHub validates syntax on first dispatch |
| Build | Not applicable (Python scripts + YAML, no build step) | — |
| Coverage | No coverage threshold enforced by the project | — |
| Dependency CVE scan | Not wired. The PR adds no Python dependency; it installs npm `@github/copilot@1.0.109` (pinned) on the runner only | Nowhere automated |
| SAST | Not enabled on this repo (CI-only lane per `init`) | Nowhere |

## For the reviewer

- **PR size:** code + test = 198 lines (≤200). The fixture adds 46 lines of **generated** data,
  extracted from run 43088662099 artifacts by the reproducible script in the spec's mapping table.
  shared.md excludes generated files from the thresholds, but whether this counts is your call.
- **Accepted risk:** the probe step builds prompts by importing `ai_pre_rank_enrich`/`ai_enrich`
  (which import the retired `github_models` module, safe because `openai` is imported lazily). A
  future `build_prompt` signature change would break the probe; S10 deletes `github_models.py`, so
  confirm the probe still imports then.
