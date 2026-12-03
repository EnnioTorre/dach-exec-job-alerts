> Team custom extension for plan-prd. Managed by /capture-rules.

## Rules added 2026-11-12

## Copy external-system canonical strings verbatim

- **When a plan or spec carries a value that will be matched LITERALLY against an external system
  (LinkedIn "Industries" names, API enum values, HTTP header names, provider response fields), copy
  the canonical string VERBATIM from the PRD / source — never paraphrase, reword, or drop
  punctuation.** A paraphrased value loads fine and passes "non-empty list" validation, then silently
  never matches at runtime.
  *Why: the it-role-classification plan paraphrased the PRD's LinkedIn industry
  `"Technology, Information and Internet"` as `"Technology Information and Internet"` (comma dropped)
  and split `"...Internet/Media"` into a bare `"Media"`; the degraded string would have made S7's
  whole-value match silently miss the largest tech bucket — caught by the gap-critic on PR #161 and
  fixed in `fa256a1`.*

## INVEST story-quality gate (adopted 2026-11-30)

- **Run every story through INVEST (Bill Wake, 2003: Independent, Negotiable, Valuable, Estimable,
  Small, Testable) before Step 7, using the team reading below — not the generic sprint/story-point
  reading.** INVEST judges *stories*; it never applies to the PRD as a whole.
  *Why: user decision 2026-11-30 to adopt INVEST, adapted so it reinforces (not fights) the skill's
  AI-agent sizing, file-overlap sequencing and precise-spec rules.*

| Letter | Team reading for this pipeline | Already enforced by |
|---|---|---|
| **I** Independent | Independently **deployable** (merge-safe behind a flag / backward-compatible), with dependencies **minimal and explicit** in the Mermaid graph. A story that is blocked-by another for file-overlap or ordering reasons still PASSES. Do NOT re-split tightly-coupled work to chase independence. | Step 4 "Independently Deployable", Step 4.5, anti-split heuristic |
| **N** Negotiable | Applies to the PRD's BACs (outcome, not mechanism) — checked in `refine-prd`. **Not** applied to stories/specs: precise file lists, test names and verbatim canonical strings are intentional for AI-agent implementation. | `refine-prd` extension |
| **V** Valuable | **NEW requirement:** each story carries a one-line `Value:` — who benefits and how — tagged `user`, `business`, `compliance`, or `enabler`. An `enabler` names the story/BAC it unblocks. A story whose value cannot be stated is merged into the story it enables or dropped. | BAC traceability (partial) |
| **E** Estimable | The story can be sized S/M/L with confidence. If it cannot (unknown API/CLI behaviour, unmeasured quota), put a **spike** story before it instead of guessing. | Sizing guide |
| **S** Small | Measured in files/lines/review time, **never days or story points**: ≤ L by the skill's sizing AND each resulting PR within `shared.md` limits (≤ 200 lines, ≤ 3 code files, < 30 min review). | Sizing guide, `shared.md` |
| **T** Testable | Every story has named tests mapped to a BAC with ITPF Level/Type and a stated risk. | Step 5 (stricter than INVEST) |

- **Spike stories are exempt from V, E and S** but MUST state: (a) the question(s) they answer,
  (b) a timebox, (c) a findings deliverable (e.g. `.sdlc/tasks/<slug>/findings.md`), and (d) which
  stories consume the findings. A spike's PR may be closed unmerged; the findings file is the
  deliverable. Mark it `(spike)` in the story title.
  *Why: ai-enrichment-reliability S1 (PR #167) was a probe whose value was the findings, not code.*
- **Record the gate result in the plan** as an `INVEST` line per story (e.g.
  `INVEST: I✓ V(enabler→S4) E✓ S:M T✓` or `INVEST: spike — exempt V/E/S`). Any `✗` must be fixed
  (split, merge, add spike, add value) before presenting the plan — never shipped as a known failure.
- **Do not copy third-party INVEST guide text into plans or extensions** (e.g. slgoodrich/agents has
  no declared license); use this team reading.
