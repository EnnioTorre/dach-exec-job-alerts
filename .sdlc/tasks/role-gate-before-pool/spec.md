---
id: spec-role-gate-before-pool
status: complete
created: 2026-12-04
deviations:
  - description: "Irrelevant example row 'Head of Engineering and Maintenance' replaced by 'Head of Sales'"
    reason: "With the test helper's company 'Acme Software GmbH' the original title passes the gate"
    spec-update-needed: false
  - description: "Added _gate_verdict (malformed rows removed and counted) and _cap_relaxed (relaxed-only rows fill only free seats); pool_gate gains malformed and relaxed_dropped; 2 extra tests"
    reason: "Review on #238: security (non-string field crashes the gate) and gap-critic (relaxed rows could displace strict rows above the cap)"
    spec-update-needed: false
  - description: "PR size 277 changed lines, over the 200-line limit"
    reason: "User asked to fix all review findings in the same PR"
    spec-update-needed: false
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 2"
---

# Specification: Role gate before the pool (F2)

## Context

The pool stage (`.github/scripts/pool_jobs.py`) scores **every** scraped row and keeps the best 200 by score.
The role filter (`rank_jobs.is_relevant` / `is_relevant_relaxed`) only runs later, in rank. So rows that rank
will throw away anyway (sales, maintenance, "Engineering Lead" without IT context, …) take pool seats first.

Run 47029610844 (2026-12-03) shows the effect:

- 518 scraped rows; only **129** pass the role gate (128 strict, 1 relaxed-only).
- The 200-row pool held only **90** of those 129. The other 110 seats went to rows rank later dropped.
- "CTO bei WeGait — Wiener Neustadt" (score 3.2) and "Leiter Fachbereich Software Engineering m/w/d" (3.3) both
  pass the gate but were **not in the pool**. They never reached rank.

PRD [job-ad-location-accuracy](../../prds/job-ad-location-accuracy/prd.md) fix F2 moves the role gate in front
of the pool. With the gate, all 129 rows fit in the pool, including both named rows.

**Value:** user — relevant leadership roles such as "CTO bei WeGait — Wiener Neustadt" are no longer cut
before ranking by irrelevant rows.

**INVEST (re-checked):** I✓ V(user) E✓ S:M T✓.

- **I:** no blocked-by stories.
- **E:** the gate functions exist and were run on the real artifact (numbers above), so there are no unknowns.
- **S:** about 150 changed lines in 3 files (2 code, 1 test fixture) plus docs, within `shared.md` limits.

## Dependencies

