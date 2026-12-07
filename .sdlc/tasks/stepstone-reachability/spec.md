---
id: spec-stepstone-reachability
status: specified
created: 2026-12-07
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 6"
---

# Specification: StepStone reachability from the runner (spike)

## Context

The direct StepStone sources have intermittent reachability from GitHub Actions. Run
47029610844 recorded three 25-second timeouts, while the plan notes that three of the last
fourteen runs succeeded. Story 4 records blocked-source metadata and Story 5 publishes it, but a
legitimate, reliable retrieval path may improve coverage.

**Value (from the plan, unchanged):** enabler → follow-up StepStone repair story, BAC-26.

**BAC:** BAC-26 (input to the decision; Stories 4–5 already satisfy reporting when sources are
blocked).

**INVEST re-check:** spike — exempt V/E/S; I✓, since no implementation story is blocked; T✓ when
`findings.md` answers each question with run evidence.

## Dependencies

- **Blocked by:** none.
- **Blocks:** none. A repair story is added through `revise-plan` only if a legitimate route works.

## Questions

1. On the GitHub runner, what response does each configured direct source return, and how does that
   vary across the probe window?
   - `stepstone_at_cto` — `https://www.stepstone.at/jobs/cto`
   - `stepstone_at_hoe` — `https://www.stepstone.at/jobs/head-of-engineering`
   - `stepstone_de_hoe` — `https://www.stepstone.de/jobs/head-of-engineering`
2. Is there a legitimate, reliable route to StepStone postings? Evaluate the already-configured
   `google_stepstone_at` and `google_stepstone_de` sources as independent discovery sources: how many
   rows do they deliver, and what coverage do they add relative to direct-source results? Consider
   shorter timeouts or ordinary request headers only if permitted by robots.txt and the applicable
   terms. Do not use search results, alternate IPs, browser impersonation, or other techniques to
   evade a StepStone anti-bot block.
3. Is the current worst-case cost of three direct sources × 25 seconds acceptable, or should the
   attempts be shorter?

## Probe Approach

1. Before sending any probe, inspect and record the applicable robots.txt and terms for the
   StepStone hosts and any search provider used. If a policy prohibits the proposed automated
   request, do not send it; report the restriction and use existing run evidence for that path.
2. Use a throwaway branch and an isolated, manually dispatched probe workflow. It must not publish
   a digest issue, invoke AI stages, or write production artifacts. Keep the probe within the
   existing source configuration and normal request behavior. Do not add credentials or attempt to
   bypass access controls.
3. Timebox the investigation to four hours and allow at most three manual `workflow_dispatch` probe
   runs. Spread runs across the available probe window where practical. Record run IDs, UTC times,
   per-source outcomes, elapsed time, retries, and returned row counts. Keep observations limited to
   operational metadata; do not retain full posting bodies.
4. Compare direct and configured search-source results by normalized posting URL where available.
   Record counts, overlap, and additional coverage; distinguish no results from a blocked or
   disallowed request. State the comparison limits if the available metadata cannot establish
   equivalence.
5. Estimate the current elapsed cost from observed attempts and the existing 25-second timeout.
   Recommend no change, a shorter timeout, or a separately planned repair based only on permitted,
   repeatable evidence.
6. Write findings to `.sdlc/tasks/stepstone-reachability/findings.md`. Close any probe PR unmerged
   and remove temporary probe code/workflow after collecting the evidence.

## Decision Rules

- If no permitted and repeatable route succeeds, do not propose a workaround. Stories 4–5's blocked
  reporting continues to satisfy BAC-26; record that the reachability risk remains.
- If an existing search-based source adds useful, permitted coverage, document the evidence and
  propose a follow-up through `revise-plan`; do not expand this spike into a production change.
- Any possible repair requires its own story and review. This spike does not change scraper
  behavior, request headers, timeout settings, source configuration, or the scheduled workflow.

## Deliverable and Verification

The sole persistent deliverable is `.sdlc/tasks/stepstone-reachability/findings.md`. It must answer
all three questions, identify the evidence and limitations, state whether access was permitted,
and give a recommendation. Include the run IDs and timestamps for every probe used; distinguish
observations from assumptions.

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `spike_findings_answer_questions_1_to_3` | UAT / Acceptance | Review confirms the findings answer all questions using run evidence, honor the timebox and run cap, and recommend a compliant next step | A repair is chosen without evidence, or an anti-bot restriction is bypassed | BAC-26 |

No production-code acceptance tests are in scope.

## Security Surface

- **External access:** requests reach public job-board and search-provider endpoints from GitHub's
  runner.
- **Policy:** inspect robots.txt and terms before probes; do not evade anti-bot blocks or access
  controls.
- **Credentials:** none are added or printed. Do not expose repository secrets in logs or artifacts.
- **Data retention:** findings retain operational metadata only, not full posting contents.
- **Production impact:** the probe runs in isolation and must not publish issues or modify
  production data.

## Out of Scope

- Changing direct source URLs, parser behavior, timeout/retry settings, or request headers in the
  production scraper.
- Adding a new provider, using proxies or browser automation to evade a block, or rotating identity.
- Merging the probe workflow or script into the scheduled production workflow.
- Implementing a StepStone repair. Any such change requires a follow-up story after evidence review.
