---
id: query-replacement
status: specified
created: 2026-12-31
---

# Story 3: Evidence-backed query replacement

Parent: resilient-fetch-engine PRD and plan, PR #383, BAC-7, BAC-9 and BAC-10.
Baseline: main `9990d1f`, including Story 2 (#389).

## Input and scope

Use [Story 2's corrected report](../query-usefulness-analysis/report.md), not its superseded
ten-candidate version. Six candidates remain:

- jobs_ch
- karriere_at_cloud
- karriere_at_hoe
- karriere_at_software
- linkedin_frankfurt_0
- stepstone_at_hoe

The nine inconclusive variants and all positive-contribution variants are not removal targets.
In particular, old Google definitions do not justify changing their current replacements.

Only source URLs/queries and directly referenced keyword sets may change. No role-gate,
scoring, ranking, retry engine or publication changes in this story. The existing shared
source URL builder and registry validation remain authoritative.

## Investigation before editing

1. Compare each candidate's current effective URL and keyword set with the historical report.
   A changed definition requires fresh evidence; do not apply old findings to new queries.
2. Examine retained raw/pool/ranked data and published issue links for overlapping postings.
   Inspect upstream logs or fixtures where deduplication has hidden original source attribution.
3. Record candidate-level keep/replace/remove decisions with observation IDs and rationale.
   Explicitly state where original attribution cannot be recovered.
4. Prefer a narrower executive-IT query to removal when a broad software/cloud query has no
   useful yield. Follow existing parser support; never invent an unsupported board endpoint.
5. Validate proposed replacement URLs against documented board search behaviour or retained
   fixtures. Network failures are not evidence of useless queries. Do not fetch LinkedIn live:
   its policy decision is unresolved, and a replacement can be checked offline.

If overlap/attribution remains unknown, retain the source and mark it deferred rather than
claiming it is useless. An evidence-backed no-change decision is acceptable for that candidate.

## Acceptance criteria

- All six candidates have an explicit evidence-backed disposition; no blanket deletion.
- Modified definitions have fixtures proving correct source URL construction and registry
  validation, including referenced keyword-set expansion.
- Changes to shared keyword sets do not silently alter positive or inconclusive queries.
  Prefer a dedicated set if a narrower candidate needs different terms.
- Any previously published posting affected by removal/replacement is named with its URL and
  replacement coverage, or the source is retained. Never fabricate missing attribution.
- Healthy output changes are limited to the documented query changes (BAC-7).
- Keep/remove/replace decisions and unresolved attribution are committed in this task trail.
- No test performs HTTP; existing source/config tests and the complete suite remain green.

## Delivery and completion

At most 200 changed code/config/test lines and three code/config/test files; SDLC excluded.
Split independent board replacements if the coherent change exceeds the limit.
Start with overlap/definition reconciliation, then implement only justified edits and open a PR.
This specification does not assert that any replacement has been implemented or verified useful.
