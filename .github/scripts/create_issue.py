"""
Formats the final job digest and creates a GitHub issue via gh CLI.

Reads  /tmp/jobs/jobs_enriched.json  (preferred)
       /tmp/jobs/jobs_ranked.json    (fallback)

Exits 0 on success, 1 on failure.
"""

import json
import os
import re
import string
import subprocess
import sys
from datetime import date
from pathlib import Path

import copilot_client
from digest_validation import validate_digest
from job_expiry import expired
from job_identity import deduplicate_jobs
from locations import load_location_cache, save_location_cache
from scoring import _load_geocode_cache, _save_geocode_cache, ranking_weights_text

RAW_JOBS_PATH = "/tmp/jobs/jobs_raw.json"
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_MARKDOWN_SPECIALS_RE = re.compile(f"([{re.escape(string.punctuation)}])")


def _escape_markdown_text(value: str) -> str:
    text = _CONTROL_CHARS_RE.sub(" ", value).strip()
    return _MARKDOWN_SPECIALS_RE.sub(lambda match: "\\" + match.group(0), text)


def _blocked_source_lines(blocked_sources: object) -> list[str]:
    if not isinstance(blocked_sources, dict):
        if blocked_sources not in (None, {}):
            print("Warning: ignoring malformed blocked_sources metadata", file=sys.stderr)
        return []

    lines = []
    for source, record in sorted(blocked_sources.items(), key=lambda item: str(item[0])):
        if (
            not isinstance(source, str) or not source.strip()
            or not isinstance(record, dict)
            or not isinstance(record.get("host"), str) or not record["host"].strip()
            or not isinstance(record.get("cause"), str) or not record["cause"].strip()
            or isinstance(record.get("collected_before_block"), bool)
            or not isinstance(record.get("collected_before_block"), int)
            or record["collected_before_block"] < 0
        ):
            print("Warning: skipping malformed blocked-source record", file=sys.stderr)
            continue

        cause = record["cause"]
        timeout = cause == "timeout"
        cause_text = "timeout or same-brand breaker skip" if timeout else cause
        collected_text = "before unavailable" if timeout else "before the block"
        fields = (source, record["host"], cause_text)
        escaped = tuple(_escape_markdown_text(field) for field in fields)
        count = record["collected_before_block"]
        lines.append(
            f"- Blocked: {escaped[0]} ({escaped[1]}, {escaped[2]}, "
            f"{count} jobs collected {collected_text})"
        )
    return lines


def _load_blocked_sources() -> dict:
    try:
        with open(RAW_JOBS_PATH, encoding="utf-8") as f:
            raw_data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"Warning: could not read blocked-source metadata: {exc}", file=sys.stderr)
        return {}

    if not isinstance(raw_data, dict):
        print("Warning: ignoring malformed raw jobs metadata", file=sys.stderr)
        return {}
    blocked_sources = raw_data.get("blocked_sources", {})
    if not isinstance(blocked_sources, dict):
        print("Warning: ignoring malformed blocked_sources metadata", file=sys.stderr)
        return {}
    return blocked_sources


def load_data() -> dict:
    for path in ("/tmp/jobs/jobs_enriched.json", "/tmp/jobs/jobs_ranked.json"):
        if Path(path).exists():
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["blocked_sources"] = _load_blocked_sources()
            return data
    raise FileNotFoundError("No job data file found in /tmp/jobs/")


def ensure_label(label: str, color: str = "0075ca") -> bool:
    """Create the label if it doesn't exist; return True if successful or exists."""
    result = subprocess.run(
        ["gh", "label", "create", label, "--color", color],
        capture_output=True,
        text=True,
    )
    # Succeed if exit code 0, or if the label already exists (common error is "already exists")
    if result.returncode == 0:
        return True
    if "already exists" in result.stderr.lower():
        return True
    # Label creation failed; log it for debugging
    error_msg = result.stderr.strip() if result.stderr else "unknown error"
    print(f"Warning: label creation failed ({error_msg}); issue will be created without labels", file=sys.stderr)
    return False


