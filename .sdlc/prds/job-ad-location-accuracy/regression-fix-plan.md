# Regression repair plan: published digest correctness

Status: implemented and verified in combined acceptance.
Requested: 2026-12-23.
Parent: [existing location-accuracy PRD](prd.md).

## Delivery freeze

This repair backlog paused new functionality and additional PRDs until all four
defect classes passed combined publication acceptance. The audit of digest
[#339](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/339) is recorded
in the [delivery plan](plan.md#publication-regression-repair-closeout). The
freeze ended when #345 merged into `main` on 2026-12-28. Follow-up fixes merged
in #351 and passed the combined live audit of digest #352. Story 17's separate
operational acceptance remains pending; see the delivery plan.

The user regards these as regressions. Treat all four as release-blocking defects;
establish introduction commits with saved-output comparisons or git history
where possible. Do not claim a proven causal regression without that evidence,
and do not delay repairs while determining attribution.

## Confirmed evidence and limitations

- Digest #306 contains two rows with the identical Journi URL
  `https://at.linkedin.com/jobs/view/cto-at-journi-4501388190`, one with a
  decorated search title and no company. Rank's `fingerprint` uses title/company,
  so those two representations are distinct.
- In #306, Journi is now `Wien, Wien, Österreich` and the Rubrik/Arbeitnow
  `gtm-tech-lead-ai-munich-256699` row is `München, Bayern, Deutschland`.
  These fixes are on the unmerged #302 branch; older digests remain unchanged.
- Action `51294921642` (head `397463b`) still published five unknown-place/region
  rows. One is a confirmed failure: jobs.ch posting
  `b15c5369-8e30-4ce8-a255-1e9be01532d5` has own JSON-LD `addressRegion: Bern`.
  The existing reader returns `Bern, CH` when supplied that page.
- Digest #305 includes the reported Hofer "Head of Space Engineering" posting
  `4487491305`. Location recovery does not establish IT-role relevance.
- Expiry dropping currently checks LinkedIn IDs recorded as HTTP 404. That is
  insufficient evidence of coverage for closed ads returning 200, `validThrough`,
  other providers, or rows appended later.
- Blocked requests, rate limits and exhausted budgets do not prove absence of
  job-location evidence or prove that an ad is active.
- The test Actions published #303-#306. They are test-run outputs, not proof of
  readiness; do not silently edit/delete those issues to conceal the defects.

## Execution order

First capture offline failing reproductions for all four classes from the saved
run artifacts and own-ad HTML. Then deliver small repair PRs in the order below,
followed by a combined acceptance run. Shared scraper/rank changes are sequential.
Keep PRs within project size limits; split tightly coupled changes into dependent
repair PRs rather than dropping negative tests to fit.

### R1 - One published row per posting identity

**Goal:** the Journi URL appears exactly once, regardless of source, title
decoration, company spelling, AI rewriting, URL tracking or LinkedIn host/slug.

- Introduce/reuse a shared stable posting-identity helper after inspecting prior
  URL normalization. Prefer LinkedIn job ID on validated LinkedIn hosts and
  canonical application URL for other providers; retain title/company fallback
  only when no usable posting identity exists.
- Preserve distinct job IDs with the same title/company. Do not strip semantic
  query parameters on providers where they identify different postings.
- Collapse copies before merit/pool selection and again at authoritative final
  ranking/publication boundaries. The digest must not regain duplicates after
  second-pass scraping or AI enrichment.
- Deterministically retain/merge the strongest verified own-ad metadata:
  concrete title/company, explicit location, body and criteria. Do not combine
  different jobs or keep an empty search copy over the verified API copy.
- Correct unique-source/funnel counts affected by collapsing duplicate copies.

**Likely surfaces:** scraper family dedup, pool, rank fingerprint/dedup,
second-pass inputs and issue formatter (final guard).

**Required tests:** identical Journi URL with different titles/company => one;
LinkedIn numeric/slug/locale/tracking variants => one; same title/company with
different job IDs => two; generic URL semantic-query negatives; metadata survives
collapse; second-pass/AI cannot reintroduce duplicates; deterministic counts.

### R2 - Expired or closed postings must not publish

**Goal:** known expired ads are excluded across all discovery and append paths.

- Determine the reported expired entries from actual digest artifacts and verify
  their own pages; save the exact evidence and timestamp.
- Handle trustworthy own-ad expiry evidence: 404/410, own `JobPosting.validThrough`
  in the past, and provider-specific "applications closed/no longer accepting"
  state scoped to the current posting. A 200 response alone is not proof of activity.
- Normalize timezone/date-only comparisons against an explicit test clock.
  Do not classify a recent publication date as an expiry date.
- Propagate state by posting identity so search copies cannot survive an expired
  API/detail copy. Apply the authoritative gate after second-pass/AI additions.
- Missing/blocked availability checks are unverified, not expired and not active.
  If a prospective published row cannot be verified within existing bounds,
  surface it explicitly and fail acceptance rather than certify it as active.
- Preserve parser fetch/parse error logging and fail-loud service behavior.

**Likely surfaces:** scraper detail parsers and caches, second pass, final rank gate.

**Required tests:** 404/410; expired/future/absent `validThrough`; closed 200 page;
recommendation/footer expiry text ignored; timezone boundaries; search duplicate
of expired posting; late-added expired row; 429/timeout not mislabeled expired.

### R3 - Preserve explicit job locations end to end

**Goal:** unknown place/region is permitted only when the own ad has no usable
explicit city/region evidence. Country-only/remote ads must remain appropriately
unknown rather than acquire a fabricated city.

- Reuse #302's tested LinkedIn old/current header selectors, own-page guards,
  API/search header reuse, Vienna/Munich cache aliases and same-country precision
  preservation, reviewing each against saved actual HTML.
- Resolve `Zurich` through the verified `Zürich` cache entry before consulting
  any legacy negative result for the English spelling.
- Trace the remaining Bern failure through raw -> pool -> AI -> rank -> digest,
  including fetch-cap exhaustion and cache behavior. Fix coverage at the relevant
  bounded stage, not by hardcoding an example or guessing from search titles.
- Explicit own-ad location metadata, a labeled workplace field, or a direct
  statement that the advertised role is based in a place counts as evidence.
  Incidental mentions of offices, customers, headquarters, or recommended jobs
  do not identify this posting's workplace.
- An EU-wide label is not a city or proof of a workplace in the target area.
  Exclude EU-only ads unless their own posting supplies a verifiable location.
- Distinguish genuinely absent evidence, unparseable evidence, exhausted lookup/
  page budgets, blocked fetches and AI precision loss. Do not conflate them.
- Retain verified coordinates/region through safe AI spelling rewrites, while
  allowing an evidence-backed correction to another country or another city.
- Preserve geocode error propagation; never assign country-center coordinates
  as if they were the stated city's distance. Unknown city distance stays unknown.
- Changes to coverage budgets must be bounded, documented and tested for traffic
  and runtime; do not silently bypass provider rate limits.

**Likely surfaces:** page enrichment, location resolver/cache, rank re-normalization,
AI metadata contract and final issue fields.

**Required tests:** Imagetwin and both Journi copies => Vienna; Rubrik => Munich;
jobs.ch metadata => Bern; metadata-only and labeled-body workplace fields;
country-only/remote/missing location => no invented city; 429/cap => unverified
not "no location"; AI rewrites preserve precision; real country correction;
coordinates/distance correspond to the retained city; final output assertions.

### R4 - Reject non-IT engineering leadership

**Goal:** Hofer's space-engineering role does not publish unless verified own-ad
evidence establishes executive software/IT responsibility under the existing PRD.

- Save and inspect the Hofer posting's actual responsibilities and criteria;
  do not decide from the title alone or ban every use of "space".
- Trace strict gate, relaxed shortfall gate, pool, AI metadata and second pass.
  Search-result decoration must not supply a false IT signal.
- Existing non-IT exclusions outweigh generic "engineering", incidental software/
  digital-tool mentions, or AI's positive relevance label.
- Ambiguous management titles require relevant own-ad software/IT responsibility.
  Keep legitimate software/platform leaders and software engineering in aerospace.
- Shortfall filling must never relax the IT-only restriction or resurrect a reject.

**Likely surfaces:** shared position filter, strict/relaxed rank gates, retained
posting evidence, AI/second-pass contracts.

**Required tests:** actual Hofer fixture rejected in strict and relaxed modes;
industrial/space/mechanical cases with incidental software words rejected;
genuine aerospace software/platform leader retained; missing evidence not
positively certified by AI; low-count fallback cannot reintroduce rejected rows.

## Combined release gate - all four fixes required

1. Offline fixtures reproduce each defect before its fix and pass afterward.
   Run targeted tests, full pytest, existing linters and diff checks.
2. Replay a saved complete pipeline artifact set through the repaired stages,
   including AI-enabled and disabled inputs and second-pass additions.
3. Run the actual workflow on the repaired branch. Audit the **published digest**,
   not just raw scrape rows or the Action conclusion. Avoid repeated live runs
   until deterministic replay passes; each run may publish a real issue.
4. Produce a per-row audit of stable identity, own-ad activity evidence,
   explicit location evidence/absence, coordinates and IT-role evidence.
5. Required outcomes:
   - zero duplicate posting identities;
   - zero known expired/closed ads;
   - zero non-IT roles, including the verified Hofer negative case;
   - zero unknown city/region rows with usable explicit own-ad city/region evidence;
   - every remaining unknown explained by verified absence of usable evidence;
     inaccessible/capped rows are unresolved and cannot pass acceptance;
   - Journi appears once with Vienna, Rubrik with Munich, Imagetwin with Vienna,
     and the jobs.ch example with its stated Bern region if still active;
   - existing count/source thresholds are met by the rendered Top 15 itself.
     Rows filtered out or ranked below the cutoff cannot satisfy those floors.
6. Attach run/digest links and the actual audit results to the repair PRs.
   A failing criterion keeps the backlog open and feature delivery frozen.

## Completion and resumption

Only after the combined gate passes should all four repair items be marked done,
Story 18 be finalized, and feature/new-PRD work resume. Story 17's operational
warm-up/BAC-20 check remains separate; it does not waive these correctness gates.
