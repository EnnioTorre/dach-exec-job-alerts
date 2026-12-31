---
id: fetch-engine-core
status: implemented
created: 2026-12-31
---

# Story 1: Fetch engine core

Parent: PR #383, resilient-fetch-engine PRD and delivery plan. Implementation: PR #384.

## Scope

An unwired, single-threaded scheduler in `.github/scripts/fetch_engine.py` with offline tests.
No scraper, publication, configuration or workflow behaviour changes in this story.
Source adapters and publication's hard-failure policy are delivered by later stories.

## Acceptance criteria

- Reports retain input order, even when another domain runs during a retry cooldown.
- A transient result retries at most five times total, waiting 30/60/120/180 seconds.
- Cooldowns apply to all units on the supplied domain, including after final exhaustion.
- OSError (including request failures) and RuntimeError from a step become explicit transient
  reports with exception type and reason; programming errors outside that contract propagate.
- Permanent and failed results terminate without retry; invalid result status raises ValueError.
- The scheduler waits only when no unit is ready, and never sleeps past its overall deadline.
- Budget expiry fails all pending units, preserving attempt counts and the last reason.
- Failed units have no substitute page or synthetic job value.
- Invalid attempt counts, empty/non-positive/non-finite backoffs and invalid budgets raise.

The deadline bounds scheduling and sleeps, not a synchronous callback already executing.
Adapters must supply their own bounded HTTP timeouts. Domain identifiers are supplied by adapters;
LinkedIn subdomains must share a key when those adapters are wired.

## Validation

Tests use fake clocks and callbacks only; no HTTP requests or real sleeps. Terminal results,
exception handling, deterministic ordering, attempts, deadlines and invalid configuration are
covered in `test_fetch_engine.py`. Existing pipeline tests must remain green.
