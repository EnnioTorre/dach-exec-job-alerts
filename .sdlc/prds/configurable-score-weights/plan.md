---
id: plan-configurable-score-weights
status: planned
created: 2026-12-29
parent: ./prd.md
prd: ./prd.md
---

# Plan: Configurable Ranking Weights and Sub-Scores

## Outcome and baseline

Implement the [refined PRD](prd.md) without changing default scores, role
classification, geocoding, score rounding/clamping, pool policy or job-data
schemas. Main baseline: `66837f0`. All 15 BACs remain in scope.

The config affects candidate admission to the merit-based pool as well as final
ordering. Pool, initial rank, validation-loop rank, second-pass rank and final
own-ad publication re-score must use identical configuration.

No runtime implementation is included in this planning PR. Next action:
specify and implement Story 1, then deliver the dependent slices below.

## Decisions resolved from current code

- Seven existing role outcomes remain: IT leadership, engineering leadership,
  IT IC, engineering IC, management-only, no signal and excluded/non-IT.
  The last two have distinct keys even though both default to 1.0.
- `rank_jobs.py` and `digest_validation.py` exclude out-of-geography rows.
  No additional scoring outcome is introduced.
- Add `scoring_config.py`, following the position-filter loader convention.
  `SCORING_CONFIG` overrides its path for isolated tests. Production steps use
  the same repository file; no workflow override is introduced.
- Use one eagerly loaded configuration shared through the scorer in each
  process. Publication imports it too. Render weights from that configuration,
  not from ranked artifacts. No metadata propagation through AI is necessary.
- Load errors, including missing/unreadable files, malformed JSON and invalid
  values, raise path-prefixed `ValueError`. Reject non-finite numbers, booleans,
  duplicate JSON keys, and missing/unknown keys.
- Preserve the PRD's sum tolerance of 0.001; do not silently renormalize weights.
  Display integer percentages without decimals, otherwise sufficient decimal
  precision to describe the configured value without rounding to a different
  weight. Reuse one formatter for header and caption.
- Preserve the PRD's explicit choice allowing unknown-distance scores anywhere
  within [1, 5]. Defaults retain 1.8. Document that intentional tuning may
  override the default unknown-distance/farthest-band preference.
- Fixture-based regression tests pin explicit default configurations, not the
  editable shipped file. Separately validate the real shipped config.
- Current team limits: each implementation PR <=200 changed lines and <=3
  code/config/test files; docs lines count, docs files and SDLC trail are exempt.
  Split further at specification if measured changes exceed either limit.

## Proposed config contract

Exact syntax is fixed in Story 1's spec before implementation:

- `weights`: `location`, `language`, `it_relevance`.
- `distance`: `tiers` of `max_km`/`score`, `beyond`, `unknown`.
- `language`: `en`, `de`, `other`.
- `role_fit`: `it_leadership`, `engineering_leadership`, `it_ic`,
  `engineering_ic`, `management_only`, `no_signal`, `excluded`.

Ship 0.35/0.35/0.30 weights; distance limits 25/100/250/450/700/900 with scores
5.0/4.7/4.2/3.5/2.8/2.2, beyond and unknown 1.8; language 5.0/3.0/1.2; role
levels 5.0/4.0/2.5/2.0/1.5/1.0/1.0. Validation follows the PRD, including
strict leadership-vs-IC ordering and excluded <= every other role level.

## Delivery stories

All stories are independently deployable: preparatory loader slices are unused
by production until validation is complete; subsequent wiring preserves defaults.
Dependencies express real prerequisites and shared-file ordering, not sprint order.
INVEST uses the team's reading; N is satisfied by the PRD's outcome-based BACs.
Each listed test is a required implementation/specification target, not a claim
that it already exists. CT = component, SIT = integration, UAT = acceptance.

### S1: Introduce the scoring config contract and weight validation

