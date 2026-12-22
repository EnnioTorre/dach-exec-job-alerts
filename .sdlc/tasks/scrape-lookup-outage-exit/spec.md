---
id: spec-scrape-lookup-outage-exit
status: specified
created: 2026-12-22
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 15"
---

# Specification: Scrape exits with a distinct code on a lookup outage

## Context

`scrape_jobs.py` calls `normalize_location` (via `_normalize_locations` and
`_enrich_locations`). Since Story 10 a persistent Nominatim failure raises
`scoring.GeocodeUnavailable` (ADR-0002) instead of fabricating a place. In the scrape
stage this escapes `main` as an unhandled traceback with exit code 1, so the validation
loop cannot tell an outage from an ordinary bad pass. `rank_jobs.py` already maps the
error to exit code 3 (`EXIT_GEOCODE_UNAVAILABLE`) with a `GEOCODE_UNAVAILABLE:` stderr line.

This story gives the scrape stage the same contract so Story 16 can stop retrying on it.

**Value (from the plan):** enabler for S16, BAC-18.

**BAC:** BAC-18 (scrape path).

**Complexity:** S.

**INVEST re-check:** I✓ — Stories 10 and 14 are merged; V(enabler→S16); E✓ — `rank_jobs._cli`
and `main` in `scrape_jobs.py` were inspected; S:S — one script and its tests; T✓ — offline
with a mocked raising lookup.

## Dependencies

- **Blocked by:** none (Stories 10 and 14 are merged).
- **Blocks:** Story 16.
- **Independently deployable:** Yes. Without S16 the loop still fails the run, now with a recognisable code.

## Architecture Approach

1. In `.github/scripts/scrape_jobs.py` define `EXIT_GEOCODE_UNAVAILABLE = 3` locally.
   Importing it from `rank_jobs` would create a cycle (`rank_jobs` imports `scrape_jobs`).
2. Import `GeocodeUnavailable` from `scoring` and add `_cli()` mirroring `rank_jobs._cli`:
   call `main()`, and on `GeocodeUnavailable` print `GEOCODE_UNAVAILABLE: {exc}` to stderr
   and `raise SystemExit(EXIT_GEOCODE_UNAVAILABLE) from exc`. The `__main__` guard calls `_cli()`.
3. Do not add any `except` in `_normalize_locations` or `_enrich_locations` that would swallow
   the error. Parsers still never raise for fetch/parse errors.
4. The `Scrape jobs` workflow step is not `continue-on-error`, so exit 3 fails the job there and then.

## Files to Modify / Create

| File Path | Change Description | Purpose |
|---|---|---|
| `.github/scripts/scrape_jobs.py` | Add `EXIT_GEOCODE_UNAVAILABLE`, `_cli`, and call it from `__main__` | Distinct exit code on a lookup outage |
| `.github/tests/test_scrape_jobs.py` | Tests for the three CTs below | Verify BAC-18 scrape path |

No workflow, `rank_jobs.py`, `locations.py` or config change; within the 200-line / 3-file limit.

## Data and Contract Mappings

| Scenario | Behaviour |
|---|---|
| `normalize_location` raises `GeocodeUnavailable` during scrape | stderr `GEOCODE_UNAVAILABLE: <msg>`, exit code 3, no raw file written for that run |
| Any other exception | Unchanged (traceback, exit 1) |
| No outage | Exit 0, output unchanged |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|---|---|---|---|---|
| `test_scrape_exits_3_on_location_outage` | CT / Functional | `_cli()` with a `main` whose lookup raises `GeocodeUnavailable` exits with code 3 and writes `GEOCODE_UNAVAILABLE:` to stderr | Outage indistinguishable from a bad pass | BAC-18 |
| `test_location_outage_not_swallowed_by_enrichment` | CT / Functional | `_normalize_locations` and `_enrich_locations` let `GeocodeUnavailable` propagate | A new `except` hiding the outage and shipping fabricated places | BAC-18 |
| `test_scrape_exit_code_matches_rank` | CT / Non-Functional | `scrape_jobs.EXIT_GEOCODE_UNAVAILABLE == rank_jobs.EXIT_GEOCODE_UNAVAILABLE` | The two copies drifting apart | BAC-18 |

Tests mock `normalize_location`/`main`; no live HTTP or geocoding is permitted.

## Blast Radius

- **Direct files:** `scrape_jobs.py` and `test_scrape_jobs.py`.
- **Producers/consumers:** the workflow's `Scrape jobs` step and `test_scraper_loop.py`, which sees exit 3
  instead of 1 on an outage (acted on in Story 16).
- **External calls:** none added.
- **Regression risk:** a non-outage error mapped to 3. Mitigated by catching only `GeocodeUnavailable`.

## Security Surface

- **New attack surface:** none.
- **Untrusted input:** the message comes from our own lookup error text; it is written to stderr only.

## Out of Scope

- Validation-loop handling of exit 3 (Story 16).
- Changes to `rank_jobs.py`, `locations.py`, the workflow or the budget (Story 17).
