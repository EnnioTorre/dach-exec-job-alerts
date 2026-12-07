---
id: spec-resolver-containment-city-states
status: specified
created: 2026-12-07
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 7"
---

# Specification: Keep the stated city; city-states get their region

## Context

`locations.normalize_location()` currently treats every comma-separated part as an independent
candidate and chooses the in-geography result closest to Vienna. This loses the stated city when a
single location is written hierarchically: `Graz, Steiermark, Österreich` can normalize to
Steiermark or Austria's country centre instead of Graz. It also leaves the region unknown for
Wien, Berlin, and Hamburg when the resolver has no region value.

**Value (from the plan, unchanged):** user — postings show and score from the city the employer
stated (Graz, Hamburg), not a country centre.

**BACs:** BAC-1 (keep the stated city), BAC-2 (distance from that city), BAC-8 (city-state regions),
BAC-10 (no regression for already-correct locations), BAC-11 (nearest Vienna applies to genuine
alternatives only).

**INVEST re-check:** I✓ — no blocked dependency; V(user), unchanged from the plan; E✓ — current
resolver, fixtures, PRD rules, and cached geocoder examples were inspected; S:M — two code files
plus one documentation file, within the shared limits; T✓ — offline tests can falsify each rule.

## Dependencies

- **Blocked by:** none. The location resolver and its tests are present on `main`; the Story 6 spike
  findings are merged and do not affect this change.
- **Blocks:** Story 8, which builds on the same resolver module.

## Architecture Approach

1. Keep `clean_location_parts()` and the existing per-part `_geocode_address()` calls. Resolve the
   parts once, in input order, using only the structured records already returned (`place`,
   `region`, `country`, `coords`). Do not issue additional geocoder requests to determine whether
   parts are related.
2. Recognize a single hierarchical location when its resolved components provide one place and
   administrative context, not multiple distinct settlement candidates:
   - a later part resolves only to a region or country (no settlement/place); or
   - a later part names an earlier resolved place's region or country.
   If the components form that hierarchy, choose the first, most-specific resolved settlement in
   input order. Region/country-only results must not displace it. If no settlement resolves, retain
   the first resolved administrative result in input order.
3. If the components instead contain multiple distinct place-level candidates with no
   administrative containment relation, treat them as genuine alternatives and preserve the
   existing policy: prefer in-geography candidates, then select the candidate closest to Vienna.
   Preserve the current out-of-geography fallback when none are in-geography.
4. When a resolved record has no region (`PLACEHOLDER`), fill the region from the city only for
   Wien/Österreich, Berlin/Deutschland, and Hamburg/Deutschland. Preserve regions supplied by the
   lookup. Bremen's existing cached record already reports region `Bremen`; Basel's reports
   `Basel-Stadt`. Do not add a city-state lookup or change those values.
5. Keep the output contract `{place, region, country, coords, display}` and all existing degrade,
   cache, budget, language, and out-of-geography behavior unchanged.
6. Document the hierarchy/alternatives distinction and city-state region rule in
   `docs/building-blocks.md`; clarify that the old nearest-to-Vienna rule applies to genuine
   alternatives, not to `city, region, country`.

If a later component contains a second, distinct settlement (for example
`Graz, Wien, Österreich`), it is not a single-place hierarchy; the settlement candidates remain
alternatives. A region or country component must not hide a second city.

## Data and Contract Mappings

| Input / resolved data | Result |
|---|---|
| `Graz, Steiermark, Österreich`; Graz is a settlement, later lookups are its region and country | Graz's canonical place, region, country, and coordinates; `Graz, Steiermark, Österreich` |
| City component does not resolve; its later region component resolves | The first resolved administrative result, with its own coordinates and placeholder place if no settlement resolved |
| `Thalheim bei Wels, Wien`; both are distinct settlement candidates | Existing nearest-in-geography result: Wien |
| Wien/Berlin/Hamburg with missing region | Region falls back to the matching city name; place, country, and coordinates are unchanged |
| Bremen with region `Bremen`; Basel with region `Basel-Stadt` | Existing lookup region is preserved |
| Other place with missing region | Region remains `PLACEHOLDER`; do not infer a region for a non-city-state |

