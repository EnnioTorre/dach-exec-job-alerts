# Story 4 implementation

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

Story 4b final validation: 1,179 offline tests passed; targeted location/provider suite:
31 passed. Ruff and git diff --check passed. Code/test delta: 172 changed lines across
three files; SDLC records excluded. Broader obsolete search-path retirement remains Story 10
under plan revision R1 (#394), after search/source callers migrate in Stories 5/6.
