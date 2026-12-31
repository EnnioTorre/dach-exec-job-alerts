# Story 3 query dispositions

Baseline: main `9990d1f`; Story 2's corrected report (#389) identifies six candidates.
No removals, keyword changes, role-gate changes or LinkedIn requests in this story.

## Decisions

| Source | Disposition | Evidence and rationale |
|---|---|---|
| karriere_at_software | Replace software-engineering with head-of-software | Three distinct healthy zero-contribution observations; broad developer results. Valid executive search route and sample described below. |
| karriere_at_cloud | Replace cloud-engineering with head-of-it | Three distinct healthy zero-contribution observations; broad cloud/DevOps results. Move to IT leadership rather than general cloud engineering. |
| karriere_at_hoe | Retain/defer | Latest raw artifact retained 17 distinct rows despite zero pool contribution; overlaps and non-IT engineering need further analysis. Do not discard a potentially useful leadership search. |
| jobs_ch | Retain/defer | Two fetched rows but none retained under this source. Original dedup attribution cannot be recovered; removal is unjustified. |
| stepstone_at_hoe | Retain/defer | Two fetched rows but none retained under this source; same attribution limit. |
| linkedin_frankfurt_0 | Retain/defer | Seven retained rows from ten fetched in the latest successful run. Examples are industrial/electrical leadership; changing a shared city set would affect positive queries. No LinkedIn fetch or shared-set edit. |

Observations: the three usable publication runs are 52492119034, 52519222018 and 52769555072,
except where the corrected report marks health unknown/failed. See Story 2 report.json for
per-run counts and health. Failed runs do not establish non-publication.

Latest raw evidence from retained job-data-52769555072: karriere_at_software retained 18 unique
postings, including Senior Software Developer .NET, and karriere_at_cloud retained 15, including
DevOps Engineer (Cloud Infrastructure). Both sources have zero attributed pool/shortlist/published
contribution in the corrected five-run report. No attributed published row needs replacement
coverage. Lost original attribution remains unknown, so neither source is removed.

## Replacement validation (2026-12-31)

Fetched public Karriere listing pages with curl (no credentials or LinkedIn requests):

- `/jobs/head-of-software`: title "Head of Software Jobs", headline "119 Head of Software Jobs".
- `/jobs/head-of-it`: title "Head of IT Jobs", headline "366 Head of IT Jobs".

Parsed each downloaded page using the existing parse_karriere_at, with
_fetch_job_page_language replaced by a no-op for the final offline measurement, then deduplicated
using the shared identity helper and ran the unchanged strict/relaxed role gates:

| Replacement | Distinct parsed postings | Role-gate matches | Same-source prior URL overlap | Other-source prior URL overlap |
|---|---|---|---|---|
| head-of-software | 18 | 2 | 0 | 1 |
| head-of-it | 18 | 11 | 0 | 1 |

Prior URL comparisons use the latest raw artifact, not complete original source provenance.
These samples show valid routes and plausible role contribution, not improved final ranking or
long-term usefulness; evaluate new definitions as new variants in later daily-run analysis.
An initial exploratory gate measurement attempted optional language lookups and received TLS
errors; those were not used as usefulness evidence. The final counts above disable those lookups.

Examples: Head of Software Delivery & Implementation, own posting `/jobs/7912703`, and Leitung
Informationstechnologie / Head of IT, own posting `/jobs/10043139`. The committed distilled fixture
uses those observed title/ID pairs and synthetic employer/location fields, not copied full pages.

## Compatibility

Keep existing source names to preserve parser routing and historical funnel identity.
The effective URL changes create separate query variants in the analyser. In particular,
karriere_at_cloud is a legacy identifier now targeting IT leadership, not cloud IC jobs.
The registry notes explain this naming choice. No previously positive or inconclusive source
definition changes. The four deferred candidates remain active; no claim of complete pruning.

## Validation

Offline config/parser tests verify both replacement URLs and own posting links, registry loading,
stable source names, and unchanged deferred queries. Tests never fetch job boards.
Full regression suite and Ruff must pass before opening the implementation PR.
