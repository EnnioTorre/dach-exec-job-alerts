---
id: spec-location-budget-warmup-input
status: complete
created: 2026-12-23
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 17"
---

# Specification: Location lookup budget knob and warm-up input

## Context and Value

The initial scrape has no explicit `LOCATION_GEOCODE_MAX`; the validation loop
inherits `RANK_GEOCODE_MAX=60`. A cold location cache can therefore exhaust the
lookup budget before all useful places are resolved. Story 10's versioned cache
and fail-loud behavior are merged.

**Value:** enabler for BAC-20 - give the cache sufficient lookup capacity and
let the maintainer perform a one-off warm-up.
**BAC:** BAC-20 (enabler), BAC-9.
**Complexity:** S.
**Dependencies:** Story 10 (merged). Story 16 is also merged.
**Independently deployable:** Yes.
**INVEST:** I - prerequisite merged; V - warm-up/coverage target; E - workflow,
cache and raw-text tests inspected; S - workflow, tests and operator docs;
T - exact env/input wiring plus mocked budget-vs-fetch behavior.

## Architecture Approach

1. Add optional `workflow_dispatch.inputs.location_geocode_max` as a string,
   default `""`. Empty or absent input means 150; `"400"` allows the one-off
   warm-up. Use the existing Actions input-to-env style; never interpolate this
   input into a shell command.
2. Set `LOCATION_GEOCODE_MAX: ${{ inputs.location_geocode_max || '150' }}` on
   both `Scrape jobs` and `Validate scraper loop`. The loop's child scrape
   inherits this environment. Scheduled runs also resolve to 150.
3. Keep `RANK_GEOCODE_MAX=60` on existing rank steps. Rank's re-normalization of
   AI-rewritten rows keeps the existing fallback. Do not add the location override
   at job/global scope or to `scrape_extra.py`, which does not normalize locations.
4. Preserve the single `actions/cache@v4` step, both cache paths, unique per-run
   key and restore prefix. No new cache version or reset: Story 10 owns the
   location-cache format.
5. Preserve HTTP/page-fetch caps, retry policy, location validation and fail-loud
   outages. This input changes only the existing location lookup budget.
   Existing invalid-integer handling remains unchanged: the reader falls back
   to 50 for nonnumeric input. Supply decimal integer values; no new
   input-validation policy is introduced.
6. Document in `docs/scenarios.md` and the implementation PR description:
   after Stories 10 and 17 merge, manually run the workflow on the shipped branch
   with `location_geocode_max=400` once, leave AI disabled unless intentionally
   enabled, verify successful cache saving, then return to scheduled/default 150.
   Do not launch the warm-up as part of implementation: it scrapes live sources
   and may publish an issue.

## Files to Modify

| File | Change |
|---|---|
| `.github/workflows/dach-exec-job-alerts.yml` | Dispatch input and two step-level location budget env entries |
| `.github/tests/test_workflow_location_budget.py` | Raw-text workflow tests and offline lookup-vs-page-fetch regression |
| `docs/scenarios.md` | Maintainer warm-up procedure and verification |

Within 200 changed lines and three code/test files. Follow raw-text conventions
from `test_workflow_pool_step.py`; do not add PyYAML or other tooling.

## Contracts and Verification

| Test | Type | Required assertions | BAC |
|---|---|---|---|
| `test_scrape_steps_set_location_geocode_max_150` | CT / Functional | Both named scrape/validation steps have the fallback-to-150 env expression; rank budgets remain 60; no global override or scrape-extra override | BAC-20 |
| `test_dispatch_input_overrides_location_budget` | CT / Functional | Optional string input defaults empty; both env entries reference it with fallback 150, so a supplied 400 overrides both; absent/scheduled input uses 150 | BAC-20 |
| `test_location_budget_is_lookups_not_page_fetches` | CT / Non-Functional | Mocked lookup budget accepts the configured value while destination-page cap, disabled-stage behavior and cache reuse still bound fetch counts; raising location budget does not grant extra page fetches | BAC-9 |

Also assert the single cache action and existing cache paths/key/restore-prefix
are unchanged. Mock HTTP and geocoding; do not run live scraping in tests.

## Operator Acceptance

BAC-20 remains an operational check, not proved by green workflow-text tests.
On the first scheduled run after successful warm-up (Story 14 is merged),
evaluate `uat_location_target_after_warmup` against the PRD's existing target.
Record run/digest evidence and actual unknown-region rate; a missing header
cannot be repaired by increasing the geocode budget.

## Security Surface and Blast Radius

No new credential or endpoint. The input is passed as environment data to the
existing integer budget reader, not executed. A warm-up increases bounded
geocoding traffic; existing throttling and outages still apply.

## Out of Scope

- LinkedIn header extraction (Story 18).
- Changing rank budgets, page-fetch limits, retry counts or cache format.
- Automatically performing warm-up or claiming BAC-20 met without run evidence.