- **Blocked by:** none.
- **Blocks:** none in the plan graph.
- **Related:** Story 1 (#235, merged) lowered unknown-location scores. That pushed such rows further down the
  ungated pool; the gate removes the crowding that made this matter.

## Architecture Approach

In `pool_jobs.main()`, filter the raw rows **before** `score_all`:

```python
kept = [j for j in jobs if role_gate(j)]   # is_relevant(j) or is_relevant_relaxed(j)
```

- **New helper `_role_gate(jobs) -> list[dict]`** in `pool_jobs.py`. It keeps rows that pass
  `rank_jobs.is_relevant` **or** `rank_jobs.is_relevant_relaxed`, keeps their order, and prints one line:
  `Role gate: kept K of N rows (removed R)`.
- **Gate first, then score.** Removed rows are never scored, so they no longer use the pool's geocode budget
  (`POOL_GEOCODE_MAX`). Scoring, `build_pool`, the family minimum and the merit fill are unchanged.
- **Role only.** The gate does **not** apply `_source_domain_ok`, the out-of-geo drop or the language filter.
  Rank still applies those, plus the AI verdicts, after the pool.
- **Envelope.** Add `pool_gate: {"input": N, "kept": K, "removed": R}` to `jobs_pool.json`.
  `pool_stats[*].scored` now counts gated rows. That matches its meaning ("rows scored").
- **Unchanged config.** `POOL_TARGET_SIZE` (200), `POOL_FAMILY_MIN` (20) and `POOL_GEOCODE_MAX` keep their
  values. The pool only gets *smaller* when fewer than 200 rows pass the gate. The AI pre-rank input therefore
  stays bounded by the same target.
- **Import.** `pool_jobs` imports `is_relevant` and `is_relevant_relaxed` from `rank_jobs`. There is no cycle:
  `rank_jobs` does not import `pool_jobs`. The import has no new side effects: `rank_jobs` loads
  `position_filter`, and `pool_jobs` already loads it through `scrape_jobs`.

```mermaid
flowchart LR
  R[jobs_raw.json<br/>518 rows] --> G{role gate<br/>strict OR relaxed}
  G -- 389 removed --> X[log count only]
  G -- 129 kept --> S[score_all] --> P[build_pool<br/>target 200 · fam-min 20] --> O[jobs_pool.json<br/>+ pool_gate]
  O --> A[AI pre-rank] --> K[rank: full filter + score]
```

### Why the gate loses no valid row

AI pre-rank runs after the pool. It can change `language_hint`, `location`, `salary_text`, `ai_relevance`,
`ai_url_quality` and `ai_note`, but it never changes `title`, `application_url`, `body_text` or
`industries`, the inputs the deterministic gate reads. In `rank_jobs._hard_reject_common` the AI verdicts can
only **reject** (`ai_relevance == "reject"`, `ai_url_quality in {search, listing}`), never rescue.

So a row that fails the gate at pool time would also fail it in rank. The gate removes only rows that could
never reach the shortlist.

## Files to Modify

| File Path | Change Description | Target Function/Component |
|-----------|-------------------|---------------------------|
| `.github/scripts/pool_jobs.py` | Import `is_relevant`, `is_relevant_relaxed` from `rank_jobs`. Add `_role_gate(jobs)`. In `main()`, call it before `score_all` and pass its counts to `_build_envelope`, which adds `pool_gate`. Update the module docstring ("score every scraped row" → "keep rows that pass the role gate, score them") and the `score_all` docstring. | `_role_gate` (new), `main`, `_build_envelope`, module docstring |
| `.github/tests/test_pool_jobs.py` | Add the 4 tests below. Update the module docstring to name the Story 2 tests. | new `TestRoleGate` class |
| `.github/tests/fixtures/pool_gate_run_47029610844.json` | **New.** 20 rows trimmed from the run's `jobs_raw.json`, one JSON row per line (about 22 lines, about 13 KB). | test data |
| `docs/adrs/ADR-0003-merit-based-ranking-pipeline.md` | Add an "Amendment 2026-12-04 (F2)" section: the pool input is the role-gated rows; why (crowding, run numbers); the gate is role-only and loses no valid row. Status stays Accepted. | Decision / Amendment |
| `docs/building-blocks.md` | Pool section (L101–114): add a `_role_gate` row; `main` row → "Load → role gate → score → build pool → write"; `score_all` → "Score every gated row"; envelope row mentions `pool_gate`. | Capability: Score + pool |
| `docs/architecture.md` | L59: "reads, scores every row" → "reads, keeps role-relevant rows, scores them". | pipeline table |
| `docs/overview.md` | L62: "Score every row" → "Role-gate, score". | stage table |
| `.github/copilot-instructions.md` | L12: "scores every scraped row" → "keeps rows that pass the role gate (`is_relevant` or `is_relevant_relaxed`), scores them". | Architecture → stage 2 |

**Size.** About 25 lines in `pool_jobs.py`, about 90 in tests, 22 in the fixture and about 20 across docs,
about 160 changed lines in total. That is 3 counted files (`pool_jobs.py`, `test_pool_jobs.py`, the fixture).
Docs do not count toward the file limit.

## Key Patterns to Follow

| Pattern | Reference Implementation |
|---------|------------------------|
| Hermetic scoring: geocoding off, Vienna origin seeded (autouse) | `.github/tests/test_pool_jobs.py:_hermetic_geocode` |
| Run `main()` against a temp raw file and read the envelope | `.github/tests/test_pool_jobs.py:test_main_reads_raw_writes_pool` |
| Load a JSON fixture from `.github/tests/fixtures/` | `.github/tests/test_role_classification_regression.py` (loads `role_classification_11nov.json`) |
| Pool knobs via `monkeypatch.setenv("POOL_TARGET_SIZE", …)` | `_hermetic_geocode` clears them; tests set what they need |

## Existing Code to Reuse

| Existing Asset | Location | How to Reuse | Why Not Create New |
|---------------|----------|--------------|-------------------|
| `is_relevant`, `is_relevant_relaxed` | `.github/scripts/rank_jobs.py` | Call both and keep the row if either passes | They are the exact gate rank applies; a copy would drift |
| `build_pool`, `score_all` | `.github/scripts/pool_jobs.py` | Unchanged; they receive the gated list | The pool logic is not part of this story |
| `_scrape_row` helper | `.github/tests/test_pool_jobs.py` | Base for relevant rows; override `title` for irrelevant ones | It already carries Vienna coords, so no geocoding |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_pool_contains_only_role_relevant_rows` | Functional | `main()` on 3 relevant + 3 irrelevant rows (e.g. "Sales Manager", "Office Assistant", "Head of Sales") outputs exactly the 3 relevant ones. Every pool row passes the strict or relaxed gate. `pool_gate == {"input": 6, "kept": 3, "removed": 3}` and the log line shows `removed 3`. An all-irrelevant input gives an empty pool, not a crash. | Irrelevant rows crowd out leadership roles | BAC-23 |
| `test_pool_keeps_relaxed_gate_rows_for_shortfall` | Functional | One row with `is_relevant == False` and `is_relevant_relaxed == True` (the run's "Technische Leitung (CTO) (m/w/d)" shape) is in the pool. **Pin both sub-values** in the test before asserting membership, so a fixture that stops being relaxed-only fails loudly. | Rank's shortfall fill starves | BAC-23 |
| `test_pool_size_and_family_min_unchanged_after_gate` | Non-Functional | With defaults: `pool_target_size == 200`, `pool_family_min == 20`. With 250 relevant rows: pool length is 200 (the bound still applies). With 30 relevant + 50 irrelevant: pool length is 30 (smaller, never padded with gated-out rows). | Pool contract breaks AI cost or the loop minimums | BAC-23 |

### System / Integration Tests (ST · SIT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_pool_from_run_47029610844_fixture_keeps_wegait_and_leiter_fachbereich` | Acceptance | Run `main()` on the fixture with `POOL_TARGET_SIZE=10`, `POOL_FAMILY_MIN=2`. **Control (pinned):** `build_pool` on the *ungated, scored* fixture rows leaves both named rows out (15 non-relevant rows score above them: WeGait 3.2, Leiter Fachbereich 3.3). **Result:** with the gate, both named rows are in the pool, the pool has 5 rows and every row passes the gate. With defaults (200/20), pool size is 5 and target/min are unchanged in the envelope. | Near-Vienna CTO roles keep being lost | BAC-23 |

Each route through the gate has its own row: strict-pass and neither (first test), relaxed-only (second test).
The bound (third test) and the real-data crowding (SIT test) are also covered separately.

**Regression check (build-task rule).** Run with `PYTHONDONTWRITEBYTECODE=1`. Remove the `_role_gate` call
from `main()`; all four new tests must fail.

**Baseline.** 503 passed on `main` (c18e92c). Expected after this story: 507 passed.

### Acceptance Verification (UAT)

Manual and optional. In the next scheduled run, the `Score + pool` log shows `Role gate: kept K of N rows`. The
`jobs_pool.json` artifact has `pool_gate`, and no row in it fails the gate.

## Blast Radius

- **Files directly modified:** `pool_jobs.py`, `test_pool_jobs.py`, the new fixture, ADR-0003,
  `building-blocks.md`, `architecture.md`, `overview.md`, `copilot-instructions.md`.
- **Dependent systems affected** (traced in workflow order):
  - **`pool_jobs` (Score + pool step):** scores fewer rows, so fewer Nominatim calls under `POOL_GEOCODE_MAX`.
    The fail-loud behaviour (ADR-0002) is unchanged.
  - **`ai_pre_rank_enrich.py`:** reads the pool, so it now gets about 129 rows instead of 200. That means fewer
    AI calls and lower cost. It reads `data["jobs"]` and ignores unknown envelope keys, so `pool_gate` is safe.
    If the gate keeps 0 rows it gets an empty pool, which it already handles (`ai_pre_rank_state =
    "no_changes"`). With AI disabled it copies the pool through unchanged, including `pool_gate`.
  - **`rank_jobs.py`:** reads `jobs_raw_ai.json` or `jobs_pool.json`. Its filter result is the same for gated
    rows; see "Why the gate loses no valid row". The relaxed shortfall fill (below 20 strict) still sees
    relaxed-only rows. The per-family funnel field `pool` (`_funnel_by`, L371) now counts gated rows.
  - **`create_issue.py` digest:** the funnel line "**N** reached ranking" drops (200 → about 129 on the
    2026-12-03 data). "Passed the role filter" stays about the same or rises, because more relevant rows now
    reach rank. The numbers are accurate, so no code change is needed.
  - **`test_scraper_loop.py`:** it checks the minimums `TEST_MIN_RAW` 5 (raw, unaffected), `TEST_MIN_RANKED` 1
    and the ranked-source minimums. The ranked set can only grow or stay the same, so nothing new fails.
  - **Second pass (`scrape_extra.py` → re-rank):** it does not re-run `pool_jobs`, so it is unchanged.
- **Regression risk:**
  - Existing pool tests use `_scrape_row` ("Head of Software Engineering", Acme Software GmbH), which passes
    the gate. Verify at build time, before relying on it, that `test_all_rows_scored_no_cap` and
    `test_main_reads_raw_writes_pool` stay green unchanged.
  - Rows from `_scored(...)` go straight into `build_pool` and skip `main()`, so the gate does not affect them.

## Test Data Requirements

- **Fixture:** `.github/tests/fixtures/pool_gate_run_47029610844.json`. It holds 20 rows from run 47029610844's
  `jobs_raw.json` (artifact `job-data-47029610844`):
  - the 2 named rows;
  - the relaxed-only "Technische Leitung (CTO) (m/w/d)" row;
  - the 5 top-scoring gate-failing rows per family (linkedin, google, board), all scoring above 3.3;
  - 2 further gate-passing rows.
  Keep these fields: `title`, `company`, `location`, `source_name`, `source_url`, `application_url`,
  `language_hint`, `place`, `region`, `country`, `coords`, `body_text` (first 400 characters), `seniority`,
  `industries`. A prototype on 2026-12-04 confirmed that trimming does not change any row's gate result and that
  the control and result claims above hold.
- **Edge case data:**
  - all-irrelevant input → empty pool;
  - 250 relevant rows → bound applies;
  - a relaxed-only row with both sub-values pinned.

## Deviations

- Build (2026-12-04): the third irrelevant row in `test_pool_contains_only_role_relevant_rows` is
  "Head of Sales", not "Head of Engineering and Maintenance". The test helper's company "Acme Software GmbH"
  gives the latter an IT signal, so it passes the gate.

- Review fixes on #238 (2026-12-04), all 8 warnings:
  - **Malformed rows:** `_gate_verdict` catches `AttributeError`/`TypeError` from the gate checks. The row is
    removed and counted as `malformed`, so the stage never aborts. This also removes the existing crash in
    `score_job` for a non-string `title`.
  - **Strict rows first:** new `_cap_relaxed`. Relaxed-only rows fill only the seats strict rows leave free
    (top-scored first). `pool_gate` gains `malformed` and `relaxed_dropped`.
  - **Tests:** 2 new tests (`test_malformed_row_is_removed_not_raised`, `test_relaxed_rows_never_displace_strict_rows`).
    The existing tests now also check: scoring happens only after the gate (via a `score_job` spy), the kept
    order, the per-family `pool_stats.scored` counts and the default `pool_gate`.
  - **Docs:** the plan/PRD count is corrected to 129. The second-pass stale-artifact issue (already on `main`)
    is recorded under "Follow-ups found during delivery" in the plan, not fixed here.
  - **Size:** the PR grows to 277 changed lines (3 counted files), over the 200-line limit. The user asked to
    fix all findings in this PR.

## Out of Scope

- The comment in `.github/workflows/dach-exec-job-alerts.yml` L142 ("score every scraped row") is left as-is to
  stay within the 3-file limit. Reword it in the next story that touches the workflow (S4/S5).
- Changing what the gate accepts. The PRD's IT-role-classification work owns that.
- Applying the source-domain, out-of-geo or language filters at pool time. Rank keeps them.
- Re-tuning `POOL_TARGET_SIZE` / `POOL_FAMILY_MIN`.
- F1 (Story 1, done), F3 (Story 3), F4 (Stories 4–6), location recovery (Stories 7–14).
