---
id: spec-karriere-posting-link
status: complete
created: 2026-12-04
deviations:
  - description: "Link rebuilt as https://www.karriere.at/jobs/<id> from the captured id instead of the raw href"
    reason: "Review on #241: a suffix after the id reached the digest unescaped, and an uppercase scheme was prefixed twice"
    spec-update-needed: false
  - description: "Added TestParseKarriereAtHrefEdgeCases (14 cases + _market_lang_hint spy); refreshed stale parse_* line anchors in 3 docs"
    reason: "Review on #241: edge routes (whitespace, other hosts, empty cards) were untested; anchors were stale"
    spec-update-needed: false
parent: ../../prds/job-ad-location-accuracy/plan.md
story: "Story 3"
---

# Specification: karriere.at row links to its own posting (F3)

## Context

`parse_karriere_at` in `.github/scripts/scrape_jobs.py` takes the **first** `<a href>` in each card as the job
link. Some cards don't have a posting link first, so those rows get the wrong link.

Findings:

- **Run 47029610844:** 7 of 84 karriere rows link to a city page instead of a posting:
  - `/jobs/wien` ×4, including "Technische Leitung (CTO) (m/w/d)" from Story 2;
  - `/jobs/graz`, `/jobs/holzhausen` and `/jobs/f%C3%BCrstenfeld`, one each.
- **Live check of `https://www.karriere.at/jobs/cto` (2026-12-04, kept for reference, not used in tests):**
  - The page has 15 ads: 9 active and 6 **expired** (`m-jobsListItem--inactive`, label "Abgelaufen").
  - An active card's first link is the title link `/jobs/<id>`, so active cards are parsed correctly today.
  - An expired card has **no** posting link. Its only link is the city pill (`a.m-jobsListItem__location`).
    That is where the city links come from: they are expired ads, not live postings with a misread link.
  - Today the parser makes 45 rows from this page: 14 distinct links, 18 rows with a city link or an empty link.
  - Prototype of this fix on the same page: 27 rows, **9 distinct links (one per active ad), 0 bad links**.
- **Rank's listing filter has a gap:** `rank_jobs.is_relevant` rejects `/jobs/[a-z-]+$` only. So
  `/jobs/f%C3%BCrstenfeld` is not rejected, and an expired ad can reach rank with a city link.

So the fix is the plan's: use the card's `/jobs/<numeric id>` link, and skip a card that has none. In practice the
"skip" route is what removes expired ads. The "posting link that isn't first" route guards against markup order.

**Value (from the plan, unchanged):** user — each karriere.at row opens its own job ad; distinct postings are no
longer merged by dedup or rejected as "listing" links.
*Note from the probe:* the rows that had a city link were expired ads. So this story removes dead rows (and frees
pool seats for live ones). It does not bring back live ads that were lost before.

**INVEST (re-checked):** I✓ V(user) E✓ S:S T✓.

- **I:** no dependencies.
- **E:** the root cause was confirmed on live markup, and the fix was prototyped.
- **S:** about 15 code lines plus 4 tests and a small fixture.

## Dependencies

