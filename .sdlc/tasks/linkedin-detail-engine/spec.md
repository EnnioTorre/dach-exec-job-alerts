---
id: linkedin-detail-engine
status: revision-needed
created: 2026-12-31
---

# Story 4: LinkedIn detail fetches through the engine

> **REVISION NEEDED (R1, #394):** Split the contract into S4a scheduled per-page batching (#393)
> and S4b provider-origin detail migration. S5/S6 own full cross-source interleaving, S7 owns
> final evidence top-up and hard failure, and S10 must retire old paths before acceptance.
> Preserve completed-story records; this still-open specification needs reconciliation before
> declaring Story 4 complete.

Parent: [resilient-fetch-engine plan](../../prds/resilient-fetch-engine/plan.md), BAC-1, BAC-2,
BAC-7. Prerequisite: Story 1 (#384). Story 3 merged as #391.

## Current behaviour

`_fetch_linkedin_job_language` fetches the guest jobPosting endpoint through fetch(retries=1),
checks the LinkedIn circuit breaker, and caches failed language/body/location/criteria as empty
values. Successful fetch saves HTML through save_own_page when OWN_AD_CACHE_DIR is configured.
Two counters separately cap language and classification work. Search-card parsing calls this
detail fetch synchronously; simply wrapping each call in its own engine cannot interleave work.

## Outcome

Route eligible detail work through the shared bounded engine, preserving existing metadata
extraction, per-run counters and cache identity. Never add an empty/fabricated job or persist a
blocked response as valid own-ad evidence. Source search pagination belongs to Story 5.
Final publication retries and the hard-failure policy belong to Story 7.

## Implementation contract

- Introduce a resumable detail work item per posting identity; deduplicate locale URL variants.
- Batch eligible detail work so separate ready domains can progress during cooldowns. Use one
  shared linkedin.com domain key, not distinct keys for country subdomains.
- Each engine attempt issues at most one HTTP request. Do not nest the existing fetch retry
  loop or its blocking 429 sleep underneath the engine's five-attempt budget.
- Preserve pre-emptive rate limiting, approved headers, certificate configuration, bounded
  timeouts and polite behaviour. Do not bypass blocks or add cookies/proxies/authentication.
- 429/5xx/network failures become transient reports with HTTP status/reason and posting identity.
  404/410 are terminal removed-posting outcomes. Invalid responses are never cached as success.
- Save only successful non-empty own HTML; reuse fresh run-local cache before fetching.
- Extract body, language, criteria and header location using existing helpers, without changing
  gates or inventing evidence. Failed detail metadata remains unavailable, not a successful
  no-location inference.
- Language/classification limits count distinct eligible posting work, not retry attempts.
  Preserve existing behaviour for cap-exhausted postings with an explicit skipped reason.
- Preserve registry/card order in the resulting jobs. Reports must distinguish attempts from
  skipped/cached work and retain the final reason.
- All eligible attempted pages are cached on success. Do not promise every final shortlisted
  page is available: cap-exhausted/new shortlist pages require the Story 7 evidence top-up.

## Blast radius

scrape_jobs.py: detail fetch, language fallback call sites, guest-card parser, caches and counters.
own_ad_cache.py: shared identity and TTL contract, consumed by digest_validation.py at publication.
Raw jobs subsequently feed pool, optional AI pre-rank enrichment, rank, validation-loop retries,
optional AI enrichment and final publication. Body/language/location/criteria fields must retain
their existing shapes; no scoring, role-gate or output schema changes.

## Acceptance tests

1. A detail 429 then 200 uses two requests and engine cooldown; another ready domain runs first.
2. Persistent failure stops at five actual requests and records identity/status/reason.
3. Only valid successful HTML reaches own-page cache; 429/empty/404 responses do not.
4. Fresh cache reuse makes no HTTP request; locale variants deduplicate to one identity.
5. Metadata and card ordering match healthy-path fixtures before and after the change.
6. Separate language/classification caps are preserved; retries do not consume extra capacity.
7. Failed work never creates an empty job or certifies a blocked page as no location.
8. Tests fake HTTP and clocks; no live-board request or real sleep.

## Delivery

Story is specified, not implemented. Keep each implementation PR within 200 changed lines and
three code/test files (SDLC excluded). If batching/transport separation exceeds that limit,
deliver a backward-compatible preparation slice, then activation with its tests; do not claim
interleaving complete from a per-call wrapper.

LinkedIn policy decision remains unresolved in the PRD. Specification and offline tests do not
authorize automated access; do not add live LinkedIn verification as part of this story.