def _source_perf_funnel_section(data: dict, stats: dict, jobs: list[dict],
                                digest_jobs: list[dict]) -> list[str] | None:
    """Render the honest Source-Performance section from the Story-8 per-source /
    per-family funnel (pool→reached→passed→shortlisted) in `jobs_ranked.json`.
    Returns None when no funnel is present (pre-Story-8 artifact) so the caller
    renders the legacy deduped-unique table instead."""
    funnel = data.get("ranked_funnel")
    funnel = funnel if isinstance(funnel, dict) else {}
    by_source = funnel.get("by_source", {})
    by_source = by_source if isinstance(by_source, dict) else {}
    by_family = funnel.get("by_family", {})
    by_family = by_family if isinstance(by_family, dict) else {}
    if not by_source:
        return None

    def _f(src: str, stage: str) -> int:
        row = by_source.get(src, {})
        return row.get(stage, 0) if isinstance(row, dict) else 0

    def _pct(num: int, den: int) -> str:
        return "—" if den <= 0 else f"{round(100 * num / den)}%"

    top15_by_source: dict = {}
    for j in digest_jobs:
        src = j.get("source_name", "unknown")
        top15_by_source[src] = top15_by_source.get(src, 0) + 1

    # Cover every source in the scrape stats AND in the funnel — a pool/shortlist
    # source merged in after scrape (MCP/second-pass) has no scrape-stats row but
    # must still be counted, or the funnel totals go non-monotonic.
    all_sources = set(stats) | set(by_source)
    active_sources = sum(1 for c in stats.values() if c > 0)
    productive = sum(1 for s in all_sources if _f(s, "passed") > 0)
    dead_weight = [s for s, c in stats.items() if c > 0 and _f(s, "passed") == 0]
    total_scraped = sum(stats.values())
    total_reached = sum(_f(s, "reached") for s in all_sources)
    total_passed = sum(_f(s, "passed") for s in all_sources)

    out = [
        "## 📊 Source Performance",
        "",
        f"**{len(stats)}** sources configured · **{active_sources}** returned listings · "
        f"**{productive}** passed the role filter.",
        f"Funnel: **{total_scraped}** scraped → **{total_reached}** reached ranking → "
        f"**{total_passed}** passed the role filter → **{len(jobs)}** shortlisted → "
        f"**{len(digest_jobs)}** in the Top 15 digest.",
        "",
    ]

    fam_pool = sorted(
        ((f, (r.get("pool", 0) if isinstance(r, dict) else 0)) for f, r in by_family.items()),
        key=lambda x: x[1],
        reverse=True,
    )
    if fam_pool:
        out += [
            "**Pool contribution by family:** "
            + " · ".join(f"{f} {p}" for f, p in fam_pool) + ".",
            "",
        ]

    out += [
        "_Pool = contributed to the merit pool · Reached = reached ranking · "
        "Passed = cleared the role filter (post-dedup) · Pass-share = Passed ÷ Reached. "
        "Sources are ranked by shortlist, then pass._",
        "",
    ]

    ordered = sorted(
        all_sources,
        key=lambda s: (_f(s, "shortlisted"), _f(s, "passed"), _f(s, "reached"), stats.get(s, 0)),
        reverse=True,
    )

    with_ai = bool(
        (data.get("ai_enrichment") or {}).get("source_analysis")
    )
    ai_src_map = {
        s["source"]: s
        for s in (data.get("ai_enrichment") or {}).get("source_analysis", [])
    }
    if with_ai:
        out += [
            "| Source | Scraped | Pool | Reached | Passed | Shortlist | Top 15 | Pass-share | AI Quality | Recommendation |",
            "|--------|--------:|-----:|--------:|-------:|----------:|-------:|-----------:|------------|----------------|",
        ]
    else:
        out += [
            "| Source | Scraped | Pool | Reached | Passed | Shortlist | Top 15 | Pass-share |",
            "|--------|--------:|-----:|--------:|-------:|----------:|-------:|-----------:|",
        ]
    for src in ordered:
        scraped = stats.get(src, 0)
        pool, reached = _f(src, "pool"), _f(src, "reached")
        passed, shortlist = _f(src, "passed"), _f(src, "shortlisted")
        top15 = top15_by_source.get(src, 0)
        flag = " 🏆" if top15 else (" ⚠️" if scraped > 0 and passed == 0 else "")
        row = (
            f"| `{src}`{flag} | {scraped} | {pool} | {reached} | {passed} | "
            f"{shortlist} | {top15} | {_pct(passed, reached)} |"
        )
        if with_ai:
            ai_info = ai_src_map.get(src, {})
            quality = ai_info.get("quality_rating", "—")
            rec = ai_info.get("recommendation", "—")
            note = ai_info.get("note", "")
            rec_str = f"{rec} — {note}" if note else rec
            row += f" {quality}/5 | {rec_str} |"
        out.append(row)

    if dead_weight:
        preview = ", ".join(f"`{s}`" for s in dead_weight[:12])
        more = f" (+{len(dead_weight) - 12} more)" if len(dead_weight) > 12 else ""
        out += [
            "",
            f"⚠️ **Dead weight** ({len(dead_weight)} scraped but 0 passed the role filter): "
            f"{preview}{more}",
        ]

    out += [
        "",
        "_🏆 = contributed at least one role to the Top 15 · "
        "⚠️ = scraped but 0 passed the role filter._",
    ]
    return out


