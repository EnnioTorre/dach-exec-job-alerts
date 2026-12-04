## Finalisation Summary

### Correction Analysis

**Corrections identified:** 3

- **Review, security (link taken from raw href):** the spec matched only the start of the href (`/jobs/<id>`) and
  then kept the whole raw href. A suffix such as `/jobs/1/x)](https://evil.example)` could reach the digest,
  where `create_issue.py` writes `[title](url)` unescaped. The spec had no Security Surface section, although the
  parser reads untrusted third-party HTML and its output is rendered as Markdown.
  Prevention: when a parser takes a URL from untrusted HTML, rebuild it from validated parts (host + id) rather
  than passing the raw value on. Fixed in 356261e.
- **Review, test (case mismatch):** the regex used `re.I`, but the prefix check `startswith("http")` was
  case-sensitive, so `HTTPS://WWW.KARRIERE.AT/jobs/1` was prefixed twice. The two checks used different rules for
  the same value. Removed by the rebuild in 356261e.
- **Review, test (edge routes):** these routes had no test:
  - spaces around the href;
  - an absolute numeric link on another host;
  - an empty card;
  - the URL passed to `_market_lang_hint`.

  The spec's test table covered only the 3 plan routes plus the normal path. Prevention: the same rule as the
  security one. A validator named in the spec (accepted forms, rejected forms) gets a parametrised test with at
  least one row per form.

**Not corrected (judged non-issue):**
- **Gap-critic:** an expired-only page gives 0 rows, and the backfill then adds Arbeitnow rows labelled karriere.
  Rank's `_source_domain_ok` already drops them, so only the "active source" count is affected. This is
  pre-existing for any source with fewer than 2 rows.
- **Scope:** the stale doc anchors were pre-existing; refreshed anyway.

### Spec Deviations

2 intentional deviations, recorded in the spec frontmatter (`status: complete`, both `spec-update-needed: false`):
the link rebuild, and the extra tests plus doc anchors.

### Preventive Improvements

#### Deterministic Checks (1)

- **`digest-urls-are-safe-markdown`** (unit test, pytest), priority medium.
  - The change: a test in `.github/tests/test_create_issue.py` that renders a row whose `application_url`
    contains `)`, `]`, spaces or a newline, and asserts the rendered Markdown link cannot be broken out of (URL
    percent-encoded, or the row dropped).
  - Why: this covers every source, not only karriere. It closes the root cause the security review found.
  - Status: proposed, not applied.

#### Skill Customisation Signals (1)

- **specify-task (BEHAVIOUR):** the spec did not state the security surface of a parser that reads untrusted
  HTML into a field rendered as Markdown. The URL was kept raw instead of rebuilt from validated parts, and the
  validator's accepted and rejected forms had no per-form test rows.

#### Documentation Changes (0)

`docs/building-blocks.md`, `INDEX.md` and `patterns.md` were reconciled in #241.

### Artifact Updates

- **Docs:** No updates needed.
- **Plan:** S3 is marked merged (#241), and its test lists were updated in #241.
- **Spec:** `status: complete`, with 2 deviations recorded.
- **ADRs:** None.

---
*Automated by `/rbi-sdlc-fundamentals:finalise-pr`*
