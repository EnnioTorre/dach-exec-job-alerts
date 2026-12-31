# Story 2 query-usefulness report

Generated 2026-12-31 by `analyze_queries.py`; complete per-query evidence is in [report.json](report.json).
Parent: PR #383; specification and Story 1 finalisation are in PR #388.

## Method and provenance

Downloaded retained job-data artifacts and complete logs with `gh run download` and `gh run view
--log`. Historical sources.json and position_filter.json came from each run's headSha using
`git show <sha>:<path>`, not today's registry. Read actual issue bodies using `gh issue list`.
No job board was queried. All five specified runs had retained artifacts and logs.

| Run | Conclusion | Publication evidence |
|---|---|---|
| 52492119034 | success | #357 |
| 52519222018 | success | #370 |
| 52743287864 | failure | Unknown: no actual created-issue body available |
| 52761955500 | failure | Unknown: no actual created-issue body available |
| 52769555072 | success | #387 |

Layout: `<evidence>/<run-id>/run.json`, run.log, sources.json, position_filter.json, and downloaded
jobs_raw.json, jobs_pool.json and jobs_ranked.json (nested artifact directories supported).
Root issues.json contains issue URL and body records. run.json contains databaseId, headSha and
conclusion from `gh run view --json databaseId,headSha,conclusion,createdAt`.

Reproduce, after collecting the same evidence:

```bash
python3 .github/scripts/analyze_queries.py /tmp/dach-analysis-input > report.json
```

Useful means at least one row reached the pool/shortlist or is attributable to an actual published
issue table link. Candidate means at least three comparable healthy observations with zero
positive contribution and known publication outcome from an actual created-issue body. Repeated
records of one run count only once. Absence of a log marker does not prove non-publication.
Positive raw results and a source log block
without recorded fetch errors establish healthy fetches. Zero raw counts alone do not.
Changed effective query URLs form separate groups. Incomplete/blocked evidence is inconclusive.

## Findings

69 historical source/query variants: **54 keep, 6 candidates, 9 inconclusive**.
45 per-run published-row attribution records are protected (not 45 unique postings).

| Candidate source | Healthy observations | Recommendation for Story 3 |
|---|---|---|
| jobs_ch | 3 | Investigate parser/results and overlap before replacement |
| karriere_at_cloud | 3 | Narrow broad cloud search; check dedup overlap first |
| karriere_at_hoe | 3 | Investigate overlap with karriere_at_cto; do not blindly remove |
| karriere_at_software | 3 | Narrow broad software search; check overlap first |
| linkedin_frankfurt_0 | 3 | Review city-query yield; two additional observations failed |
| stepstone_at_hoe | 3 | Review parse/overlap before replacement |

The old google_indeed_at and google_stepstone_at variants, linkedin_zurich_0 and stepstone_at_cto
are now inconclusive: they lack three distinct healthy runs with an available publication body.
The current google_stepstone_at variant still has positive evidence and stays.

No registry or keyword edits in Story 2. These are investigation/replacement candidates, not
automatic removal approvals. Current sources with positive evidence stay; historical variants
must not override current variants.

## Limits and next step

Deduplication can assign a posting to another source before raw/pool/ranked artifacts are written.
Searching all three artifacts against actual published links protects surviving attribution, but
cannot reconstruct lost provenance. An apparent zero-contribution query may still discover
duplicate useful jobs. Story 3 must examine overlap before removal.

Final issue tables, not ranked shortlist membership, establish publication. Warning links are
excluded. Missing issue bodies or artifact stages never count as known zero yield. Logs do not
prove complete parse success, and this short two-day window does not establish long-term value.

Run revisions, effective URLs, individual counts, health and protected title/URL records are in
report.json. Retain or replace evidence-backed queries in Story 3, without changing role gates.

Review correction: the retained report observations were reclassified with failed-run publication
outcomes changed to unknown. No new scrape or evidence was introduced; only the inference rule
changed. The script now uses the same conservative rule when regenerating from original inputs.