- Slug: `scoring-config-weights-loader`; size M; no dependency.
- Value: enabler -> S4/BAC-2, editable weights with actionable validation.
- Files: new `scoring_config.py`, `scoring.json`, `test_scoring_config.py`.
- Load the complete section shape and defaults, validate weights and reject
  malformed/duplicate JSON, missing/unknown keys, invalid/non-finite numbers.
  Do not import this loader into production scoring yet.
- Tests (CT/functional): `test_weights_valid_and_zero_component` -> BAC-8/9;
  `test_invalid_weights_name_path_and_total` -> BAC-5/8;
  `test_config_shape_and_json_errors` -> BAC-5.
- Risk: a typo or boolean accepted as a weight. INVEST: I pass; V enabler;
  E pass; S M; T pass.

### S2: Validate configurable distance tiers

- Slug: `scoring-config-distance-validation`; size M; depends on S1.
- Value: enabler -> S5/BAC-10, safe distance tuning without inverted preference.
- Files: `scoring_config.py`, `test_scoring_config.py`.
- Validate nonempty tiers, positive strictly increasing limits, nonincreasing
  scores, beyond <= last score, finite values and score ranges.
- Tests (CT/functional): `test_distance_tier_order_and_bounds` -> BAC-11/15;
  `test_unknown_distance_range_without_order_constraint` -> BAC-15.
- Risk: farther jobs receive higher location scores accidentally.
  INVEST: I pass; V enabler; E pass; S M; T pass.

### S3: Complete language and role-level validation

- Slug: `scoring-config-language-role-validation`; size M; depends on S2.
- Value: enabler -> S6/S7, preserving safe sub-score outcomes.
- Files: `scoring_config.py`, `test_scoring_config.py`.
- Validate all language/role keys and ranges, leadership strictly above both IC
  levels, excluded <= all levels; allow either language preference.
- Tests (CT/functional): `test_language_values_allow_custom_preference` -> BAC-12/15;
  `test_role_ordering_and_excluded_bounds` -> BAC-14/15.
- Risk: numeric tuning breaks leadership-first semantics.
  INVEST: I pass; V enabler; E pass; S M; T pass.

### S4: Wire configured weights and isolate weight regression tests

- Slug: `scoring-config-weighted-formula`; size M; depends on S3.
- Value: user -> BAC-1/2/9, change ranking balance with JSON only.
- Two required small PRs: first prepare default fixtures in `test_scoring.py`
  and `test_rank_jobs.py` plus `test_pool_jobs.py`, covering existing behavior only; then atomically
  change `scoring.py`, `create_issue.py` and `test_create_issue.py`.
- Eagerly import validated config, replace formula constants, preserve round and
  clamp, and render both digest weight statements from a shared scorer helper
  in the same activation PR. Never ship configured scoring with fixed digest text.
  Explicit default fixtures let valid shipped weight changes pass CI.
  Reconcile weight invariants in directly related docs.
- Tests (CT/functional): `test_default_weight_scores_golden` -> BAC-1;
  `test_custom_weights_reverse_role_distance_order` -> BAC-2;
  `test_zero_location_weight_ignores_distance` -> BAC-9.
- Risk: configurable weights work but old tests reject legitimate edits.
  INVEST: I pass; V user; E pass; S M; T pass.

### S5: Wire distance scores and isolate distance regression tests

- Slug: `scoring-config-distance-tiers`; size M; depends on S4.
- Value: user -> BAC-10, tune proximity bands without changing geocoding.
- Files: `scoring.py`, `test_scoring.py`, `test_rank_jobs.py`; related docs.
- Read tiers, beyond and unknown from config. Preserve inclusive boundaries,
  coordinate-first resolution, blank/unknown handling and outage behavior.
- Tests (CT/functional): `test_configured_distance_boundaries` -> BAC-1/10;
  `test_distance_unknown_and_beyond_use_config` -> BAC-10;
  existing geocode/cache/outage tests retain explicit defaults.
- Risk: band edges or unknown coordinates change behavior unintentionally.
  INVEST: I pass; V user; E pass; S M; T pass.

### S6: Wire language sub-scores

