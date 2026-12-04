## Finalisation Summary

### Correction Analysis

**Corrections identified:** 4

- **Spec review, false alarm (#243, before build):** the spec reported a block on the retry-parse path for every
  source type. For `html` sources that fallback page is fetched but never parsed, so a block there costs no row.
  `jobs_ch` is below `min_real_per_source` every day, so it would have raised a daily false "blocked" line.
  Prevention: when a spec reports a failure, check the path actually loses data before calling it a block.
- **Build, untested rule:** the "look up causes only for URLs actually fetched" rule had no test; a mutation check
  found it. Added `test_skipped_fallback_with_stale_cause_not_reported`.
- **Review, security (host from `netloc`):** the spec wrote `urlparse(url).netloc`, which keeps `user:pass@` and
  the port. Source URLs are trusted config today, but Story 5 publishes the host in a public issue. Fixed in
  8641017 with `hostname`. Prevention: a value that goes to a public artifact is reduced to the minimum needed,
  even when its source is trusted.
- **Review, test (boundaries):** these were in the spec's rules but had no failing test:
  - a 503 next to 403 (a 503 must not count);
  - a blocked primary with fallbacks, and recovery through a fallback;
  - a second blocking fallback overwriting the first record;
  - strict mode still exiting 2;
  - the offline fixture depending on two unpinned env vars.

  Fixed in 8641017; each new test was checked by a mutation. Prevention: every condition in the spec's
  "records / records nothing" list gets a near-miss test row (the value next to the one that triggers it), and
  an offline `main()` fixture pins every env var the path reads.

**Not corrected (judged non-issue for this PR, carried forward):**
- **Gap-critic:** the breaker-skip record says `timeout` for a host that got no request; noted in Story 5.
- **Gap-critic:** `blocked_sources` and the postings can come from different passes; added to plan follow-ups.
- **Gap-critic:** AI source suggestions ignore blocked hosts; added to plan follow-ups.
- **Code:** `data-flows.md` key list also omits `deduped_source_stats` (pre-existing).

### Spec Deviations

3 intentional deviations, recorded in the spec frontmatter (`status: complete`, all `spec-update-needed: false`):
the spec-review changes, the build additions, and the review fixes.

### Preventive Improvements

#### Deterministic Checks (1)

- **`offline-main-env-pinned`** (unit test, pytest), priority low.
  - The change: a conftest helper that clears every `SCRAPER_*` env var before an offline `main()` test, so
    only the values the test sets apply.
  - Why: the fixture depended on the developer's environment until the review; a helper makes that the default.
  - Status: proposed, not applied.

#### Skill Customisation Signals (2)

- **specify-task (BEHAVIOUR):** the spec named `netloc` for a field Story 5 publishes, and listed "records
  nothing" conditions without near-miss test rows.
- **build-task (BEHAVIOUR):** the offline `main()` fixture pinned some env vars but not all that the tested path
  reads.

#### Documentation Changes (0)

`data-flows.md`, `scenarios.md`, `building-blocks.md`, `INDEX.md` and `patterns.md` were reconciled in #244.

### Artifact Updates

- **Docs:** No updates needed.
- **Plan:** S4 is marked merged (#244). Story 5 gains the review notes (escape `host`, breaker-skip wording).
  Two follow-ups added (AI suggestions ignore blocked hosts; cross-pass consistency).
- **Spec:** `status: complete`, with 3 deviations recorded.
- **ADRs:** None.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
