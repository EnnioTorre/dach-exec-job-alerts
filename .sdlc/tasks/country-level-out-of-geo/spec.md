---
id: spec-country-level-out-of-geo
status: complete
created: 2026-12-07
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 9"
---

# Specification: Non-DACH places are out of geography

## Follow-up implementation (2026-12-28)

Budget-skipped lookups are not cached; existing tests cover both restricted and
classification paths. US postal state abbreviations (and DC) now match only
the region field of a verified US address. They are not global city or country
aliases: `CA` does not classify Canada or an unknown-country result as California.
German Nominatim country names are normalized for matching, and verified
ISO3166-2 state identifiers are retained through cache persistence so localized
state names such as Kalifornien can match CA without guessing a translation.
The ordinary DACH/South Tyrol lookup and classification-only output are unchanged.

## Context

The shared resolver's Nominatim request is restricted to Austria, Germany, Switzerland, and Italy.
That is appropriate for resolving candidate DACH locations, but a foreign place such as London or
Austin may then remain with an unknown country. Rank intentionally retains unknown-country rows,
so those foreign postings can remain in the DACH digest. A country-level check can classify such a
row without treating the foreign city or state as a DACH place.

**Value (from the plan, unchanged):** user — London and Texas postings no longer appear as DACH
places in the digest.

**BAC:** BAC-12 (non-DACH places and state abbreviations are classified out of geography).

**INVEST re-check:** I✓ — Story 8 is merged and provides validated lookup results; V(user), unchanged
from the plan; E✓ — the current resolver restrictions, name validator, cache, budget, and rank
out-of-geography gate were inspected; S:M — one resolver, one component-test file, and two docs;
T✓ — mocked tests verify foreign classification, ambiguous DACH names, no duplicate fallback, and
budget accounting.

## Dependencies

