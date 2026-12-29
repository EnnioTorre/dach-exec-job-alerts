---
id: prd-configurable-score-weights
status: planned
created: 2026-11-12
updated: 2026-12-29
phase: plan
author: "EnnioTorre"
---

# PRD: Configurable Ranking Weights and Sub-Scores via a JSON File

## Planning reconciliation (2026-12-29)

The [delivery plan](plan.md) supersedes the historical sizing and sequencing
assumptions below. Baseline: main `66837f0`.

- The location-accuracy and AI-reliability delivery PRDs are closed. Their
  remaining scheduled location audit does not block this behavior-preserving work.
- Current `scoring.py` still has the seven role-fit outcomes listed below.
  Classification stays in code and `position_filter.json`.
- Out-of-geography rows are excluded before final scoring; no new distance
  outcome is needed.
- `digest_validation.py` also calls `score_job` after own-ad verification.
  It is an authoritative scoring surface covered by BAC-3.
- Every process, including publication, will eagerly load the same checked-out
  scoring file. The digest will use the shared loaded weights; no ranked/enriched
  JSON schema change is needed.
- Documentation is exempt from the three-code-file limit, but its lines count
  toward the 200-line limit under current team conventions.
- Historical line references and estimates below describe the November baseline;
  the plan records current evidence and the executable story sequence.

## Problem / Opportunity

Every posting's score is a weighted formula:
`score = 0.35·location + 0.35·language + 0.30·IT-relevance`, clamped to [1.0, 5.0]. The weights
are **hard-coded** in [`scoring.py`](../../../.github/scripts/scoring.py) (`score_job`), so changing
the balance requires a code change and a release, for example to favour role fit over distance.

