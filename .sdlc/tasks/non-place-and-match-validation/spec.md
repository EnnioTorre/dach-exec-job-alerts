---
id: spec-non-place-and-match-validation
status: specified
created: 2026-12-07
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 8"
---

# Specification: Non-place text is never a place; lookup matches are validated

## Context

The shared resolver currently sends each comma-separated part to Nominatim and accepts the first
result without checking that it represents the queried text. Persisted cache entries bypass any
such check. As a result, terms such as `remote`, `bundesweit`, and `Home-Office` can be published
as unrelated towns. Mixed values such as `Germany (hybrid)` can also resolve to an invented place.
Rank re-normalizes AI-rewritten locations through the same resolver, so this behavior affects both
scraped and AI-enriched rows.

**Value (from the plan, unchanged):** user — no invented towns (Saarbrücken, Guntersblum) appear
for remote or nationwide postings.

**BACs:** BAC-6 (non-place text is not shown or scored as a town), BAC-7 (keep a recognizable
country from mixed text), BAC-19 (AI-rewritten locations follow the same rules).

**INVEST re-check:** I✓ — Story 7 is merged and supplies the shared resolver; V(user), unchanged
from the plan; E✓ — current lookup, cache, rank re-normalization, and existing tests were inspected;
S:M — one resolver, two test files, and one documentation file; T✓ — offline tests cover non-place
text, countries, mismatches, and the rank re-normalization path.

## Dependencies

