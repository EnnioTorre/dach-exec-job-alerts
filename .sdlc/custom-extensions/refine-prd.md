# refine-prd — Team Overrides

Applies to `refine-prd`. Takes precedence over the skill's defaults. Also see
`.sdlc/custom-extensions/shared.md`.

## INVEST "Negotiable" check on Business Acceptance Criteria (adopted 2026-11-30)

- **Every Business Acceptance Criterion states an observable outcome, not an implementation.** It says
  *what must be true* (e.g. "the digest states whether AI enrichment ran"), not *how* (a library,
  function, file name, env-var name or algorithm). Rewrite any BAC that prescribes a mechanism; move
  the mechanism to `## Solution` (where the chosen option lives) so `plan-prd` can still pick it up.
  *Why: user decision 2026-11-30 to adopt INVEST; "N" belongs at the PRD level — plans/specs stay
  deliberately precise for AI-agent implementation (see `plan-prd.md` INVEST gate).*
- **Exceptions that stay fixed in a BAC** (they are outcomes/constraints, not negotiable detail):
  ADR-mandated behaviour (e.g. ADR-0002 no synthetic fallback, ADR-0003 merit-based pooling),
  security/compliance requirements, measurable thresholds, and canonical external strings that must
  match an external system verbatim.
- **Negotiable ≠ vague.** Each BAC must still be measurable (a threshold, a state, a count) so
  `plan-prd` can map it to a named test. A BAC that is neither outcome-shaped nor measurable is a
  refinement gap — resolve it with the user before setting `status: refined`.
- **Flag "Valuable" early.** If a BAC has no identifiable beneficiary (user, business, compliance, or
  an enabler for another BAC), question it with the user during refinement rather than letting
  `plan-prd` produce a story that fails its INVEST "V" check.
