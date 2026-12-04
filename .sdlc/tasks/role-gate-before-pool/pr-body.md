## Source of truth

- **Ticket:** none (the spec is the source of truth)
- **Spec:** `.sdlc/tasks/role-gate-before-pool/spec.md`
- **Plan:** `.sdlc/prds/job-ad-location-accuracy/plan.md` (Story 2, BAC-23)

## Changes

- `pool_jobs._role_gate` (new): keeps rows passing `rank_jobs.is_relevant` **or** `is_relevant_relaxed`, in
  order, and logs `Role gate: kept K of N rows (removed R)`.
- `pool_jobs._cap_relaxed` (new): relaxed-only rows fill only the seats strict rows leave free.
- `pool_jobs.main()`: runs the gate **before** `score_all`, so removed rows are not scored or geocoded. The
  envelope gains `pool_gate` (`input` / `kept` / `removed`). Pool target (200), family minimum (20) and geocode
  budget are unchanged.
- `test_pool_jobs.py`: 4 new tests, one per route (strict/none, relaxed-only, bound, real-data acceptance).
- New fixture `fixtures/pool_gate_run_47029610844.json`: 20 rows trimmed from run 47029610844.
- Docs: ADR-0003 amendment, `building-blocks.md`, `architecture.md`, `overview.md`, `copilot-instructions.md`.

## Verification

**Evidence pack:** `.sdlc/tasks/role-gate-before-pool/evidence.md` (revision `00801a2`)

| Check | Result |
|---|---|
| Lint | pass (ruff) |
| Build | n/a (no build step) |
| Tests | 509 passed, 0 failed |
| Coverage | no threshold enforced |
| Dependency CVE scan | **not wired** |
| Secret scan | **not run locally** (gitleaks runs in CI `quality.yml`) |

**Not verified:**

- Secret scan: left to CI.
- Coverage: no threshold is enforced.
- Dependency CVE and SAST: not wired.
- Live pool size and digest funnel: manual UAT on the next scheduled run.

## Deviations from the spec

- The irrelevant test row "Head of Engineering and Maintenance" was replaced by "Head of Sales": with the
  helper's company "Acme Software GmbH" it gets an IT signal and passes the gate. The spec was updated.

- Review fixes (all 8 warnings from the #238 review):
  - malformed rows are removed and counted, not raised;
  - relaxed-only rows fill only free seats;
  - 2 new tests plus tighter asserts;
  - plan/PRD count corrected to 129;
  - the second-pass issue is logged as a plan follow-up.
  The PR is now 277 lines, over the 200-line limit, on the user's instruction.

## Review notes

- AI pre-rank never changes title/body/URL and its verdicts only reject, so the gate drops no row rank could
  pass (see the spec's "Why the gate loses no valid row").
- Expect "reached ranking" in the digest funnel to fall (200 → about 129) while "passed the role filter" holds
  or rises.
