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
| 52743287864 | failure | No issue-created marker in complete run log |
| 52761955500 | failure | No issue-created marker in complete run log |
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
positive contribution and known publication outcome. Positive raw results and a source log block
without recorded fetch errors establish healthy fetches. Zero raw counts alone do not.
Changed effective query URLs form separate groups. Incomplete/blocked evidence is inconclusive.

## Findings

69 historical source/query variants: **54 keep, 10 candidates, 5 inconclusive**.
45 per-run published-row attribution records are protected (not 45 unique postings).

| Candidate source | Healthy observations | Recommendation for Story 3 |
|---|---|---|
| jobs_ch | 5 | Investigate parser/results and overlap before replacement |
| karriere_at_cloud | 5 | Narrow broad cloud search; check dedup overlap first |
| karriere_at_hoe | 5 | Investigate overlap with karriere_at_cto; do not blindly remove |
| karriere_at_software | 5 | Narrow broad software search; check overlap first |
| linkedin_frankfurt_0 | 3 | Review city-query yield; two additional observations failed |
| linkedin_zurich_0 | 4 | Review city-query yield; one additional observation failed |
| stepstone_at_cto | 3 | Review parse/overlap; two additional observations failed |
| stepstone_at_hoe | 5 | Review parse/overlap before replacement |
| google_indeed_at, old keyword definition | 3 | Already changed; current variant is inconclusive after only two observations |
| google_stepstone_at, old keyword definition | 3 | Already changed; current variant has positive evidence and must be kept |

No registry or keyword edits in Story 2. These are investigation/replacement candidates, not
automatic removal approvals. Current sources with positive evidence stay; historical candidates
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