def _source_perf_legacy_section(data: dict, stats: dict, jobs: list[dict],
                                digest_jobs: list[dict]) -> list[str]:
    """LEGACY fallback — the deduped-unique Source-Performance table for a
    pre-Story-8 `jobs_ranked.json` that carries no `ranked_funnel`. Fully
    self-contained (its own tallies, no shared helpers) so a cleanup can delete
    this function and its one call site in `format_body` once every artifact
    carries the funnel. Do not add new behaviour here."""
    def _count_by_source(items: list[dict]) -> dict:
        counts: dict[str, int] = {}
        for j in items:
            src = j.get("source_name", "unknown")
            counts[src] = counts.get(src, 0) + 1
        return counts

    def _yield_str(scraped: int, useful: int) -> str:
        if scraped <= 0:
            return "—"
        return f"{round(100 * useful / scraped)}%"

    ai_src_map = {
        s["source"]: s
        for s in (data.get("ai_enrichment") or {}).get("source_analysis", [])
    }
    unique_by_source: dict = data.get("deduped_source_stats", {}) or {}
    shortlist_by_source = _count_by_source(jobs)
    top15_by_source = _count_by_source(digest_jobs)
    has_unique = bool(unique_by_source)

    active_sources = sum(1 for c in stats.values() if c > 0)
    if has_unique:
        productive_sources = sum(1 for s in stats if unique_by_source.get(s, 0) > 0)
        dead_weight = [s for s, c in stats.items() if c > 0 and unique_by_source.get(s, 0) == 0]
    else:
        productive_sources = sum(1 for s in stats if shortlist_by_source.get(s, 0) > 0)
        dead_weight = [s for s, c in stats.items() if c > 0 and shortlist_by_source.get(s, 0) == 0]
    total_scraped = sum(stats.values())
    total_unique = sum(unique_by_source.values()) if has_unique else sum(shortlist_by_source.values())

    out = [
        "## 📊 Source Performance",
        "",
        f"**{len(stats)}** sources configured · **{active_sources}** returned listings · "
        f"**{productive_sources}** contributed unique jobs.",
        f"Funnel: **{total_scraped}** scraped → **{total_unique}** unique (after filter + dedup) "
        f"→ **{len(jobs)}** shortlisted → **{len(digest_jobs)}** in the Top 15 digest.",
        "",
        "_Unique = de-duplicated jobs the source contributed (the real usefulness signal). "
        "Shortlist = made the final ranked pool. Yield = Unique ÷ Scraped. "
        "Sources are ranked by usefulness (Unique)._",
        "",
    ]

    ordered = sorted(
        stats.items(),
        key=lambda x: (
            unique_by_source.get(x[0], 0),
            shortlist_by_source.get(x[0], 0),
            x[1],
        ),
        reverse=True,
    )

    if ai_src_map:
        out += [
            "| Source | Scraped | Unique | Shortlist | Top 15 | Yield | AI Quality | Recommendation |",
            "|--------|--------:|-------:|----------:|-------:|------:|------------|----------------|",
        ]
        for src, scraped in ordered:
            unique = unique_by_source.get(src, 0)
            shortlist = shortlist_by_source.get(src, 0)
            top15 = top15_by_source.get(src, 0)
            ai_info = ai_src_map.get(src, {})
            quality = ai_info.get("quality_rating", "—")
            rec = ai_info.get("recommendation", "—")
            note = ai_info.get("note", "")
            rec_str = f"{rec} — {note}" if note else rec
            flag = " 🏆" if top15 else (" ⚠️" if scraped > 0 and unique == 0 else "")
            out.append(
                f"| `{src}`{flag} | {scraped} | {unique} | {shortlist} | {top15} | "
                f"{_yield_str(scraped, unique)} | {quality}/5 | {rec_str} |"
            )
    else:
        out += [
            "| Source | Scraped | Unique | Shortlist | Top 15 | Yield |",
            "|--------|--------:|-------:|----------:|-------:|------:|",
        ]
        for src, scraped in ordered:
            unique = unique_by_source.get(src, 0)
            shortlist = shortlist_by_source.get(src, 0)
            top15 = top15_by_source.get(src, 0)
            flag = " 🏆" if top15 else (" ⚠️" if scraped > 0 and unique == 0 else "")
            out.append(
                f"| `{src}`{flag} | {scraped} | {unique} | {shortlist} | {top15} | "
                f"{_yield_str(scraped, unique)} |"
            )

    if dead_weight:
        preview = ", ".join(f"`{s}`" for s in dead_weight[:12])
        more = f" (+{len(dead_weight) - 12} more)" if len(dead_weight) > 12 else ""
        out += [
            "",
            f"⚠️ **Dead weight** ({len(dead_weight)} scraped but contributed 0 unique jobs): "
            f"{preview}{more}",
        ]

    out += [
        "",
        "_🏆 = contributed at least one role to the Top 15 · "
        "⚠️ = scraped but contributed nothing unique (all duplicates/filtered)._",
    ]
    return out


