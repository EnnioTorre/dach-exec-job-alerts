# specify-task — Team Overrides

Applies to `specify-task`. Takes precedence over the skill's defaults. Also see
`.sdlc/custom-extensions/shared.md`.

## Security Surface verification

- **Every Security Surface "Verified by" entry must name a test that actually exercises the stated
  path.** A degrade / never-raise / error-path guarantee must be verified by a test that hits that
  path (resolver returns `None`, input rejected, exception raised) — never by a happy-path test that
  leaves the claim unexercised. If no such test exists in the plan, add one.
  *Why: the normalize_location spec cited a happy-path test (`test_normalize_uses_placeholder_for_unknown_parts`,
  which mocked a resolved record) as verifying the never-raise degrade; the actual all-`None`/filter-list
  path was never exercised — a false verification claim the gap-critic caught on PR #123.*

## Blast radius for shared data fields

- **When a story rewrites a field in a shared artifact (e.g. `location` in `jobs_raw.json`), enumerate
  every downstream producer and consumer of that field in the blast radius — including optional AI
  stages and second-pass/merge scripts — before claiming the end-to-end benefit.** Trace the real
  pipeline order from the workflow, not just the obvious reader.
  *Why: the scrape-normalize-pass spec's blast radius omitted `ai_pre_rank_enrich.py` (overwrites
  `location` when `GITHUB_TOKEN` is set) and `scrape_extra.py` (merges un-normalized rows into
  `jobs_raw.json` after the pass); the gap-critic caught that the digest benefit is only guaranteed on
  the AI-off path and that a later story must re-normalize — PR #125.*

## Externalised list content vs the PRD focus

- **When a spec moves a filter/role list into config and the PRD narrows that list's scope, reconcile
  the list CONTENT against the PRD's stated focus — do not mandate a blind "verbatim copy" of the old,
  broader list.** A verbatim copy carries entries the PRD now excludes, and the narrowing is easily
  left owned by no story. Spell out which entries stay, which go, and which story owns the narrowing.
  *Why: the position-filter-config spec told build-task to copy `ROLE_KEYWORDS` verbatim into
  `in_focus_roles`; the copy carried IC/engineer titles the PRD lists as "not in focus" (leadership
  only), the human reviewer rejected it, and the gap-critic found no story owned the narrowing —
  PR #132 (plan R2).*

## Rules added 2026-11-11

- **Before writing an ADR number or an env-var / knob name into a spec (or accepting one from the
  plan), verify it is not already used in the repo** — grep `docs/adrs/` for the ADR number and the
  codebase for the env var — and reconcile a collision (renumber / rename) before building.
  *Why: Story 4's plan assigned the pipeline ADR to ADR-0002 (already the fail-loud ADR) and the budget
  knob to LOCATION_GEOCODE_MAX (already used by `locations.py`); caught at specify-task and fixed via
  revise-plan R4 to ADR-0003 / POOL_GEOCODE_MAX before building.*

## Rules added 2026-11-12

## Blast radius must enumerate every inline construction of a changed config