- Slug: `scoring-config-language-scores`; size S; depends on S5.
- Value: user -> BAC-12, tune language preference without changing detection.
- Files: `scoring.py`, `test_scoring.py`; related docs.
- Two small PRs: prepare default-language fixtures in scorer/rank/pool tests,
  then activate scoring and isolate remaining digest golden-score assumptions.
- Preserve language normalization and backward-compatible function signatures.
  Decouple remaining language-value assumptions from shipped config.
- Tests (CT/functional): `test_custom_german_score_changes_only_german_rows`
  -> BAC-12; `test_language_defaults_and_other_mapping` -> BAC-1.
- Risk: tuning accidentally changes language classification.
  INVEST: I pass; V user; E pass; S S; T pass.

### S7: Wire existing role-fit outcome values

- Slug: `scoring-config-role-fit-levels`; size M; depends on S6.
- Value: user -> BAC-13, tune role-fit strength without changing role gates.
- Files: `scoring.py`, `test_scoring.py`; related docs.
- Replace numeric returns only; keep classification branches and configured term
  matching identical. Separate excluded and no-signal keys.
- Tests (CT/functional): `test_custom_engineering_leadership_level` -> BAC-13;
  `test_all_role_outcomes_default_golden` -> BAC-1.
- Risk: moving numbers also alters title relevance.
  INVEST: I pass; V user; E pass; S M; T pass.

### S8: Complete digest precision and custom-weight regressions

- Slug: `scoring-config-digest-weights`; size M; depends on S7.
- Value: user -> BAC-4/9, digest accurately explains the ranking formula.
- Files: `scoring.py`, `create_issue.py`, `test_create_issue.py`; related docs.
- Extend the shared formatter introduced atomically in S4 if required and finish
  text/comment reconciliation. Cover defaults, 20/30/50, zero and fractional
  percentages; both digest statements already use loaded weights after S4.
- Tests (CT/functional): `test_digest_configured_weights_header_and_caption`
  -> BAC-4; `test_digest_zero_and_fractional_weights` -> BAC-4/9.
- Risk: displayed formula diverges from actual scoring.
  INVEST: I pass; V user; E pass; S M; T pass.

### S9: Prove all scoring surfaces and config-only CI acceptance

- Slug: `scoring-config-pipeline-acceptance`; size M; depends on S8.
- Value: business -> BAC-3/5/6/7, safe repeatable config-only maintenance.
- Files: new `test_scoring_config_pipeline.py`, `test_ci_config_trigger.py`,
  `rank_jobs.py` (remove stale 30% comment); related docs.
- Offline subprocess tests use temporary config files and mocked external
  resources. Exercise pool, rank/loop/second-pass shared scoring and final
  `digest_validation.py` re-score on identical verified job evidence.
- Tests (SIT/functional): `test_all_scoring_surfaces_share_custom_config` -> BAC-3;
  `test_invalid_config_stops_before_scoring_and_publication` -> BAC-5;
  `test_real_config_is_valid_and_ci_triggered` -> BAC-6;
  `test_valid_config_only_variants_pass_regression_suite` -> BAC-7.
- Validate non-default weights, distance, language and role scores independently
  and combined using the real loader, not a substitute formula. Check the
  existing failure-notify/step guards; no live failure injection into production.
- Risk: a single overlooked scoring process still uses constants, or the full
  suite is coupled to editable defaults.
  INVEST: I pass; V business; E pass; S M; T pass.

## Dependency graph

```mermaid
graph TD
  S1[Weights loader] --> S2[Distance validation]
  S2 --> S3[Language and role validation]
  S3 --> S4[Weight wiring]
  S4 --> S5[Distance wiring]
  S5 --> S6[Language wiring]
  S6 --> S7[Role wiring]
  S7 --> S8[Digest weights]
  S8 --> S9[Pipeline and CI acceptance]
```

Shared-loader/scorer/test edits justify serial delivery. No dependency on
external services, a new package or unmerged sibling PRD.

## BAC coverage and acceptance

