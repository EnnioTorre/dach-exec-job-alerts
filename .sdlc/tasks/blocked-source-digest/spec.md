---
id: spec-blocked-source-digest
status: complete
created: 2026-12-07
deviations:
  - description: "Normalize U+2028/U+2029 and render blocked records as separate Markdown list items in both issue paths"
    reason: "Review on #250 found Unicode line separators and Markdown paragraph folding could make public digest output ambiguous"
    spec-update-needed: false
  - description: "Added malformed-sidecar, invalid-count, hostile HTML/autolink, and populated-main-branch coverage"
    reason: "Review on #250 identified error and publication paths that needed explicit regression tests"
    spec-update-needed: false
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 5"
---

# Specification: Digest header lists blocked sources (F4)

## Context

Story 4 (#244, merged) adds `blocked_sources` to `/tmp/jobs/jobs_raw.json`, with the source name as
the key and `host`, `cause`, and `collected_before_block` in each record. This story carries that
metadata into the published GitHub issue. Without it, readers cannot tell that missing or thin
results may be caused by blocked boards.

**Value (from the plan, unchanged):** user — the digest reader knows which boards were blocked that
day and that results may be thin.

**BACs:** BAC-27 (list blocked sources in the digest) and BAC-26 (each StepStone source contributes
a posting or is reported).

**INVEST re-check:** I✓ — Story 4's producer is merged in #244; V(user); E✓ — the current loader,
both digest branches, and the raw producer were inspected; S:S; T✓. PR #245 contains the separate
finalisation record for #244 and is still open; it does not block this story's implementation
dependency.

## Dependencies

- **Blocked by:** `blocked-source-record` (Story 4, merged #244), which produces the
  `blocked_sources` object in `jobs_raw.json`.
- **Blocks:** none.

## Architecture Approach

1. Keep the existing ranked/enriched artifact as the source of digest jobs and other fields. Add
   `RAW_JOBS_PATH = "/tmp/jobs/jobs_raw.json"` in `create_issue.py`; `load_data()` reads its
   `blocked_sources` as an optional sidecar and attaches the validated records to the returned data.
   The test can monkeypatch this path.
2. The raw sidecar is authoritative for block metadata. Do not retain a `blocked_sources` value
   inherited from an older ranked/enriched artifact if the raw sidecar is missing or unreadable.
   A missing file, filesystem read error, invalid JSON, non-object JSON, or missing/invalid
   `blocked_sources` must not prevent the digest from being produced. Emit a warning to stderr for
   unreadable or malformed data; missing metadata may simply produce no blocked-source lines.
3. Validate the container and each record before rendering:
   - source name, host, and cause are non-empty strings;
   - `collected_before_block` is an integer greater than or equal to zero (a boolean is not a
     valid count);
   - skip malformed records with an explicit warning; one bad record must not suppress valid
     records or abort digest generation.
4. Reuse one blocked-source line formatter in both `format_body()` and `main()`'s no-jobs branch.
   The latter currently constructs its own body and never calls `format_body()`; it must still
   report blocked sources when the scrape returns no jobs.
5. Add one line per valid record, sorted by source name for deterministic output. Keep the
   established `Blocked: <source> (<host>, <cause>, N jobs collected...)` shape. For a `timeout`
   record, the source may have been skipped by the same-brand breaker rather than making its own
   request; word the line neutrally so it does not claim that this exact host received a timed-out
   request. For example, identify it as a timeout or same-brand breaker skip and say how many jobs
   were collected before the source became unavailable. For `HTTP 403`, say that N jobs were
   collected before the block.
6. Treat source name, host, and cause as untrusted text because these values are written into a
   public GitHub issue. Escape Markdown metacharacters and normalize line breaks/control characters
   (including U+2028/U+2029) so values cannot create links, headings, extra digest lines, or alter
   surrounding Markdown. Render each blocked source as its own Markdown list item in both issue paths.
   Keep the count numeric and render it as a decimal integer.

The raw file may be from a later validation-loop scrape than the ranked/enriched job artifact.
This story reports the latest raw block metadata without changing that pipeline behavior; the
known cross-pass consistency issue remains a follow-up in the plan.

## Files to Modify

| File Path | Change Description | Target Function/Component |
|-----------|-------------------|---------------------------|
| `.github/scripts/create_issue.py` | Add the raw sidecar path, optional safe metadata loading, shared blocked-source rendering, and include it in both non-empty and no-jobs issue bodies | `load_data`, `format_body`, `main` |
| `.github/tests/test_create_issue.py` | Verify loading, rendering, failure tolerance, escaping, and the no-jobs branch without network or `gh` calls | `TestFormatBody`, new loader/main tests |
| `docs/data-flows.md` | Show the raw metadata sidecar flowing into the digest and note that jobs still come from ranked/enriched data | Read path sequence |

No new files are needed; the existing digest script, test module, and data-flow diagram cover the behavior.

## Data and Contract Mappings

| Source | Source field and runtime population | Digest target | Handling |
|--------|-------------------------------------|---------------|----------|
| `jobs_raw.json` written by Story 4 | Top-level `blocked_sources`; always present in new output, `{}` if no blocks | `data["blocked_sources"]` | Read independently from the existing ranked/enriched jobs file; older or missing raw files are allowed |
| `blocked_sources` mapping | Key is the source name; each value contains `host`, `cause`, and `collected_before_block` | One rendered line per valid source | Require non-empty strings and a non-negative integer count; skip malformed entries with a warning |
| Existing `jobs_enriched.json` / `jobs_ranked.json` | Existing artifact selected by current `load_data()` precedence | Jobs, date, stats and ranking fields | Preserve current precedence and behavior; do not make raw metadata a prerequisite for digest creation |

## Key Patterns to Follow

| Pattern | Reference Implementation |
|---------|------------------------|
| Pure Markdown formatting from a data mapping | `.github/scripts/create_issue.py:format_body` |
| Markdown table escaping for rendered job fields | `.github/scripts/create_issue.py:format_body` (`_cell`) |
| Explicit, non-fatal warning for optional output metadata | `.github/scripts/create_issue.py:ensure_label` |
| Offline unit tests with monkeypatched dependencies | `.github/tests/test_create_issue.py` |

## Existing Code to Reuse

| Existing Asset | Location | How to Reuse | Why Not Create New |
|---------------|----------|--------------|-------------------|
| Ranked/enriched artifact selection | `.github/scripts/create_issue.py:load_data` | Preserve the current job-data precedence, then attach optional raw metadata | Replacing or duplicating the job-artifact loader risks changing the existing digest input |
| Digest formatter | `.github/scripts/create_issue.py:format_body` | Add a shared blocked-source section and invoke it for both digest paths | The story extends the existing issue body rather than creating another publisher |
| `main()` no-jobs branch | `.github/scripts/create_issue.py:main` | Reuse the same line formatter when constructing the no-listings issue | It is the existing publication path when `jobs` is empty |
| Test fixtures and monkeypatch patterns | `.github/tests/test_create_issue.py` | Extend existing data fixtures and patch paths / issue calls for loader and main tests | The existing tests already exercise formatting without network or GitHub calls |

## Verification Criteria

### Component Tests (CT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `test_digest_header_lists_blocked_sources` | Functional | Each valid source appears once with source, host, cause, and N in deterministic order; timeout wording allows for a same-brand breaker skip | Reader unaware of missing boards | BAC-27 |
| `test_digest_header_omits_blocked_line_when_none` | Functional | Missing, empty, or wholly malformed block metadata adds no blocked-source line | Misleading header | BAC-27 |
| `test_digest_survives_missing_raw_file` | Non-Functional | Missing or unreadable/malformed raw metadata does not prevent digest data loading or body formatting; an existing ranked/enriched artifact remains usable | Report feature blocks the digest | BAC-27 |
| `test_digest_survives_malformed_raw_metadata` | Non-Functional | Invalid JSON, non-object metadata, wrong field type, and read errors warn and fall back to no blocked-source records while ranked data remains available | Malformed sidecar blocks issue publication | BAC-27 |
| `test_digest_header_escapes_untrusted_fields` | Functional | Malicious Markdown metacharacters and newlines in source name, host, or cause cannot create links, headings, or additional lines; malformed records are skipped without losing valid records | Public issue content is altered by malformed metadata | BAC-27 |
| `test_digest_malformed_records_warn_and_render_no_lines` | Functional | Boolean, string, and negative counts are rejected with warnings and no blocked-source output | Invalid counts are published as trusted metadata | BAC-27 |
| `test_no_jobs_digest_includes_blocked_sources` | Functional | `main()`'s empty and populated issue bodies contain blocked-source lines and retain their existing title/body paths, without network calls | A blocked scrape publishes no explanation | BAC-27 |

### Acceptance Verification (UAT)

| Test Name | ITPF Test Type | What it verifies | Risk mitigated | BAC |
|-----------|----------------|------------------|----------------|-----|
| `uat_stepstone_sources_contribute_or_are_reported` | Acceptance | On the first scheduled run after merge, each StepStone source has at least one posting or appears in the digest's Blocked section; timeout wording may clarify a same-brand breaker skip | Silent board loss continues | BAC-26 |

The CT methods above and the Story 5 tests in the plan cover sidecar failures, malformed records, both publication branches, and public Markdown safety. Review refinements extend control normalization to U+2028/U+2029 and use separate Markdown list items in both issue paths.

## Blast Radius

- **Files directly modified:** `.github/scripts/create_issue.py`, `.github/tests/test_create_issue.py`, `docs/data-flows.md`.
- **Dependent systems affected:** `load_data()` reads the raw scrape sidecar in addition to the existing ranked/enriched artifact; `format_body()` and `main()` publish the line in normal and no-jobs GitHub issues.
- **Regression risk:** malformed/missing metadata could break issue creation, or unescaped fields could corrupt public Markdown. Optional read handling, per-record validation, explicit warning logs, and focused tests guard these paths.
- **Known limitation:** the latest `jobs_raw.json` block metadata may describe a different validation-loop pass than the selected ranked/enriched jobs; this story does not change artifact consistency.

## Security Surface

- **New attack surface:** fields from a JSON sidecar are inserted into a public GitHub issue body.
- **Data sensitivity:** no credentials or personal data are required; host, source name, cause, and count are operational metadata.
- **Auth/authz changes:** none.
- **Input validation:** validate top-level and per-record shapes, reject non-string text fields and boolean/negative counts, and escape all rendered strings.

| What it must do | Verified by |
|---|---|
| Prevent malformed source name, host, and cause values from creating Markdown links, headings, or extra lines in the public issue | `test_digest_header_escapes_untrusted_fields` |
| Ensure one malformed record does not abort rendering or suppress valid records | `test_digest_header_escapes_untrusted_fields` |

## Test Data Requirements

- **Fixtures needed:** none; write small raw JSON sidecars under `tmp_path` and monkeypatch `RAW_JOBS_PATH`.
- **Seed data:** one ranked/enriched data mapping with at least one job, plus a raw sidecar containing two valid blocked-source records.
- **Edge case data:** missing raw file; permission/read failure; invalid JSON; top-level list instead of object; missing/empty `blocked_sources`; malformed entry; boolean and negative counts; empty and multiline strings; Markdown link, heading, backtick, and pipe metacharacters; zero-job digest with a blocked record; `timeout` and `HTTP 403` causes.

## Out of Scope

- Changing the scrape-time record schema or how `fetch()` distinguishes a real timeout from a same-brand breaker skip.
- Making ranked/enriched jobs and raw metadata originate from the same validation-loop pass; tracked as a plan follow-up.
- Preventing `ai_suggest_sources.py` from proposing URLs on a blocked host; tracked as a plan follow-up.
- Changing job selection, ranking, issue title, or the existing ranked/enriched file precedence.
- Any Jira ticket creation.
