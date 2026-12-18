---
id: spec-location-lookup-fail-loud
status: complete
created: 2026-12-07
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 10"
delivered:
  - "#267"
  - "#264"
---

# Specification: Location lookups fail loud; cache is versioned

## Context

Story 9 (#261) added validated address lookups to `locations.py`, including a whole-query
classification lookup. Both ordinary and classification lookups currently treat transport/server
failures as `None`, which can be cached and published as unknown. The location cache is also a flat
unversioned mapping, so old or failure-derived entries cannot be distinguished from records written
under the current resolver contract.

Apply the existing ADR-0002 behavior used by `scoring.py`: retry transient service failures, then
raise the shared `scoring.GeocodeUnavailable` exception; keep legitimate misses, operator-disabled
lookups, and exhausted budgets as honest unknowns. Never cache a failed or unattempted lookup.
Version the persistent location cache so only the current cache schema is loaded.

This story covers BAC-17 and the rank-path portion of BAC-18. Scrape exit-code mapping and validation
loop no-retry handling remain in Stories 15 and 16. The Story 9 implementation is merged; its review
identified incomplete state-abbreviation aliases, which remain a separate follow-up and are not
silently treated as resolved here.

**Value (from the plan, unchanged):** user — a one-off timeout no longer hides a city for all later
runs; an outage stops the run instead of shipping wrong locations.

**BAC:** BAC-17, BAC-18 (rank path).

**Complexity:** M.

**INVEST re-check:** I✓ — Story 9 is merged and supplies the resolver paths; V(user), unchanged from
the plan; E✓ — the resolver, scoring retry behavior, cache, budget, and rank outage mapping were
inspected; S:M — one resolver, one cache envelope, focused tests and ADR update; T✓ — mocked tests
cover retry, failure, miss, cache-version, budget and rank-exit behavior.

## Dependencies

- **Blocked by:** `country-level-out-of-geo` (Story 9, merged in #261). It provides the validated
  restricted and whole-query lookup paths whose failures and cache entries this story changes.
- **Blocks:** Story 15, which needs the resolver's shared outage exception to map scrape failures to
  the pipeline's geocode-unavailable exit code; Story 17, which relies on the versioned cache for
  warm-up behavior.
- **Independently deployable:** Yes. Until Story 15, a scrape-stage outage fails the scrape step with
  a traceback, but remains loud.

## Architecture Approach

1. Use the same `GeocodeUnavailable` class as `scoring.py`; do not introduce a second exception type.
   The dependency direction must remain acyclic (`scoring.py` must not import `locations.py`).
2. Classify one lookup response as follows:
   - A `requests.RequestException`, HTTP 429, or HTTP 5xx is transient. Retry up to three total
     attempts, respecting at least one second between every request. After the final failure, raise
     `GeocodeUnavailable` with the original failure chained or represented in its message.
   - A malformed successful response (invalid JSON, non-list payload, or a result missing usable
     coordinates) is an unavailable response and follows the same retry-then-raise behavior.
   - HTTP 200 with an empty result list and non-429 HTTP 4xx responses are legitimate misses and
     return `None` without retry. Existing strict category/name/component validation remains
     unchanged; a valid response that fails that validation remains a miss.
3. Keep the existing location enable switch, request budget, cache lookup, and request parameters.
   A disabled lookup or exhausted lookup budget returns `None` without making a request and without
   adding a negative cache entry. Retries for one logical lookup count as one budgeted lookup, as
   they do in `scoring._geocode`.
4. Cache only completed lookups: validated records and legitimate misses. A transient failure,
   exhausted budget, or disabled lookup must not be cached as `None`. Subsequent attempts with a
   fresh budget must be able to query again.
5. Change the persisted location cache from its current flat map to
   `{"version": 2, "places": {...}}`. Preserve the existing record and legitimate-miss value shapes
   inside `places`, including the `country-classification:` key namespace. Load entries only when
   the root is a valid object with the current version and a `places` object. Ignore old flat
   caches, unsupported versions, and malformed envelopes rather than interpreting them as current
   cache data. Continue tolerating missing or unreadable cache files as today.
6. Preserve current caller behavior for legitimate misses and disabled geocoding. Let a persistent
   resolver outage propagate through `scrape_jobs.py` (it currently exits nonzero when location
   normalization raises) and through rank's existing `GeocodeUnavailable` handler, which exits with
   code 3 before writing a ranked digest. Do not alter the rank CLI mapping or implement Stories 15
   and 16 here.
7. Extend ADR-0002's scope of application to `locations.py` and document the failure/miss/disabled/
   exhausted-budget distinctions.

## Files to Create

| File Path | Purpose | Pattern Reference |
|-----------|---------|-------------------|
| `.sdlc/tasks/location-lookup-fail-loud/spec.md` | Specify Story 10 before implementation | `.sdlc/tasks/country-level-out-of-geo/spec.md` |

## Files to Modify

| File Path | Change Description | Target Function/Component |
|-----------|--------------------|---------------------------|
| `.github/scripts/locations.py` | Add bounded retry/fail-loud behavior and v2 cache envelope; do not cache failures or skipped requests | `_geocode_address_query`, `_geocode_lookup`, `_geocode_address`, `_geocode_country_classification`, `load_location_cache`, `save_location_cache` |
| `.github/tests/test_locations.py` | Add hermetic retry, exception, cache lifecycle/version, and no-cache-on-budget-exhaustion tests | `TestGeocodeAddressDetails` |
| `.github/tests/test_rank_jobs.py` | Prove a propagated location outage uses rank's existing exit code 3 | rank CLI / normalization integration tests |
| `docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md` | Add the shared location resolver to the ADR's scope | Scope of application |

## Data and Contract Mappings

| Cache data | Current format | Story 10 format | Handling |
|------------|----------------|------------------|----------|
| Cache envelope | Flat `{key: record-or-null}` object | `{version: 2, places: {key: record-or-null}}` | Load only version 2 with an object-valued `places`; ignore legacy/unrecognized envelopes |
| Valid lookup | Record with place, region, country, coordinates, category and type | Same record under `places[key]` | Continue validating it with the Story 8/9 rules on cache hits |
| Legitimate miss | `null` at a place key | `null` at `places[key]` | Cache and reuse a completed 200-empty or non-429-4xx miss |
| Transient failure | Currently may be represented as `null` | No cache entry | Retry and raise `GeocodeUnavailable` if retries fail |
| Budget-skipped / disabled lookup | May be represented as `null` | No cache entry | Return unknown for this run; permit a later lookup if enabled/budgeted |

`save_location_cache()` is the producer of the persistent envelope; `load_location_cache()` is its
consumer. The `locations.py` callers in `scrape_jobs.py` and `rank_jobs.py` consume the normalized
result. Rank already imports `GeocodeUnavailable` from `scoring.py` and maps that same type to exit
code 3.

## Key Patterns to Follow

| Pattern | Reference Implementation |
|---------|--------------------------|
| Retry transient Nominatim failures and raise one shared outage exception | `.github/scripts/scoring.py::_geocode_query`, `_geocode` |
| Treat 200-empty and non-429 client errors as misses | `.github/scripts/scoring.py::_geocode_query` |
| Persist and validate cache data | `.github/scripts/scoring.py::_load_geocode_cache`, `_save_geocode_cache`; `.github/scripts/locations.py::load_location_cache`, `save_location_cache` |
| Map a geocoder outage to a dedicated CLI exit code | `.github/scripts/rank_jobs.py::_cli` |
| Extend ADR scope and consequences | `docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md` |

## Existing Code to Reuse

| Existing Asset | Location | How to Reuse | Why Not Create New |
|----------------|----------|--------------|--------------------|
| `GeocodeUnavailable` | `.github/scripts/scoring.py` | Import and raise the same exception from the location resolver | `rank_jobs.py` already catches this class; another type would bypass exit code 3 |
| Retry, spacing and response classification pattern | `.github/scripts/scoring.py::_geocode_query`, `_geocode` | Match its three-attempt, rate-spaced behavior and legitimate-miss semantics | It is the accepted ADR-0002 implementation for the same Nominatim service |
| Location cache serializer and resolver validation | `.github/scripts/locations.py` | Evolve existing load/save functions and retain its per-key record validation | Existing callers, prefixed classification keys, and disk path are already established |
| Rank outage exit mapping | `.github/scripts/rank_jobs.py::_cli` | Keep its existing mapping and prove the location exception reaches it | No new CLI or exit code is needed for the rank path |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_lookup_retried_then_succeeds_hoexter` | CT / Functional | A transient failure followed by a valid response resolves Höxter and does not leave it cached as unknown | A one-time timeout permanently hides a valid DACH place | BAC-17 |
| `test_failed_lookup_not_cached` | CT / Functional | Repeated transient failures raise after the bounded attempts and add no place or classification cache entry | A service outage becomes a persistent unknown location | BAC-17 |
| `test_budget_exhaustion_not_cached` | CT / Functional | Restricted and classification lookups skipped at budget exhaustion add no cache entry; after a fresh budget they can be requested | A request that never happened is remembered as a legitimate miss across runs | BAC-17 |
| `test_lookup_outage_raises_geocode_unavailable` | CT / Functional | Request errors, 429/5xx and malformed successful payloads retry and then raise the shared exception; 200-empty and non-429 4xx remain misses | A service outage is silently degraded or a real miss incorrectly fails the run | BAC-18 |
| `test_legitimate_miss_cached_as_none` | CT / Functional | A completed 200-empty or non-429 4xx lookup is cached and does not repeat on the next call | Successful no-result lookups consume budget repeatedly | BAC-17 |
| `test_old_cache_version_ignored` | CT / Functional | A legacy flat cache and unsupported/malformed versions are ignored; a valid v2 envelope loads hits and misses | Stale or incompatible cache contents bypass current resolver guarantees | BAC-17 |

### System / Integration Tests (ST · SIT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_rank_exits_3_on_location_outage` | SIT / Functional | A location resolver outage propagated during rank normalization reaches the existing rank CLI mapping and exits with code 3 without writing a digest | A geocoder outage is swallowed and a ranked issue is published | BAC-18 |

## Blast Radius

- **Files directly modified:** `.github/scripts/locations.py`, `.github/tests/test_locations.py`,
  `.github/tests/test_rank_jobs.py`, and `docs/adrs/ADR-0002-no-synthetic-fallback-external-resources.md`.
- **Dependent systems affected:** scrape-stage normalization, rank's normalization and CLI, and persistent
  location cache consumers across scrape/rank passes.
- **Regression risk:** changed cache envelope intentionally invalidates existing flat caches, causing fresh
  lookups subject to the existing budget; failures now abort callers after retries rather than degrade to
  unknown. Verify valid misses and disabled/budget-exhausted behavior remain unknown and uncached.

## Security Surface

- **New attack surface:** no new endpoint or trust boundary; the existing Nominatim response is treated as data.
- **Data sensitivity:** public job-location text and public geocoder responses; no credentials or personal data.
- **Auth/authz changes:** none.
- **Input validation:** malformed successful responses must be treated as unavailable, never as fabricated or cached data.

| What it must do | Verified by |
|-----------------|-------------|
| Retry malformed or transient responses, then raise the shared exception without caching a failure | `test_lookup_outage_raises_geocode_unavailable`, `test_failed_lookup_not_cached` |
| Reject legacy, malformed, or unsupported cache envelopes | `test_old_cache_version_ignored` |

## Test Data Requirements

- **Fixtures needed:** mocked `requests.get` responses only; no live Nominatim calls.
- **Seed data:** v1 flat cache, unsupported-version envelope, malformed envelope, and valid v2 hit/miss entries.
- **Edge case data:** timeout/connection error, 429, 5xx, invalid JSON, non-list payload, malformed result, 200-empty,
  non-429 4xx, exhausted budget, disabled geocoding, and a failure followed by a successful Höxter response.

## Out of Scope

- Scrape-specific outage exit-code mapping and validation-loop retry behavior (Stories 15 and 16).
- Changes to `rank_jobs.py` exit-code handling; this story only adds an integration test for existing behavior.
- Changes to `scoring.py` retry policy, `RANK_GEOCODE_MAX`, `POOL_GEOCODE_MAX`, or `LOCATION_GEOCODE_MAX`.
- Adding more foreign state/country aliases or changing Story 9 matching behavior.
- Live network tests, new external services, synthetic fallback locations, or rank filtering changes.
