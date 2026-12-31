# Story 4 implementation

S4a (#393) and S4b (#395) are merged. See [finalisation](finalisation.md) for merge evidence,
review repairs, validation and the remaining scheduling/publication/retirement boundaries.

The scheduled scraper batches eligible posting IDs before parsing each LinkedIn search response,
including alternate search responses. The shared engine owns retries; each attempt uses one
bounded requests.get, redirects disabled, existing CA configuration and pre-emptive pacing.
There are no nested fetch retries on this path.

Successful HTML is cached by own posting identity and passed to the existing metadata extractor.
The parser then reads those metadata caches in original card order. Language and classification
caps are reserved by distinct eligible IDs; retries do not consume capacity. Failed work is logged
with posting ID, status/reason and attempts, and leaves metadata unavailable, not certified.

Fresh own-page cache hits avoid HTTP. Only non-empty description pages or JobPosting JSON-LD
with a description can be saved; Organization-only JSON-LD and empty/blocked responses fail.
The existing source names, job-data shapes, language markers and location/criteria helpers remain.

## Boundaries

- This batches detail work per fetched search page, not all sources across the entire scrape.
  All these units use linkedin.com; no claim of interleaving other source fetches is made here.
  The engine can interleave ready domains; Story 5 must expose search/source work to that scheduler.
- Provider/search-result language probes now use the same engine transport. Numeric, slugged
  and locale-specific LinkedIn posting URLs reuse the existing posting-ID helper.
  Generic location/company-page enrichment also routes LinkedIn posting requests through the
  engine; non-LinkedIn destination fetching remains unchanged.
- Failed reports never contribute a page payload. Valid search cards still exist with unknown
  metadata; publication's authoritative verification and hard-failure policy remain Story 7.
- Caps and previously cached failures can leave shortlisted pages unavailable. Story 7 owns
  evidence top-up; this does not guarantee a cache hit for every eventual shortlisted posting.
- No live LinkedIn requests were made for implementation/verification.

Story 4b removes the detail helper's legacy fetch retry and search-breaker shortcut, shares
preparation/report logging with scheduled batches, and preserves language/classification caps
and metadata extraction. Provider probes remain synchronous single-unit engine calls, not
cross-source scheduling. Search fetching and its legacy breaker remain for Stories 5/6/10.

## Verification

Offline cases cover 429 recovery, five-request exhaustion, terminal 404, empty 200, network
failure, fresh cache reuse, non-job JSON-LD and separate enrichment caps/metadata. Existing
parser tests retain healthy-path/card ordering behaviour. Full regression suite is run before push.
Provider integration tests forbid legacy fetch, use fake-clock HTTP 429 recovery/exhaustion,
check locale/slug routing, success-only disk caching, repeated language-cache reuse and caps.
Existing metadata tests now mock the engine adapter rather than the retired detail fetch path.
LinkedIn language probes use the LinkedIn cap rather than the generic page-language cap.
Location enrichment keeps its own cap and reuses HTML retained by language enrichment.

Story 4b initial validation: 1,179 offline tests passed; targeted location/provider suite:
31 passed. Ruff and git diff --check passed. Code/test delta: 172 changed lines across
three files; SDLC records excluded. Broader obsolete search-path retirement remains Story 10
under plan revision R1 (#394), after search/source callers migrate in Stories 5/6.

## PR #395 review repairs

Terminal detail reports are retained run-locally by posting ID and shared across scheduled,
language, location and company consumers, including locale URL variants. Failed/removed work
does not restart a new attempt budget; only successful HTML remains persistent own-ad evidence.
HTTP 404/410 reports update the expired-ID filter; 403 does not. Raw output is filtered again
after location enrichment, which can discover additional removed postings.

Destination HTML is retained under the guest identity. Metadata extraction reuses this HTML
without reserving another language/classification slot, including when that budget is exhausted.
Scheduled batches still reserve their normal distinct-ID capacity.

Existing batch tests need isolated report state. Their backwards-compatible two-line reset is
delivered first in test-only #396 (nine cases passed on main). #396 merged as c5b363e;
#395 is now rebased onto main and retargeted to main. This keeps the revised
implementation slice within 200 code/test changed lines and three code/test files.
Regression coverage exercises cross-consumer failure reuse, location-to-language reuse at cap
zero, locale aliases and removal outcomes through both language and location consumers.
Final repaired-branch validation: 1,185 offline tests passed; Ruff and git diff --check passed.
The revised #395 delta is exactly 200 code/test changed lines across three files.