- **When a change makes a config field REQUIRED (or adds required fields to a validated config
  loader), the spec's blast radius must enumerate EVERY inline construction of that config across the
  test suite — not just the loader's own fixture.** Grep the tests for the config's required keys
  (e.g. `individual_contributor_markers`, `domain_terms`) and list each inline dict that must gain the
  new field, or the build will break on a fixture the spec never named.
  *Why: Story 1's spec blast radius named only `test_position_filter_config._valid_config`; the
  second inline config in `test_rank_jobs.test_filter_reads_role_terms_from_config` also had to gain
  the 7 new required fields, which only surfaced as a failing test at build time (PR #161) and forced
  the recorded 4-file deviation.*

## One falsifiable test per widened validation branch

- **When a change widens N validation branches (e.g. adds a list to BOTH an overlap check AND a
  search-set check), the verification criteria must name one falsifiable test PER branch — not one
  test that happens to cover the first branch.** A single test over one branch leaves the other
  branch deletable with the suite still green.
  *Why: Story 1 added `off_focus_roles` to both the overlap cross-check and the search-set cross-check
  in `position_filter.load_position_filter`, but the plan's tests covered only the overlap branch; the
  search-set `excluded_lc` union was untested and could be deleted without failing any test — caught
  by the test-reviewer on PR #161 and fixed in `fa256a1`.*

## Rules added 2026-11-30

## INVEST re-check before specifying

- **Before writing the spec, re-check the story against the `plan-prd.md` INVEST gate — the spec is
  where hidden size and dependency first become visible.** Specifically:
  - **I:** every blocked-by story in the plan is merged on `main` (or its findings file exists for a
    spike). If not, STOP and tell the user which dependency is open.
  - **V:** carry the story's `Value:` line into the spec's summary unchanged.
  - **E/S:** if the spec's file list or blast radius pushes the story past L, or any PR past the
    `shared.md` limits, STOP and propose a split via `revise-plan` — do not specify an oversized story.
  - **E:** if an assumption the spec depends on is still unverified (unknown external behaviour),
    propose a spike rather than encoding a guess.
  - **Spikes:** spec only the questions, timebox, probe mechanism and findings path — no
    production-code acceptance tests.
  *Why: user decision 2026-11-30 to adopt INVEST across plan-prd / refine-prd / specify-task.*

## Rules added 2026-12-04 (Story 1 / PR #235)

## Pin the sub-score an ordering test depends on

- **When an acceptance test proves an ordering with a rounded `score_job` total, also add a test row that pins
  the sub-score driving the ordering (e.g. `_distance_to_score(km) == 2.2`), and give each documented route to a
  changed shared value (empty location, geocode miss, geocoding disabled, unresolved origin) its own test row.**
  *Why: the BAC-22 test asserted only Hamburg's rounded 4.0, which a 2.0 tier would also produce, and the
  unresolved-origin route to `None -> 1.8` had no test; both flagged by the test-reviewer on PR #235.*

## Rules added 2026-12-04 (Story 2 / PR #238)

## Check example rows and moved predicates against the real code

- **Before naming an example row in a spec test ("a row that fails the gate"), run it through the real
  predicate with the test helper's defaults and write down the result.** When a change moves an existing
  predicate or helper to an earlier, rawer stage, state its behaviour on malformed input at the new call site.
  When it merges two filter tiers (e.g. strict and relaxed) into one capped set, state how the downstream
  priority between them is kept.
  *Why: on PR #238 "Head of Engineering and Maintenance" passed the gate through the helper's "Acme Software"
  company. The moved gate could abort the pool on a non-string URL (security review). Relaxed rows could take
  strict rows' seats above the cap (gap-critic).*

## Every ordering claim gets a test row

- **Every "X runs before Y so that Z" claim in the Architecture Approach, and every derived field the change
  alters (counts, stats, envelope defaults), gets its own falsifiable test row in Verification Criteria.**
  *Why: on PR #238, moving the gate after scoring, or corrupting `pool_stats.scored`, the default `pool_gate`
  or the kept-row order, left every test green; the test-reviewer flagged all four.*

## Rules added 2026-12-04 (Story 3 / PR #241)

## Rebuild untrusted URLs; test every accepted and rejected form

- **When a parser takes a URL (or any field later rendered as Markdown) from untrusted third-party HTML, the spec
  states the Security Surface and rebuilds the value from validated parts (fixed host + captured id) instead of
  passing the raw attribute on. Give the validator a parametrised test with one row per accepted form (relative,
  absolute, uppercase scheme, whitespace, query/suffix) and per rejected form (other host, look-alike host,
  non-numeric id, empty).**
  *Why: on PR #241 the posting-link regex matched only the start of the href and kept the rest, so
  `/jobs/1/x)](https://evil.example)` could reach the unescaped digest, and `re.I` vs a case-sensitive
  `startswith("http")` doubled the prefix for `HTTPS://`. Security and test reviewers caught both.*

## Rules added 2026-12-04 (Story 4 / PR #244)

## Publish the minimum; give every "records nothing" rule a near-miss test

- **When a spec writes a value that a later story publishes (digest, issue, log shared outside the run), reduce it
  to the minimum needed, even when its source is trusted config (e.g. `urlparse(url).hostname`, not `netloc`).**
  *Why: the Story 4 spec used `netloc`, which keeps `user:pass@` and the port; Story 5 puts the host in a public
  issue. The security reviewer flagged it on PR #244.*
- **Every condition in a "records X / records nothing" list gets a near-miss test row: the value next to the one
  that triggers it (503 next to 403, a second block after the first, recovery through a fallback, strict mode).**
  *Why: on PR #244 counting 503 as 403, overwriting the first block record, and skipping strict mode for blocked
  sources all left the tests green until the test reviewer flagged them.*