def _select_digest_jobs(jobs: list[dict]) -> list[dict]:
    def _is_job_ad_url(url: str) -> bool:
        u = (url or "").lower()
        if not u:
            return False
        if any(x in u for x in ("google.com/search", "bing.com/search", "duckduckgo.com/html")):
            return False
        if any(x in u for x in ("/search", "?q=", "/blog", "/news", "/salary", "/gehalt")):
            return False
        if "karriere.at" in u:
            if "/jobs/" not in u:
                return False
            if any(u.endswith(x) for x in (
                "/jobs/cto",
                "/jobs/head-of-engineering",
                "/jobs/software-engineering",
                "/jobs/platform-engineering",
                "/jobs/cloud-engineering",
            )):
                return False
        if re.match(r"https?://[^/]+/?$", u):
            return False
        return True

    def _looks_useful(job: dict) -> bool:
        title = (job.get("title") or "").lower()
        if any(x in title for x in ("jobs |", "jobbörse", "stellenmarkt", "karriere.at")):
            return False
        return _is_job_ad_url(job.get("application_url") or job.get("source_url") or "")

    useful_jobs = [j for j in jobs if _looks_useful(j)]
    # Use the shared scorer's result without additional publication bias.
    return sorted(
        useful_jobs,
        key=lambda j: j.get("score", 0),
        reverse=True,
    )[:15]