## Files to Modify

| File | Change |
|---|---|
| `.github/scripts/locations.py` | Add hierarchy-aware selection and the narrowly scoped city-state region fallback |
| `.github/tests/test_locations.py` | Add offline, mocked coverage for hierarchy, alternatives, city-states, and unchanged locations |
| `docs/building-blocks.md` | Document the resolver's location-selection rules and clarify the narrowed nearest-Vienna behavior |

No ranking implementation, geocoder request configuration, source parsing, or fetch workflow changes are in scope.

## Verification Criteria

### Component Tests (CT)

| Test Name | What it verifies | Risk mitigated | BAC |
|---|---|---|---|
| `test_hierarchical_location_keeps_stated_city` | Mocked resolutions for `Graz, Steiermark, Österreich` produce Graz's place, region, country, coordinates, and display | A region/country centre replaces the employer-stated city | BAC-1 |
| `test_distance_measured_from_stated_city_hamburg` | `Hamburg, Deutschland` returns Hamburg's coordinates and an approximately 743 km Vienna distance, not Germany's country-centre coordinates | Distance score is computed from an imprecise country centre | BAC-2 |
| `test_hierarchical_selection_uses_first_resolved_place` | If the city is unresolved but its region/country resolves, the first resolved administrative component is used; a later country-only result cannot replace a resolved region | Hierarchy selection assumes the first component always resolves | BAC-1 |
| `test_hierarchy_uses_no_extra_geocode_calls` | Hierarchical input resolves each cleaned part once and makes no follow-up lookup for containment or city-state fallback | New matching logic increases bounded Nominatim traffic | BAC-1 |
| `test_city_state_region_is_city_name` | Missing-region Wien, Berlin, and Hamburg records use their city as region; Bremen/Basel supplied regions remain intact; a non-city-state with a missing region stays unknown | Missing region persists or an unrelated region is fabricated | BAC-8 |
| `test_genuine_alternatives_pick_closest_to_vienna` | Distinct alternatives such as `Thalheim bei Wels, Wien` retain the existing nearest-in-geography selection; a separate settlement is not hidden by a following country component | The hierarchy rule changes genuine alternative behavior | BAC-11 |
| `test_already_correct_locations_unchanged` | München/Bayern and Zürich/Zürich records preserve display and coordinates, so their location-distance input is unchanged | Previously correct city/region values regress | BAC-10 |

Keep the existing tests for out-of-geography preference and placeholder degradation passing; this
story does not change those rules.

### Acceptance Verification

No live geocoding is used in tests. Tests monkeypatch `_geocode_address()` with canned records and
coordinates. The existing resolver autouse fixture keeps the cache, rate limiter, and budget
hermetic.

## Blast Radius

- **Direct files:** `locations.py`, `test_locations.py`, and `docs/building-blocks.md`.
- **Callers:** no new caller or pipeline stage; `normalize_location()` is already used by scrape and
  rank paths. Its return shape remains unchanged.
- **Downstream effect:** the same canonical place and coordinates feed display and distance scoring;
  correctly identified hierarchical cities therefore update both without changing scoring code.
- **External calls:** unchanged. The hierarchy uses existing per-part geocoder results; no request,
  retry, timeout, rate limit, or budget changes.
- **PR limit:** two code files; keep implementation and tests within 200 changed lines. Documentation
  is in the same PR to reconcile the stated location-selection rule.

## Security Surface

- No new URL, network input, credential, or trust boundary is introduced.
- Geocoder records remain data only and are not used to construct requests or file paths.
- Do not add broad exception handling or change existing resolver failure behavior.
- Verify that hierarchy and city-state handling use already-resolved records only.

## Out of Scope

- Recognizing non-place text or validating geocoder name matches (Story 8).
- Country-level out-of-geography classification (Story 9).
- Fail-loud lookup behavior, cache versioning, or lookup budget changes (Stories 10 and 17).
- Reading a location from a job-ad page, LinkedIn header, or job title (Stories 11–14).
- Changes to the ranker's distance formula, configured score weights, or the geocoder response cache.
