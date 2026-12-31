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
- Existing direct calls to the legacy language helper outside the scheduled linkedin_api path
  retain compatibility. Provider/search-result language probing is not migrated in this slice.
- Failed reports never contribute a page payload. Valid search cards still exist with unknown
  metadata; publication's authoritative verification and hard-failure policy remain Story 7.
- Caps and previously cached failures can leave shortlisted pages unavailable. Story 7 owns
  evidence top-up; this does not guarantee a cache hit for every eventual shortlisted posting.
- No live LinkedIn requests were made for implementation/verification.

The batch integration is a bounded Story 4 delivery slice; cross-source scheduling and legacy
provider detail probing remain explicitly deferred, not claimed complete.

## Verification

Offline cases cover 429 recovery, five-request exhaustion, terminal 404, empty 200, network
failure, fresh cache reuse, non-job JSON-LD and separate enrichment caps/metadata. Existing
parser tests retain healthy-path/card ordering behaviour. Full regression suite is run before push.