def _md_inline(value) -> str:
    """Single-line, markdown-inert text for scraped values inside a blockquote list."""
    text = " ".join(str(value).split())
    for ch in ("\\", "|", "[", "]", "(", ")", "<", ">", "`", "*", "_", "#"):
        text = text.replace(ch, "\\" + ch)
    return text


# TEMPORARY WORKAROUND: remove when the fetch engine covers publication evidence (story S5, #383).
def _unverified_lines(unverified) -> list[str]:
    if not unverified:
        return []
    lines = [
        f"> ⚠️ **Temporary workaround — warning: {len(unverified)} shortlisted posting(s) could not be verified and were "
        "left out of this digest** (temporary workaround while source throttling is being fixed). "
        "They were not published, and nothing was substituted:",
        "",
    ]
    for item in unverified:
        title = _md_inline(item.get("title", "N/A"))
        url = str(item.get("url", "")).replace(" ", "%20").replace("(", "%28").replace(")", "%29")
        lines.append(f"> - [{title}]({url}) ({_md_inline(item.get('company', 'N/A'))}): "
                     f"{_md_inline(item.get('reason', 'unknown'))}")
    return lines


def format_body(data: dict) -> str:
    today = data.get("date", str(date.today()))
    jobs: list[dict] = data.get("jobs", [])
    stats: dict = data.get("source_stats", {})
    repo = os.environ.get("GITHUB_REPOSITORY", "")

    if not copilot_client.ai_enabled():
        ai_status = "**AI enrichment: disabled**"
    elif data.get("ai_pre_rank_enriched"):
        ai_status = "**AI pre-rank cleanup: Yes**"
    else:
        ai_status = "**AI pre-rank cleanup: ran, no changes needed**"

    lines: list[str] = [
        f"**Date:** {today}",
        f"**Sources scraped:** {len(stats)}",
        f"**Total raw listings:** {data.get('total_raw', '?')}",
        f"**After filter + dedup:** {data.get('total_deduped', '?')}",
        f"**Ranking:** weighted formula ({ranking_weights_text()})",
        f"**MCP/AI source merge:** {'✅ Yes' if data.get('extra_sources_merged') else '⚠️ No — Python sources only'}",
        ai_status,
        "",
    ]
    blocked_lines = _blocked_source_lines(data.get("blocked_sources"))
    if blocked_lines:
        lines.extend(blocked_lines)
        lines.append("")
    warning_lines = _unverified_lines(data.get("unverified_evidence"))
    if warning_lines:
        lines.extend(warning_lines)
        lines.append("")

    digest_jobs = _select_digest_jobs(jobs)

    # ---- Top 15 ranked roles (weighted score) ----
    def _cell(text: str) -> str:
        # Escape pipe chars so titles like "... | Remote | Europe" don't break
        # the markdown table layout.
        return str(text).replace("|", "\\|")

    lines += [
        "## 🏆 Top 15 Ranked Roles",
        "",
        f"_Weighted score = {ranking_weights_text('distance from Vienna')} (0–5 scale)._",
        "",
        "| # | Role | Company | Location | Lang | Score |",
        "|---|------|---------|----------|------|-------|",
    ]
    for i, j in enumerate(digest_jobs, 1):
        title = _cell(j.get("title", "N/A"))
        company = _cell(j.get("company", "N/A"))
        # Prefer the normalized "place, region, country" display; fall back to the
        # raw location for rows that predate normalization.
        location = _cell(j.get("display") or j.get("location") or "N/A")
        lang = (j.get("language_hint") or "").lower() or "n/a"
        score = j.get("score", "")
        url = j.get("application_url") or j.get("source_url", "")
        title_md = f"[{title}]({url})" if url else title
        lines.append(f"| {i} | {title_md} | {company} | {location} | {lang} | {score} |")
    lines.append("")

    # ---- Source performance table ----
    # Prefer the Story-8 per-source/per-family funnel (pool→reached→passed→
    # shortlisted). The legacy deduped-unique table is a self-contained fallback
    # for a pre-Story-8 jobs_ranked.json with no ranked_funnel; it lives in
    # `_source_perf_legacy_section` so a future cleanup can delete that function
    # and this branch in one move once every artifact carries the funnel.
    section = _source_perf_funnel_section(data, stats, jobs, digest_jobs)
    if section is None:
        section = _source_perf_legacy_section(data, stats, jobs, digest_jobs)
    lines += section

    lines += [
        "",
        "---",
        f"*Auto-generated by [dach-exec-job-alerts](https://github.com/{repo}/actions) · {today}*",
    ]
    return "\n".join(lines)