- **Blocked by:** none; Story 7 is merged (#255).
- **Builds on:** `.github/scripts/locations.py` and its offline tests.
- **Blocks:** Story 9, which uses validated matches before its country-level out-of-geography check.

## Architecture Approach

1. Add a conservative, case-insensitive recognizer for known non-place terms, including `remote`,
   `hybrid`, `home-office` / `Home-Office`, `bundesweit`, `Europäische Union`, and the documented
   abbreviations EU, EEA, EMEA, and DACH. Recognition is token/phrase based, not an unrestricted
   substring test that could discard a legitimate place name.
2. Remove recognized non-place terms from each cleaned part before geocoding. A part containing
   only non-place text is skipped and must not consume a lookup or be served from a same-named
   cache entry. If nothing remains, return the existing placeholder location.
3. If a part contains both a recognizable country and non-place text, strip the non-place portion
   and resolve only the remaining country text through the existing resolver. For
   `Germany (hybrid)`, retain `Deutschland` but do not expose a place or region. Do not infer a
   country from `remote`, `hybrid`, or a non-place term alone.
4. Validate every fresh geocoder result against the queried part before caching or returning it:
   - compare normalized text (Unicode normalization, whitespace, punctuation, and case) with the
     returned settlement or administrative name. Accept the German/English aliases
     for the supported DACH-country names when the localized country result differs
     from the input (for example `Germany` → `Deutschland`);
   - require the result category to be a supported inhabited place or administrative area, using
     the Nominatim result's class/type rather than coordinates or proximity as evidence of a match;
   - a mismatch or unsupported category is an unresolved result, not a fallback place.
5. Apply the same semantic validation to cache hits before using them. For the existing structured
   cache format, a settlement match must equal the cached `place`; an administrative match must
   equal the cached `region` or `country`. Entries that cannot establish a matching name/category
   are unresolved; do not let an old mismatching entry bypass the validator. Keep cache keys,
   lookup budget, rate limiting, geocoder request count, and public output shape unchanged.
6. Preserve Story 7 hierarchy and genuine-alternative selection for validated results. Keep
   `normalize_location()`'s `{place, region, country, coords, display}` output unchanged.
7. Prove the rank path uses the same rules when AI rewrites a location. The rank-level test must
   run `_renormalize_rows()` against the real `normalize_location()` logic with mocked geocoder
   records; no live Nominatim or AI call.
8. Document the non-place and match-validation rules in `docs/building-blocks.md`.

If a part contains both a place and a non-place qualifier (for example `Graz (hybrid)`), removing
the qualifier must leave the resolvable place intact. Do not broaden this story into extracting
locations from free-form job-ad prose or search-result snippets.

## Data and Contract Mappings

| Input / lookup result | Result |
|---|---|
| `remote`, `Home-Office`, `bundesweit`, or `Europäische Union` | `—, —, —`; no lookup for the non-place term |
| `Germany (hybrid)` | `—, —, Deutschland`; resolve only the remaining country text |
| `Graz (hybrid)` | Same validated Graz location as `Graz` |
| Query `remote` with a cached result whose place is Saarbrücken | Reject the cached mismatch; output unknown |
| Query `Graz` with a result named `Guntersblum` | Reject the mismatch; output unknown |
| Query `Graz` with a matching inhabited-place result | Accept the result and retain its structured location |
| AI rewrites a row to `Remote` | Rank re-normalization produces `—, —, —`, not a town |

## Files to Modify

| File | Change |
|---|---|
| `.github/scripts/locations.py` | Recognize non-place text, preserve a mixed country, validate fresh and cached matches |
| `.github/tests/test_locations.py` | Add hermetic recognizer, match-validation, and cache-validation tests |
| `.github/tests/test_rank_jobs.py` | Extend the AI rewrite integration coverage through the actual shared resolver |
| `docs/building-blocks.md` | Document non-place handling and validated geocoder results |

No geocoder endpoint, request budget, retry policy, ranking formula, source parser, or publication
format changes are in scope.

## Verification Criteria

### Component Tests (CT)

| Test Name | What it verifies | Risk mitigated | BAC |
|---|---|---|---|
| `test_non_place_text_yields_placeholder` | Each listed non-place example yields unknown place/region/country; the recognizer does not discard legitimate place-name tokens | Remote text is published as an invented town or a real place is removed | BAC-6 |
| `test_country_kept_from_mixed_text` | `Germany (hybrid)` keeps country `Deutschland` only; no place or region is returned | A non-place suffix hides a recognizable country or produces an invented town | BAC-7 |
| `test_lookup_result_name_mismatch_rejected` | Fresh results with a different name or unsupported result category are unresolved; the same mismatch in a cache entry is rejected | Arbitrary first Nominatim result is accepted as the requested location | BAC-6, BAC-7 |

### System Integration Test (SIT)

| Test Name | What it verifies | Risk mitigated | BAC |
|---|---|---|---|
| `test_ai_rewritten_location_follows_same_rules` | Rank re-normalizes AI-rewritten `Remote` to unknown and `Graz, Styria, Austria` to the validated Graz record, using mocked geocoder data | AI-enriched rows bypass the resolver safeguards | BAC-19 |

The existing test fixture must keep lookup, cache, and rate-limit state hermetic. No tests may make
live Nominatim or AI requests. Existing Story 7 hierarchy, city-state, out-of-geography, and
placeholder behavior must remain passing.

## Blast Radius

- **Direct files:** `locations.py`, `test_locations.py`, `test_rank_jobs.py`, and `docs/building-blocks.md`.
- **Callers:** `normalize_location()` remains the single resolver entry point; rank's existing
  `_renormalize_rows()` path must not gain a separate interpretation of location text.
- **External calls:** unchanged. Recognized non-place-only parts are skipped; all other parts use
  the existing bounded resolver.
- **Output:** unchanged mapping and display format.

## Security Surface

- Nominatim responses are untrusted input. Validate names and allowed result categories before
  storing or using a record.
- Cached data is not trusted merely because it was previously persisted; apply the same validation
  before use.
- Non-place recognition must not turn raw text into an unrestricted URL, query option, cache path,
  or lookup outside the existing configured resolver.
- Do not add broad exception handling, live network tests, or success-shaped fallback locations.

## Out of Scope

- Country-level out-of-geography classification and unrestricted country lookup (Story 9).
- Cache versioning or cache warm-up (Story 10); this story rejects unverifiable stale records but
  does not add a cache migration workflow.
- New listing-page extraction or job-ad prose parsing (Stories 11–14).
- Changes to the ranker's distance formula, geocoder budget, provider, or retries.