- **Blocked by:** none; Story 8 is merged (#258).
- **Builds on:** the Story 8 name/category validation and the existing `rank_jobs._row_out_of_geo`.
- **Blocks:** Story 10, which changes resolver failure and cache-version behavior.

## Architecture Approach

1. Keep the existing AT/DE/CH/IT restriction for ordinary per-part lookups. Preserve Story 8's
   exact normalized-name and supported-category validation; do not broaden acceptance to any
   nearby or first-returned result.
2. Resolve and validate each cleaned, non-place-stripped input part as today. If any validated
   result is in-geography under the existing `_is_out_of_geo` rule (including South Tyrol), return
   the existing normal location result and do not perform an unrestricted lookup.
3. If no validated in-geography result exists, perform at most one country-classification lookup
   for the whole cleaned location string. Omit the `countrycodes` restriction only on this
   fallback. The fallback must use the existing endpoint, timeout, descriptive User-Agent,
   rate-limiter, cache, and `LOCATION_GEOCODE_MAX` budget; it must not retry each part without the
   restriction.
4. Accept a fallback only when the returned result has an allowed Nominatim category and the
   structured address validates the whole input:
   - each meaningful original comma-separated component must match an appropriate returned
     hierarchy field (settlement, region/state, or country) after Story 8 normalization and the
     finite aliases already supported or explicitly added for country/state abbreviations;
   - a missing or unmatched component invalidates the country classification; do not use a loose
     substring, coordinate, or proximity match;
   - the fallback is classification-only. Return the existing output shape with `place` and
     `region` set to `—`, the validated foreign country set, and `coords` set to `None`. Never
     publish the foreign place or use its coordinates as a DACH location.
5. If the fallback misses, has a mismatched name/category, is disabled, or cannot run within the
   existing budget, preserve the current unknown placeholder result. This story does not add a new
   fallback value or change error/degrade behavior.
6. Count the unrestricted lookup as one ordinary location lookup against `LOCATION_GEOCODE_MAX`.
   Cache it by the whole cleaned query using the existing cache format and validate cached fallback
   data by the same component-to-address rule. Cache hits do not consume additional lookup budget.
7. Leave ranking code and `_row_out_of_geo` unchanged. The returned foreign country is sufficient
   for rank's existing gate to drop the row; unknown country remains unknown and is not dropped.
8. Document the restricted normal lookup and single classification-only exception in the
   addressdetails section of `docs/adrs/ADR-0001-nominatim-geocoding.md`, and in
   `docs/building-blocks.md`.

The fallback uses the cleaned input before hierarchy selection, not each component separately.
It is performed only after the normal restricted lookups fail to establish an in-geography result.
Existing non-place recognition remains authoritative: non-place-only components are not treated
as country evidence.

## Data and Contract Mappings

| Input / lookup result | Result |
|---|---|
| `London, England, Vereinigtes Königreich` has a whole-query validated UK result | `—, —, Vereinigtes Königreich`, no coordinates; rank drops it as out of geography |
| `Austin, TX` has a validated city + Texas hierarchy from the whole-query result | `—, —, Vereinigte Staaten`, no coordinates; rank drops it |
| `Linz`, `Bergheim`, or `Thüringen` resolves through the restricted DACH lookup | Preserve its validated DACH location; do not run the unrestricted fallback |
| `Austin, TX` whole-query result is mismatched or unsupported | Existing placeholder location; do not invent a country |
| All restricted parts miss and fallback budget is exhausted | Existing placeholder location; no additional request |
| Cached whole-query fallback matches its structured address | Reuse the foreign country classification without spending lookup budget |

## Files to Modify

| File | Change |
|---|---|
| `.github/scripts/locations.py` | Add one unrestricted whole-query country-classification path, with strict component validation and budget/cache integration |
| `.github/tests/test_locations.py` | Add hermetic fallback, ambiguity, no-repeat, and budget tests |
| `docs/adrs/ADR-0001-nominatim-geocoding.md` | Document the restricted addressdetails lookup and classification-only unrestricted exception |
| `docs/building-blocks.md` | Document the resolver's foreign-country classification behavior |

No rank filtering code, output fields, ordinary request country restriction, geocoder retry policy,
or per-run budget configuration changes are in scope.

## Verification Criteria

### Component Tests (CT)

| Test Name | What it verifies | Risk mitigated | BAC |
|---|---|---|---|
| `test_non_dach_place_classified_out_of_geo` | A mocked, validated whole-query result for London assigns only the foreign country; existing rank `_row_out_of_geo` classifies it out | Foreign locations with unknown country remain in the digest or their city is shown as DACH | BAC-12 |
| `test_us_state_abbreviation_out_of_geo` | `Austin, TX` matches the returned city/state hierarchy and yields only the United States country | `TX` is unresolved or Austin is misclassified as a DACH place | BAC-12 |
| `test_ambiguous_dach_names_stay_in_dach` | Valid restricted matches for Linz, Bergheim, and Thüringen are retained and prevent the unrestricted lookup | A common DACH place/region is replaced by a foreign interpretation | BAC-12 |
| `test_country_check_counts_against_budget` | Restricted part requests and the single unrestricted fallback share the configured budget; no over-budget request is made | Country classification bypasses the location lookup cap | BAC-12 |

Tests must also assert that a validated DACH result does not trigger a fallback, and that mismatched
or unsupported unrestricted responses yield unknown rather than a fabricated country. All HTTP
responses are mocked; no live Nominatim calls are permitted.

## Blast Radius

- **Direct files:** `locations.py`, `test_locations.py`, ADR-0001, and `building-blocks.md`.
- **Callers:** no new caller; `normalize_location()` returns the existing mapping, and rank's
  existing `_row_out_of_geo` consumes the country field.
- **External calls:** at most one additional request per normalization, only after no validated
  in-geography match, and charged to the existing budget/cache.
- **Output:** unchanged mapping and display format; foreign fallback records have no place, region,
  or coordinates.

## Security Surface

- The unrestricted response is untrusted input. Validate the full input hierarchy and result
  category before retaining even its country.
- An unrestricted lookup may classify only the country; it must not become a path that emits a
  foreign city as a DACH place or supplies coordinates to scoring.
- Do not add broad exception handling, live network tests, or country-only fallback for mismatched
  input.

## Out of Scope

- Changing the existing rank gate or unknown-country policy.
- Retry/fail-loud resolver behavior and cache format versioning (Story 10).
- Expanding the ordinary restricted lookup to all countries.
- Relaxing Story 8 result-name/category validation or adding fuzzy/proximity matches.
- New listing-page extraction or job-ad prose parsing (Stories 11–14).