def create_issue(title: str, body: str, labels: list[str]) -> bool:
    cmd = ["gh", "issue", "create", "--title", title, "--body", body]
    # Only add labels if they were successfully ensured
    for label in labels:
        cmd += ["--label", label]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"Issue created: {result.stdout.strip()}")
        return True

    # If label error, retry without labels
    if "label" in result.stderr.lower() and "not found" in result.stderr.lower():
        print("Label not found; retrying without labels...", file=sys.stderr)
        cmd = ["gh", "issue", "create", "--title", title, "--body", body]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"Issue created (without labels): {result.stdout.strip()}")
            return True

    print(f"gh issue create failed:\n{result.stderr.strip()}", file=sys.stderr)
    return False


def main() -> None:
    data = load_data()
    today = data.get("date", str(date.today()))
    jobs = [job for job in deduplicate_jobs(data.get("jobs", [])) if not expired(job)]
    unverified: list[dict] = []
    if os.getenv("DIGEST_VERIFY_OWN_ADS", "false").lower() in {"true", "1", "yes"}:
        load_location_cache()
        _load_geocode_cache()
        try:
            jobs = validate_digest(jobs, unverified)
        finally:
            save_location_cache()
            _save_geocode_cache()
        minimum = int(os.getenv("TEST_MIN_RANKED", "10"))
        sources = int(os.getenv("TEST_MIN_RANKED_SOURCES", "2"))
        digest_jobs = _select_digest_jobs(jobs)
        source_names = {j["source_name"] for j in digest_jobs if j.get("source_name")}
        non_karriere = [j for j in digest_jobs if j.get("source_name")
                       and not j["source_name"].lower().startswith("karriere_")]
        if (len(digest_jobs) < minimum or len(source_names) < sources
                or len({j["source_name"] for j in non_karriere}) < int(os.getenv("TEST_MIN_NON_KARRIERE_RANKED_SOURCES", "1"))
                or len(non_karriere) < int(os.getenv("TEST_MIN_NON_KARRIERE_RANKED_JOBS", "1"))):
            raise RuntimeError(
                f"Verified Top 15 does not meet count/source thresholds "
                f"({len(digest_jobs)} rows, {len(source_names)} sources, {len(non_karriere)} non-Karriere rows); "
                f"{len(unverified)} posting(s) could not be verified (throttled or unreachable)"
            )
    data["jobs"] = jobs
    data["unverified_evidence"] = unverified

    # Try to ensure the label exists, but don't fail if it doesn't
    label_created = ensure_label("job-digest", "0075ca")

    if not jobs:
        title = f"[DACH Jobs] No Listings Retrieved — {today}"
        stats = data.get("source_stats", {})
        body_lines = [f"No relevant job listings were retrieved on {today}.\n"]
        body_lines.append("**Source diagnostics:**")
        for src, count in stats.items():
            body_lines.append(f"- `{src}`: {count} listings")
        blocked_lines = _blocked_source_lines(data.get("blocked_sources"))
        if blocked_lines:
            body_lines.append("")
            body_lines.extend(blocked_lines)
        warning_lines = _unverified_lines(unverified)
        if warning_lines:
            body_lines.extend(["", *warning_lines])
        body = "\n".join(body_lines)
    else:
        title = f"[DACH Jobs] Top Exec Roles (weighted-ranked) — {today}"
        body = format_body(data)

    # Pass labels only if they were successfully created
    labels = ["job-digest"] if label_created else []
    success = create_issue(title, body, labels)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