| BAC | Stories | Evidence |
|---|---|---|
| 1 | S4-S7, S9 | Explicit-default golden scores, boundary cases and shortlist order |
| 2 | S4, S9 | Custom weights change score/order with config only |
| 3 | S9 | Same verified posting across every scoring surface |
| 4 | S4, S8 | Both digest texts match loaded weights |
| 5 | S1-S3, S9 | Clear path errors; no score/digest; failure-notify guards |
| 6 | S9 | Real config validation and existing config-path CI trigger |
| 7 | S4-S9 | Full suite passes valid config-only variants, no test edits |
| 8 | S1 | Invalid total reports actual and required total |
| 9 | S1, S4, S8 | Zero component affects neither score nor misleading display |
| 10 | S2, S5 | Custom tiers, unknown/beyond and inclusive boundaries |
| 11 | S2 | Invalid distance ordering rejected |
| 12 | S3, S6 | German-only change leaves other languages unchanged |
| 13 | S3, S7 | Target role outcome changes only its component |
| 14 | S3 | Conflicting leadership/IC/excluded levels rejected |
| 15 | S2, S3 | Every score finite and within [1, 5] |

At S9 run the full existing suite against temporary valid changed configs,
including 20/30/50 weights and German 4.0. Do not modify or restore the
maintainer's real config during tests. Golden baselines must not assert that
the editable shipped file permanently equals defaults.

Final owner UAT: inspect a successful default digest and, if desired, authorize
a non-default live dispatch. Do not change production weights or publish test
digests without that decision. Offline exact-score/order/text evidence covers
the contract before any optional live tuning.

## Delivery controls and risks

- Each story begins with its own spec, named tests and measured PR budget.
  If too large, split the same story into deployable slices; do not relax limits.
- Update formula/sub-score statements in architecture, building blocks, data
  flows, scenarios and Copilot instructions in the PR that makes them stale.
- Keep new validation unused until S3 completes. Once enabled, invalid config
  must stop the run rather than defaulting silently.
- S4 atomically activates configured weights and matching digest text; S5-S7
  preserve that consistency. S8 completes display edge-case coverage.
- Numeric outcomes move; geocoding and role classification do not.
- No new dependencies, secrets, billing assumptions or external action items.

## Status

S1 is finalised on main via #361 (`6fe6896`).
See [its implementation record](../../tasks/scoring-config-weights-loader/finalisation.md).
S2 is finalised on main via #362 (`2debfb9`).
See [its implementation record](../../tasks/scoring-config-distance-validation/finalisation.md).
S3 is finalised on main via #363 (`6c70a82`).
See [its implementation record](../../tasks/scoring-config-language-role-validation/finalisation.md).
S4 is finalised on main via #364 (`51fb891`) and recovery #366 (`d4adba1`).
The original #365 merged into its feature base; #366 recovered the reviewed activation.
See [its implementation record](../../tasks/scoring-config-weighted-formula/finalisation.md).
S5 is finalised on main via #368 (`f1157c8`) and #369 (`13b76e9`).
See [its implementation record](../../tasks/scoring-config-distance-tiers/finalisation.md).
S6 is finalised on main via #372 (`cd0864e`) and recovery #374 (`00f0717`).
Original activation #373 merged into its feature base; #374 recovered it unchanged.
See [its implementation record](../../tasks/scoring-config-language-scores/finalisation.md).
S7 is finalised on main via #376 (`a7efdfb`) and #377 (`8e12ae6`).
Both were merged with merge commits; main contains the reviewed activation.
See [its implementation record](../../tasks/scoring-config-role-fit-levels/finalisation.md).
S8 is finalised on main via #379. See [its spec](../../tasks/scoring-config-digest-weights/spec.md).
S9 is implemented as one PR awaiting review/merge; see
[its spec](../../tasks/scoring-config-pipeline-acceptance/spec.md). The PRD is planned,
not accepted. Production weights and digest text now use the same scoring config;
distance tiers, beyond, unknown, language scores and role-fit values are also
wired.
