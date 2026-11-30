"""
AI-powered source suggestion — runs between the first rank pass and the second scrape.

Reads  /tmp/jobs/jobs_ranked.json
Writes /tmp/jobs/extra_sources.json  (only when suggestions are produced)

Behaviour:
- If total_deduped >= ENOUGH_THRESHOLD: prints a skip message and exits 0 without
  writing extra_sources.json (scrape_extra.py will be a no-op).
- Otherwise: calls GitHub Models once with a focused prompt, asking for 3-5 new
  concrete DACH job-board URLs targeting exec tech roles that were thin/missing
  today, plus an optional improvement hint for each existing source.
- continue-on-error in the workflow — if AI fails the second pass is skipped.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from copilot_client import ai_enabled, complete_json

RANKED_PATH = "/tmp/jobs/jobs_ranked.json"
EXTRA_SOURCES_PATH = "/tmp/jobs/extra_sources.json"

_TRUTHY = {"1", "true", "yes", "on"}

# Only call AI and attempt a second scrape when fewer than this many relevant,
# deduped listings were found in the first pass.
ENOUGH_THRESHOLD = 8
MIN_SOURCE_DIVERSITY = 2


def load_ranked() -> dict:
    with open(RANKED_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(data: dict) -> str:
    today = data.get("date", str(date.today()))
    stats: dict = data.get("source_stats", {})
    total_deduped: int = data.get("total_deduped", 0)
    ranked_jobs: list[dict] = data.get("jobs", [])
    ranked_sources = sorted({j.get("source_name", "") for j in ranked_jobs if j.get("source_name")})

    stats_lines = "\n".join(
        f"  {src}: {count} listings"
        for src, count in sorted(stats.items(), key=lambda x: -x[1])
    )
    thin_sources = [src for src, count in stats.items() if count < 3]
    failed_sources = [src for src, count in stats.items() if count == 0]

    return f"""You are a DACH tech recruitment specialist. Today is {today}.

A job scraper ran and found only {total_deduped} relevant exec-level tech roles
after filtering and deduplication. This is below the quality threshold.

Ranked result source diversity: {len(ranked_sources)} distinct sources -> {ranked_sources}

Source results today:
{stats_lines}

Sources that returned 0 listings: {failed_sources}
Sources that returned fewer than 3 listings: {thin_sources}

Target roles: Software Engineering Manager, Head of Software Engineering,
Head of Platform Engineering, Head of Cloud Engineering, Director of Engineering,
Director of Platform/Cloud Engineering, VP Engineering, CTO.
Target market: DACH (Austria ≥ 50%, Germany ≥ 30%, Switzerland ≥ 20%).
Language: prefer English-friendly roles.

Suggest 3–5 alternative or additional job-board URLs to scrape.
Rules:
- Use only real, publicly accessible URLs (no login required, no JavaScript-only SPAs).
- Prefer sources with RSS or structured HTML listings over infinite-scroll pages.
- Vary the sources (do NOT repeat any source already in the list above).
- Optionally suggest an improved search query for any existing source that was thin.

Respond with JSON only, no markdown:
{{
  "new_sources": [
    {{
      "name": "short_snake_case_id",
      "url": "https://...",
      "region": "AT|DE|CH",
      "rationale": "one sentence"
    }}
  ],
  "source_improvements": [
    {{
      "source": "existing_source_name",
      "improved_url": "https://...",
      "note": "one sentence"
    }}
  ]
}}"""


def _parse_suggestions(content: str) -> dict:
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("source suggestion response is not valid JSON") from exc
    if not isinstance(result, dict):
        raise ValueError("source suggestion response must be an object")
    if not isinstance(result.get("new_sources"), list):
        raise ValueError("source suggestion response must contain a new_sources list")
    if not isinstance(result.get("source_improvements"), list):
        raise ValueError("source suggestion response must contain a source_improvements list")
    if any(
        not isinstance(source, dict)
        or not isinstance(source.get("name"), str)
        or not source["name"].strip()
        or not isinstance(source.get("url"), str)
        or not source["url"].strip()
        for source in result["new_sources"]
    ):
        raise ValueError("each new source must have a non-empty name and URL")
    if any(
        not isinstance(improvement, dict)
        or not isinstance(improvement.get("source"), str)
        or not improvement["source"].strip()
        or not isinstance(improvement.get("improved_url"), str)
        or not improvement["improved_url"].strip()
        for improvement in result["source_improvements"]
    ):
        raise ValueError("each source improvement must have a source and non-empty improved_url")
    return result


def main() -> None:
    Path(EXTRA_SOURCES_PATH).unlink(missing_ok=True)
    data = load_ranked()
    total_deduped: int = data.get("total_deduped", 0)
    ranked_jobs: list[dict] = data.get("jobs", [])
    ranked_sources = {j.get("source_name", "") for j in ranked_jobs if j.get("source_name")}

    forced_thin = os.getenv("AI_FORCE_THIN", "").strip().lower() in _TRUTHY
    if not ai_enabled():
        print("AI enrichment: disabled")
        return

    if (
        not forced_thin
        and total_deduped >= ENOUGH_THRESHOLD
        and len(ranked_sources) >= MIN_SOURCE_DIVERSITY
    ):
        print(
            f"Enough listings found ({total_deduped} >= {ENOUGH_THRESHOLD}) and "
            f"source diversity is acceptable ({len(ranked_sources)} >= {MIN_SOURCE_DIVERSITY}) — "
            "skipping AI source suggestions"
        )
        sys.exit(0)

    print(
        f"Insufficient first-pass quality: listings={total_deduped}, "
        f"ranked_sources={len(ranked_sources)} — asking AI for additional sources …"
        + (" (forced by AI_FORCE_THIN)" if forced_thin else "")
    )

    prompt = build_prompt(data)
    result = complete_json(
        prompt,
        context="AI source suggestion",
        parse=_parse_suggestions,
    )

    new_sources = result["new_sources"]
    improvements = result["source_improvements"]

    if not new_sources and not improvements:
        print("AI returned no actionable suggestions")
        sys.exit(1)

    print(f"AI suggested {len(new_sources)} new sources and {len(improvements)} improvements:")
    for s in new_sources:
        print(f"  + {s.get('name')} ({s.get('region')}): {s.get('url')}")
        print(f"    reason: {s.get('rationale')}")
    for s in improvements:
        print(f"  ~ {s.get('source')} → {s.get('improved_url')}")

    payload = {
        "triggered_because": (
            f"only {total_deduped} listings and {len(ranked_sources)} ranked sources in first pass"
        ),
        "new_sources": new_sources,
        "source_improvements": improvements,
    }
    with open(EXTRA_SOURCES_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {EXTRA_SOURCES_PATH}")


if __name__ == "__main__":
    main()