The three sub-scores the weights combine are hard-coded constants in the same file:
- the **distance-to-score tiers**: ≤25 km→5.0, ≤100→4.7, ≤250→4.2, ≤450→3.5, ≤700→2.8,
  ≤900→2.2, farther→1.8, unknown distance→1.8 (was 2.4 until job-ad-location-accuracy F1, PR #235);
- the **language scores**: en 5.0, de 3.0, any other 1.2;
- the **role-fit levels**:
  - IT/software leadership 5.0;
  - engineering leadership 4.0;
  - IT individual contributor 2.5;
  - engineering individual contributor 2.0;
  - management without an engineering signal 1.5;
  - no signal 1.0;
  - excluded/non-IT 1.0.

Tuning any of these also needs a code change.

The weight percentages are also **hard-coded as text** in several other places:
- three places in [`create_issue.py`](../../../.github/scripts/create_issue.py): the digest header
  line "Ranking: weighted formula (distance 35% · language 35% · IT relevance 30%)", the Top-15
  caption, and a two-line comment;
- the `scoring.py` module docstring and the comment above the formula;
- a comment in `rank_jobs.py` that wrongly states language is weighted 30% (it is 35%);
- the docs: `architecture.md`, `building-blocks.md`, `data-flows.md` and `scenarios.md`. The
  data-flows change checklist also says the weights are changed in `score_job()`;
- `.github/copilot-instructions.md` and the `test_scoring.py` docstring/comments.

The sub-score values are also written out in `building-blocks.md` and `scenarios.md`.

If only the code changed, the digest would describe a formula it no longer uses.

The scorer is shared. In one daily run it scores rows in up to four separate steps:
- the score-and-pool stage (`pool_jobs.py`, merit-based pool per ADR-0003);
- the rank stage (`rank_jobs.py`);
- the validation loop's re-rank;
- the re-rank after the second pass.

The scoring configuration therefore decides both which rows reach ranking and their final order.

## Value Propositions

### User Value
The maintainer can tune how much distance, language and role fit count, and how each of them is
scored, by editing one JSON file with no code change. The digest always states the weights
actually used.

### Technical Value
Removes duplicated magic numbers. Pool selection and final ranking provably use the same scoring
configuration. Follows the established pattern of the position-filter and source-registry configs:
a declarative file, load-time validation, and CI validation.

## Goals

- The three formula weights are read from a JSON config file. Changing them changes scores on the
  next run with no code change.
- The distance-to-score tiers (including the unknown-distance score), the language scores and the
  role-fit levels are read from the same file, with the same no-code-change property.
- Every scoring step in a run uses the same configured values.
- The digest header and Top-15 caption show the configured weights, not fixed text.
- An invalid scoring file stops the run with a clear error and fails CI on the pull request that
  introduces it. A valid change passes CI without editing any test.
- With the shipped default values, every score is identical to today.

## Constraints

- **Fail loud on invalid config:** follows the position-filter and `sources.json` precedent
  (load-time `ValueError`). CI already runs on `.github/config/**` changes.
- **Deterministic ranking** is preserved: the same input plus the same config gives the same
  output.
- The score scale [1.0, 5.0] and its clamp stay as they are.
- **Sibling PRDs keep their own constraints:**
  - `it-role-classification` states "ranking formula unchanged";
  - `job-ad-location-accuracy` states "ranking formula and distance tiers unchanged".

  This PRD keeps both true by shipping today's values as defaults. Changing the values is a
  maintainer decision made later in the config file.
- Team delivery model per [shared.md](../../custom-extensions/shared.md): PRs ≤200 changed lines AND
  ≤3 files, and documented invariants are reconciled in the same PR.

## Anti-Goals

- Not adding new formula components (e.g. salary) or removing existing ones. Not adding new
  sub-score outcomes: the set of distance tiers can be edited, but no new kinds of outcome such as
  an "out of geography" score.
- Not moving *how* a row is classified into this file. The role-classification **term lists** stay
  in `position_filter.json`. The Vienna origin, geocoding behaviour and language detection stay in
  code. Only the numeric values move.
- Not changing any default value in this PRD.
- Not a UI. Editing happens in the repository file.

## Solution

A dedicated, validated scoring config file, `.github/config/scoring.json`. Its loader follows the
existing `position_filter.py` pattern:
- the path can be overridden by an environment variable;
- the file is loaded and validated eagerly when the scorer is imported;
- any problem raises a `ValueError` whose message names the file and the problem.

The file holds four sections:
1. **weights**: location, language, IT relevance;
2. **distance tiers**: ordered `(max distance km → score)` entries, a score for beyond the last
   tier, and a score for unknown distance;
3. **language scores**: en, de, other;
4. **role-fit levels**: one value per existing outcome of the role-fit scorer.

The scorer reads every number from the loaded config. The digest renders its header and caption
from the weights used in the run. Docs say "configured in `scoring.json` (defaults …)".

**Validation rules** (unknown keys and missing keys are rejected in every section):
- **Weights:** numeric (booleans rejected), non-negative, sum to 1.0 ± 0.001. A weight of 0 is
  allowed and switches that component off.
- **Every sub-score value** is numeric (not boolean) and within [1.0, 5.0]. With the weight rule,
  this keeps the raw score inside [1.0, 5.0].
- **Distance tiers:**
  - at least one tier;
  - distance limits are positive and strictly increasing;
  - scores never increase as distance increases. The beyond-last-tier score is ≤ the last tier's
    score, so a closer posting never scores lower than a farther one.
  - The unknown-distance score is unconstrained within [1, 5].
- **Language scores:** within [1, 5] only. No ordering is enforced because the preference between
  languages is the maintainer's tuning choice.
- **Role-fit levels:**
  - each leadership level (IT/software leadership, engineering leadership) must be strictly
    greater than each individual-contributor level (IT IC, engineering IC). This keeps the
    documented invariant "any leadership title outranks every individual-contributor title on this
    axis".
  - the excluded/non-IT level must be ≤ every other level.

**Scope:**
- Reuses:
  - the `position_filter.py` loader shape (env-overridable path, path-prefixed `ValueError`,
    unknown-key rejection, eager load) and its test style (valid base config plus bad-config
    files);
  - the `tests.yml` `.github/config/**` trigger and its guard test;
  - the fail-loud workflow ordering (Score + pool and Rank are not continue-on-error, and the digest
    step has no `if: always()`);
  - the failure-notify workflow.
- Requires new:
  - `scoring.json` with today's values as defaults;
  - the loader and its validation;
  - wiring of `score_job` and the three sub-score functions to the config;
  - tests that inject default values instead of reading the shipped file, so a valid config change
    passes CI, plus a golden test that pins today's scores for the defaults;
  - digest rendering of the configured weights, with a test;
  - reconciliation of the stale comments and docs listed in the Problem section.
- Integration points:
  - `scoring.py` (all scoring steps);
  - `rank_jobs.py` (stale comment; possibly records the weights used in its output);
  - `create_issue.py` (digest text);
  - `test_scoring.py` and `test_rank_jobs.py` (decoupling pinned values);
  - `test_create_issue.py`;
  - docs `architecture.md`, `building-blocks.md`, `data-flows.md`, `scenarios.md`;
  - `.github/copilot-instructions.md`.

How the digest learns the weights is decided in `specify-task`. One option is that rank records
them in its output, which passes through AI enrichment unchanged. The other is that the digest
loads the same file. The exact file shape and key names are also decided in `specify-task`.

**External schemas/contracts:** none. The config is internal to this repository and no external
schema applies.

**Rationale:**
- The architecture already chose this pattern twice (`sources.json` and `position_filter.json`): a
  declarative file per concern, a fail-loud loader, and CI on config changes. A dedicated file
  keeps scoring separate from role rules. A weights typo then fails at the first scoring stage, not
  at scraping (`scrape_jobs.py` loads `position_filter.json`).
- Uses only standard-library JSON, with no new dependency. It meets the explicit "JSON file, no
  code change" request, and a config-only PR is still reviewed and validated in CI.

**Estimated complexity:** L. Each change is small, but the ≤200-line / ≤3-file PR rule gives about
**4 stories and 9–12 PRs**. Assumed: docs count toward the file limit, since `shared.md` exempts
only generated/lock files and `.sdlc/`.
1. **Weights + digest** (3–4 PRs):
   - loader, `scoring.json` and loader tests, not yet wired;
   - wire the weights, decouple the pinned tests, update the data-flows checklist;
   - digest renders the weights, with a test (one or two PRs depending on the spec choice above);
   - remaining docs (`architecture.md`, `building-blocks.md`, `copilot-instructions.md`).
2. **Distance tiers** (2 PRs): validation section with tests; then wiring, test decoupling
   (`test_scoring.py`, `test_rank_jobs.py`) and docs.
3. **Language scores** (2 PRs): same split.
4. **Role-fit levels** (2 PRs): same split. Sequenced after `it-role-classification` changes the
   role-fit scorer (see Dependencies).

## Business Acceptance Criteria

**BAC-1 — Default configuration reproduces today's scores:**
Given the scoring file ships with weights location 0.35, language 0.35 and IT relevance 0.30, and
with today's distance tiers, unknown-distance score, language scores and role-fit levels,
When the pipeline scores a fixed set of postings,
Then every posting's score and the shortlist order are identical to the release before this change.

**BAC-2 — A weights-only change re-ranks the next run:**
Given the maintainer merges a change to only the scoring file that sets the weights to 0.20 / 0.30 /
0.50,
When the next daily run executes,
Then scores reflect the new weights, and a strong-role-fit posting farther from Vienna can now
outrank a weaker-fit nearby one. No Python file was changed.

**BAC-3 — Every scoring step in a run uses the same configuration:**
Given non-default values in the scoring file,
When one run scores postings for the candidate pool, the shortlist and the post-second-pass
re-rank,
Then the same posting receives the same score at every step.

**BAC-4 — Digest states the weights used:**
Given weights 0.20 / 0.30 / 0.50,
When the digest is published,
Then its header and its Top-15 caption both read "distance 20% · language 30% · IT relevance 50%".
With the default weights both read "distance 35% · language 35% · IT relevance 30%", as today.

**BAC-5 — Invalid file stops the run:**
Given a scoring file that is not valid JSON, misses a value, has an unknown key, or has a negative,
non-numeric or true/false value,
When the daily run executes,
Then it stops before any posting is scored, with an error naming the file and the problem. No digest
is published, and the maintainer receives the usual "[DACH Jobs] Workflow failure" issue.

**BAC-6 — CI rejects an invalid change:**
Given a pull request that changes only the scoring file and makes it invalid,
When CI runs,
Then the check fails with a message naming the file and the problem.

**BAC-7 — CI accepts a valid change:**
Given a pull request that changes only the scoring file to different valid values (for example
weights 0.20 / 0.30 / 0.50, or a language score of 4.0 for German),
When CI runs,
Then the check passes without any test being edited.

**BAC-8 — Weights must add up to 100%:**
Given weights 0.40 / 0.40 / 0.40,
When the run or CI loads the file,
Then it is rejected with a message stating the actual total (1.20) and that it must be 1.00.

**BAC-9 — A component can be switched off:**
Given weights location 0.00, language 0.50, IT relevance 0.50,
When the run executes,
Then a posting's distance no longer changes its score, and the digest shows "distance 0%".

**BAC-10 — Distance tiers change the location score:**
Given the maintainer changes the score for postings within 25 km of Vienna from 5.0 to 4.5,
When the next run executes,
Then a posting in Vienna gets location score 4.5 and its overall score changes accordingly. No
Python file was changed.

**BAC-11 — Inconsistent distance tiers are rejected:**
Given distance tiers where a farther tier scores higher than a closer tier, or where distance limits
are not increasing,
When the run or CI loads the file,
Then it is rejected with a message naming the offending tier.

**BAC-12 — Language scores change the language component:**
Given the maintainer changes the German language score from 3.0 to 4.0,
When the next run executes,
Then a German-language posting's score reflects 4.0 and every other posting is unaffected. No
Python file was changed.

**BAC-13 — Role-fit levels change the role-fit component:**
Given the maintainer changes the engineering-leadership level (e.g. "Head of Engineering") from 4.0
to 4.5,
When the next run executes,
Then postings with such titles score higher by that amount times the IT-relevance weight. Other
role-fit levels are unaffected. No Python file was changed.

**BAC-14 — Role-fit levels that break the leadership-first rule are rejected:**
Given role-fit levels where an individual-contributor level is equal to or higher than a leadership
level, or where the excluded/non-IT level is higher than another level,
When the run or CI loads the file,
Then it is rejected with a message naming the conflicting levels.

**BAC-15 — Sub-scores outside the score scale are rejected:**
Given any distance, language or role-fit score below 1.0 or above 5.0,
When the run or CI loads the file,
Then it is rejected with a message naming the value and the allowed range [1.0, 5.0].

## Dependencies

**Upstream:**
- No external systems.
- Internal prerequisites already on `main`: the position-filter loader pattern, the `tests.yml`
  `.github/config/**` trigger and its guard test, the fail-loud workflow ordering, and the
  failure-notify workflow. All are owned by this repository's maintainer.

**Downstream:**
- **Scoring steps that consume the config:** `pool_jobs.py` and `rank_jobs.py`, including the
  validation loop's rank re-run and the second-pass re-rank. Changing any value also changes
  **which rows enter the candidate pool** (ADR-0003), not just their order.
- **The digest** (`create_issue.py`).
- **The ranked/enriched JSON files** may gain a field that records the weights used. This is
  additive. Assumed: the job-data artifacts have no consumers beyond debugging (7-day retention).
- **Docs and `.github/copilot-instructions.md`.**
- **Sibling PRDs editing the same code:**
  - **`it-role-classification` (draft):** changes how titles are classified, through the
    position-filter terms used by the role-fit scorer. If it adds, removes or renames a role-fit
    outcome, the role-fit section of `scoring.json` must change with it. **Sequencing:** run the
    role-fit-levels story after that PRD's scorer changes merge, or agree the set of outcomes
    first.
  - **`job-ad-location-accuracy` (draft):** changes the *input* to the distance score. If it
    introduces an "out of geography" outcome that needs its own score, that becomes a new
    distance-section key. **Sequencing:** the distance-tiers story should merge first or rebase
    onto it; both are small PRs touching `_distance_to_score` and its tests.

**Cross-repo / deployment:**
- None. Everything lives in this repository: config, code, tests (`tests.yml`, pytest under
  `.github/tests/`) and workflow.
- No secrets, environment variables or other repositories are needed. The loader's path-override
  environment variable is used only in tests.

## Risk Analysis

| Risk | Likelihood (L/M/H) | Impact (L/M/H) | Mitigation |
|------|---------------------|-----------------|------------|
| A valid config-only PR fails CI because existing tests pin the shipped values (weights and sub-scores in `test_scoring.py` and `test_rank_jobs.py`) | H if not addressed | M | Tests inject default values through the loader's path override or explicit config. Add a golden test for the defaults. Covered by BAC-7. |
| Merge conflicts or semantic drift with `it-role-classification` (role-fit outcomes) and `job-ad-location-accuracy` (distance input / out-of-geography) | M | M | Sequence the role-fit story after it-role-classification's scorer change. Merge or rebase the distance story with job-ad-location-accuracy. Rejecting unknown keys forces any new outcome to be added to the config deliberately. |
| A config change reshapes the candidate pool, not just the order, which the maintainer may not expect | M | M | State this in `scenarios.md` and the data-flows checklist. The digest's per-family pool-contribution table shows the effect. |
| Digest text diverges from the weights actually used | M | M | Render from the run's weights. Test default and custom weights (BAC-4). |
| JSON `true`/`false` accepted as a number (Python treats booleans as integers) | M | L | Reject booleans explicitly. Include in BAC-5 tests. |
| Validation too strict for a legitimate tuning (e.g. maintainer wants German above English, or flatter tiers) | L | M | The rules enforce only range, distance monotonicity and leadership above IC. Language ordering is deliberately not enforced. |
| Display rounding (e.g. 0.333 ×3 shown as 33% each, total 99%) | L | L | Display precision decided in spec (e.g. one decimal place when a value is not a whole percent). |
| Delivery spans many PRs (9–12) under the 3-file rule; stacked-PR mistakes could orphan a change | M | M | Use branch by abstraction (loader first, wiring next). Follow the `shared.md` retarget/rebase rules and confirm each change is on `origin/main`. |
| A direct push to `main` introduces an invalid file | L | M | `tests.yml` also runs on push to `main`. The nightly run fails loudly (BAC-5) and the failure issue is opened. |

## Open Decisions

- [x] **Must the weights sum to 1.0?** Decided 2026-11-12: yes. Weights are non-negative decimals
  summing to 1.0 ± 0.001, and 0 is allowed to switch a component off. Anything else is rejected
  (BAC-8, BAC-9).
- [x] **Where the weights live:** decided 2026-11-12: a new dedicated `.github/config/scoring.json`
  with a loader following the position-filter pattern (not a section in `position_filter.json`).
- [x] **Make the sub-scores configurable too?** Decided 2026-11-12 (the user moved it into scope):
  yes. Distance tiers (including unknown distance), language scores and role-fit levels move into
  `scoring.json`, validated as described in Solution (BAC-10 to BAC-15). The classification term
  lists stay in `position_filter.json`.
- [x] **Docs:** decided 2026-11-12: docs state the values are "configured in `scoring.json`
  (defaults 0.35/0.35/0.30)", and likewise the default sub-score values. Docs are updated in the
  same PRs that make them stale. They are not generated from the config.
- [ ] **Role-fit outcomes after it-role-classification:** whether that PRD adds, removes or renames a
  role-fit outcome. This determines the final key set of the role-fit section. Owner: maintainer,
  at `plan-prd` sequencing.
- [ ] **Out-of-geography distance outcome:** whether `job-ad-location-accuracy` needs a separate
  score for out-of-geography postings, or excludes them before scoring. If it needs a score, that
  PRD adds the key (new outcomes are an Anti-Goal here). Owner: maintainer, at `plan-prd`.

## References

_User input (verbal), split from the 2026-11-12 request:_

- [Digest #154 (2026-11-11): header showing the hard-coded formula text](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/154)

_Context:_

- [scoring.py `score_job`](../../../.github/scripts/scoring.py)
- [create_issue.py: digest header/caption text](../../../.github/scripts/create_issue.py)
- [Position-filter config (precedent for an editable, validated config)](../../../.github/config/position_filter.json)
- [ADR-0003: Merit-based ranking pipeline (pool uses the shared scorer)](../../../docs/adrs/ADR-0003-merit-based-ranking-pipeline.md)
- [Predecessor plan: it-leadership-search-yield (Story 1 config loader, Story 10 CI validation)](../it-leadership-search-yield/plan.md)

_Added during refinement:_

- [position_filter.py: loader + load-time validation (pattern to mirror)](../../../.github/scripts/position_filter.py)
- [test_position_filter_config.py: config test pattern](../../../.github/tests/test_position_filter_config.py)
- [test_scoring.py: tests that pin today's weights and sub-scores](../../../.github/tests/test_scoring.py)
- [tests.yml: CI trigger on `.github/config/**`](../../../.github/workflows/tests.yml)
- [Daily workflow (scoring steps, fail-loud ordering)](../../../.github/workflows/dach-exec-job-alerts.yml)
- [Failure-notify workflow (opens the failure issue)](../../../.github/workflows/dach-exec-job-alerts-failure-notify.yml)
- [rank_jobs.py (stale "30%" language comment)](../../../.github/scripts/rank_jobs.py)
- [ADR-0002: No synthetic fallback for external resources (fail-loud policy)](../../../docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md)
- [Sibling PRD: it-role-classification](../it-role-classification/prd.md)
- [Sibling PRD: job-ad-location-accuracy](../job-ad-location-accuracy/prd.md)
- [Docs: scenarios.md Scenario 2 (business rules for the score)](../../../docs/scenarios.md)
- [Docs: data-flows.md "Changing the ranking formula or filters"](../../../docs/data-flows.md)

## Consistency Notes

All code references are to `origin/main` at `4b37e20` (2026-11-12).

**Confirmed (code):**
- The formula is `raw = 0.35 * ls + 0.35 * lang + 0.30 * focus`, then
  `round(max(1.0, min(5.0, raw)), 1)` (`scoring.py:327-328`). It is also written in the module
  docstring (L5) and in the comment at L325-326.
- The sub-scores are hard-coded:
  - distance tiers and unknown distance 1.8 (`scoring.py:227-242`; 2.4 before job-ad-location-accuracy F1);
  - language 5.0/3.0/1.2 (`scoring.py:28-30`, used at L273-278);
  - role-fit levels with seven outcomes, of which two share 1.0 (`scoring.py:296-318`).

  Every sub-score is already within [1.0, 5.0], so with non-negative weights summing to 1.0 the
  clamp never applies.
- The leadership-first rule is documented in the role-fit scorer's docstring and comments
  (`scoring.py:285-287, 306, 311`). It becomes the BAC-14 validation rule.
- The digest percentages are hard-coded in `create_issue.py` at L297 (header), L333-334 (comment)
  and L350 (caption). No test asserts this text: `test_create_issue.py` only checks there is no
  salary term.
- `rank_jobs.py:419-420` says language is "weighted at 30%". This is wrong; it is 35%.
- Only `pool_jobs.py:23` and `rank_jobs.py:25` import the scorer. No other script uses the
  sub-score functions or constants. `scrape_jobs.py:28` imports `position_filter`, not `scoring`.
- The scorer runs in separate processes per run:
  - Score + pool (workflow L125);
  - Rank (L147);
  - the validation loop's rank subprocess (`test_scraper_loop.py:175`);
  - Re-rank after second pass (L242).

  No step sets a config-path override. Assumed: every step therefore reads the same checked-out
  file (BAC-3).
- **Fail-loud path:**
  - the Score + pool step is not continue-on-error (workflow L122-125);
  - the digest step has no `if: always()` (L262-266);
  - a failed run opens a "[DACH Jobs] Workflow failure" issue (`dach-exec-job-alerts-failure-notify.yml`
    L15, L30).

  An invalid file loaded at import therefore stops the run at Score + pool, after scraping, with no
  digest (BAC-5). The validation loop retries scraping when rank fails (`test_scraper_loop.py:183-186`),
  but it is not reached because Score + pool fails first.
- **Loader precedent** (`position_filter.py:18-105`): env-overridable path, object check,
  unknown-key rejection, typed/non-empty checks, path-prefixed `ValueError`, eager load at import.
  Its tests use a valid base config plus bad-config files in `tmp_path`
  (`test_position_filter_config.py:18-80`).
- **Tests pin today's values:**
  - `test_scoring.py:412-421` pins scores 3.7 and 1.6 for the default weights;
  - L156 assumes the weights sum to 1;
  - L175 assumes a positive language weight;
  - L68-148 and L186-198 pin the sub-score values;
  - `test_rank_jobs.py:496-520` pins the ≤25 km score 5.0.

  A valid config-only PR would fail CI today. This is why BAC-7 exists.
- `create_issue.py` reads `jobs_enriched.json`, else `jobs_ranked.json` (L19-20). `ai_enrich.py`
  passes all top-level keys of the ranked file through (L91 → L111).

**Confirmed (config/CI):** `.github/config/**` is in both the push (L9) and pull_request (L16)
paths of `tests.yml`, guarded by `test_ci_config_trigger.py`, so a config-only PR is validated (BAC-6
and BAC-7 need no new trigger). The earlier attribution of this trigger to "PR #143" was not
verified.

**Confirmed (docs):** the formula is written out in `architecture.md:81`, `building-blocks.md:87`,
`data-flows.md:51` and `scenarios.md:66`. The data-flows change checklist (L131) points weights to
`score_job()`. Sub-score values appear in `building-blocks.md:89-90` and `scenarios.md:67-69`. The
formula is also in `.github/copilot-instructions.md:43`. No doc-generation tooling exists in the
repository.

**Confirmed (dependencies):** the recommended approach needs no new technology (standard-library
`json`, existing pytest and Actions), so no CIG compliance check is required. A CIG check was
attempted only for a rejected alternative that would have added a JSON-Schema library; permission
was denied, which does not affect the selected solution.

**Business-flow impact (`docs/scenarios.md`, Scenario 2):** the rules "Score = 0.35·location +
0.35·language + 0.30·IT-relevance", "Location score … ≤25km→5.0 … >900km→1.8",
"Language: en=5.0, de=3.0, other=1.2" and "Role fit: mgmt+IT=5.0 … non-IT=1.0" become "configured in
`scoring.json` (defaults …)". The pool uses the scorer (ADR-0003), so any value change also changes
which rows reach ranking.

**Interaction (Confirmed, sibling PRD texts):**
- `it-role-classification` (draft) keeps "ranking formula unchanged" and defers the weights to this
  PRD. It changes role classification, which feeds the role-fit levels.
- `job-ad-location-accuracy` (draft) keeps "ranking formula and distance tiers unchanged" and
  changes the distance input.
- `standardized-job-location` and `it-leadership-search-yield` also stated "ranking formula
  unchanged".

All of these still hold, because this PRD ships today's values as defaults (BAC-1). Sequencing is
covered under Dependencies.

**Sizing (Assumed):** the start-prd estimate of 1–2 stories assumed weights only. With sub-scores in
scope and the ≤3-file PR rule, the estimate is about 4 stories and 9–12 PRs (see Solution). The user
asked for a PRD rather than `specify-task` to keep traceability (2026-11-12).