- **Blocked by:** none. Stories 1 and 2 are merged (#235, #238) but are not needed.
- **Blocks:** none in the plan graph.

## Architecture Approach

In `parse_karriere_at`, replace `link_el = card.find("a", href=True)` with a posting-link lookup:

```python
_KARRIERE_POSTING_RE = re.compile(r"^(?:https?://(?:www\.)?karriere\.at)?/jobs/\d+(?:[/?#]|$)", re.I)

link_el = next((a for a in card.find_all("a", href=True)
                if _KARRIERE_POSTING_RE.match(a["href"].strip())), None)
if not title_el or link_el is None:
    continue
```

- **Posting link = path `/jobs/<digits>`.** It can be absolute (`https://www.karriere.at/...`) or relative.
  Anything else does not count as a posting link, including:
  - city links (`/jobs/wien`, `/jobs/f%C3%BCrstenfeld`);
  - company links (`/f/<name>`);
  - other hosts.
- **The first matching link wins.** On an active card this is the title link. If a card has more than one
  posting link, they point to the same ad.
- **A card with no posting link gives no row.** No empty-link row, and no city-link row.
- The rest is unchanged:
  - relative links still get the `https://www.karriere.at` prefix;
  - title, company and location are picked the same way;
  - `location` still defaults to "Austria";
  - `_market_lang_hint` is called with the posting URL.
- **Never raise.** `find_all` and `re.match` on a string attribute cannot raise for any parsed HTML. There is no
  new fetch.
- **Not changed:** the card selector. The regex also matches the card's inner wrappers
  (`m-jobsListItem__container`, `__dataContainer`), so one active ad still makes up to 3 rows with the **same**
  link. Scrape dedup by URL already merges them, which was true before as well. See Out of Scope.

## Files to Modify

| File | Change |
|------|--------|
| `.github/scripts/scrape_jobs.py` | `_KARRIERE_POSTING_RE` and the posting-link lookup in `parse_karriere_at`, plus a docstring |
| `.github/tests/test_scrape_jobs.py` | 4 tests (see Verification Criteria) |
| `.github/tests/fixtures/karriere_cards.html` | Trimmed card HTML: 1 active card + 1 expired card copied from the live page, plus 1 synthetic card where a city link comes before the posting link |

Docs: `docs/building-blocks.md` parser table, one line on the link choice.

## Key Patterns to Follow

- Parsers never raise and return `[]` on bad input (copilot-instructions "Parsers never raise").
- Tests use fixtures and make no live HTTP calls. Turn off the language page fetch with
  `monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)`, as the existing
  `_market_lang_hint` tests do.

## Existing Code to Reuse

- `_text`, `_market_lang_hint` (unchanged calls).
- The numeric-id idea already used in `rank_jobs.is_relevant` (`/jobs/\d+`).

## Verification Criteria

### Component Tests (CT)

All tests are in `.github/tests/test_scrape_jobs.py` and use the fixture with the page fetch turned off.

| Test | Route | Expectation | BAC |
|------|-------|-------------|-----|
| `test_parse_karriere_at_prefers_posting_link_over_location_link` | Synthetic card: city link `/jobs/wien` comes **before** a relative posting link `/jobs/10040815` | Row link is `https://www.karriere.at/jobs/10040815`, and `source_url` is the same | BAC-24 |
| `test_parse_karriere_at_skips_card_without_posting_link` | Real expired card: "Geschäftsführer / Managing Director (m/w/d)", only link `/jobs/f%C3%BCrstenfeld` | No row has that title, and every row's link matches `/jobs/\d+$` | BAC-24 |
| `test_parse_karriere_at_distinct_postings_have_distinct_links` | Whole fixture (3 cards: 2 with a posting link, 1 expired) | Set of row links == the 2 expected posting URLs, so every row has a posting link and different ads have different links | BAC-24 |
| `test_parse_karriere_at_keeps_active_card_fields` | Real active card: "CTO - Chief Technology Officer (w/m/d) / Maschinenbau", absolute title link `https://www.karriere.at/jobs/7919825`, company link `/f/hill-international` | Title, company `HILL International GmbH` and absolute link are kept. Guards against breaking the normal path | BAC-24 |

Example rows were checked against the real markup on 2026-12-04:

- The active card's first link is `https://www.karriere.at/jobs/7919825` (the title link).
- `_text` of its company element is `HILL International GmbH`.
- The expired card has only the city link.

### System / Integration Tests (ST · SIT)

None. The parser is a pure function, and its consumers (dedup, rank) are unchanged.

### Acceptance Verification (UAT)

After merge, on the next scheduled run, check `jobs_raw.json`: every `karriere_at_*` row's `application_url`
matches `/jobs/\d+$`. Run 47029610844 had 7 rows that did not.

## Blast Radius

The shared field `application_url` / `source_url` in `jobs_raw.json` changes **for karriere rows only**:

| Consumer | Effect |
|----------|--------|
| Scrape dedup (`scrape_jobs.py`, URL key) | Fewer duplicate-link groups. Expired ads no longer collapse into one city-link row |
| `backfill_source_jobs` (`SCRAPER_MIN_PER_SOURCE`=2) | No effect: each karriere page has about 9 live ads, far above 2 |
| `scrape_extra._parser_for` (AI-suggested karriere URLs) | Same parser, same benefit. No API change |
| `rank_jobs.is_relevant` listing filter | Receives fewer city links. Its `%`-encoded gap no longer matters for karriere rows |
| `create_issue.py` link filter | Unchanged and still passes `/jobs/<id>` |
| `pool_jobs` role gate | Expired rows such as "Technische Leitung (CTO)" no longer take a gate/pool seat |

There is no change to config, env vars or the envelope schema.

## Test Data Requirements

- `.github/tests/fixtures/karriere_cards.html` (about 40 lines) with 3 cards inside one wrapper:
  1. Active card, copied from the live page and trimmed: the title link `/jobs/7919825` plus the company link
     `/f/hill-international`.
  2. Expired card, copied from the live page and trimmed: the "Abgelaufen" label and only the city link
     `/jobs/f%C3%BCrstenfeld`.
  3. Synthetic card: a location pill `/jobs/wien` placed **before** an `<h2>` with the relative posting link
     `/jobs/10040815`, and a different title ("AI Adoption Manager (m/w/d)", from the run artifact).
- No personal data. Company names are public employers on a public job board.

## Deviations

- **Link rebuilt from the id (review on #241).** The link is now `https://www.karriere.at/jobs/<id>` built from the
  captured id, not the raw href. Reason: the raw href let a suffix (`/jobs/1/x)](https://evil.example)`) reach the
  digest, and an uppercase scheme was prefixed twice.
- **Extra tests (review on #241).** `TestParseKarriereAtHrefEdgeCases` covers canonical rebuild (spaces, uppercase,
  `http`, query, suffix), other hosts and city links giving no row, empty cards, and the URL passed to
  `_market_lang_hint`.
- **Docs:** refreshed the stale `parse_*` line anchors in `building-blocks.md`, `INDEX.md` and `patterns.md`.

## Out of Scope

- The card selector also matches inner wrappers, which makes up to 3 same-link rows per ad. Dedup merges them.
  Narrowing the selector is a separate clean-up.
- The rank listing filter gap for `%`-encoded city slugs. This story removes the karriere input for it. Other
  boards don't use the pattern.
- Other card parsers (`parse_stepstone`, `parse_jobs_ch`) that also take the first link. Not seen to fail in the
  run artifact.
- The `location` default "Austria".
