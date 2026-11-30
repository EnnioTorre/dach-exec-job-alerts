"""Optional AI enrichment for the deterministically-ranked job list.

Reads /tmp/jobs/jobs_ranked.json and writes /tmp/jobs/jobs_enriched.json when AI
is disabled or enrichment succeeds. AI failures propagate without writing output.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from copilot_client import ai_enabled, complete_json

RANKED_PATH = "/tmp/jobs/jobs_ranked.json"
ENRICHED_PATH = "/tmp/jobs/jobs_enriched.json"


def load_ranked() -> dict:
    with open(RANKED_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(data: dict) -> str:
    today = data.get("date", str(date.today()))
    jobs = data["jobs"][:15]  # send only top 15 to stay within token budget
    stats = data.get("source_stats", {})

    jobs_lines = "\n".join(
        f"{i}. {j['title']} @ {j['company']} | {j['location']} "
        f"| score={j['score']} | salary={j.get('salary_text') or 'N/A'}"
        for i, j in enumerate(jobs, 1)
    )
    stats_lines = "\n".join(
        f"  {k}: {v} listings" for k, v in sorted(stats.items(), key=lambda x: -x[1])
    )

    return f"""You are a DACH-region tech recruiter assistant. Today is {today}.

Source performance today:
{stats_lines}

Top {len(jobs)} deterministically-ranked exec tech roles:
{jobs_lines}

Tasks:
1. Re-rank these roles: select the 5-8 strongest opportunities for a senior engineering leader
   in DACH (Austria preferred). Consider company reputation, role seniority, salary potential,
   and English-friendly environment.
2. For each top role, write one concise "why apply" sentence (max 15 words).
3. Rate each source 1-5 for quality today and recommend: keep | boost | replace.
   "boost" = add more queries from this source; "replace" = swap for a better source.

Respond with a JSON object only, no markdown fences:
{{
  "top_jobs": [
    {{"rank": 1, "title": "...", "company": "...", "location": "...", "why_apply": "...", "ai_score": 4.2}},
    ...
  ],
  "source_analysis": [
    {{"source": "...", "listings_today": 0, "quality_rating": 3, "recommendation": "keep", "note": "..."}},
    ...
  ]
}}"""


def _parse_enrichment(content: str) -> dict:
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("enrichment response is not valid JSON") from exc
    if not isinstance(result, dict) or not isinstance(result.get("source_analysis"), list):
        raise ValueError("enrichment response must be an object with a source_analysis list")
    if any(
        not isinstance(source, dict)
        or not isinstance(source.get("source"), str)
        or not source["source"].strip()
        for source in result["source_analysis"]
    ):
        raise ValueError("each source_analysis item must be an object with a non-empty source")
    return result


def main() -> None:
    Path(ENRICHED_PATH).unlink(missing_ok=True)
    data = load_ranked()
    if not ai_enabled():
        data["ai_enriched"] = False
        data["ai_enrichment_state"] = "disabled"
        print("AI enrichment: disabled")
    else:
        print("Calling Copilot for AI enrichment …")
        result = complete_json(
            build_prompt(data),
            context="AI enrichment",
            parse=_parse_enrichment,
        )
        top_jobs = result.get("top_jobs", [])
        print(f"AI enriched: {len(top_jobs) if isinstance(top_jobs, list) else 0} jobs re-ranked")
        print("Source analysis:")
        for source in result["source_analysis"]:
            if isinstance(source, dict):
                print(
                    f"  {source.get('source')}: quality={source.get('quality_rating')} "
                    f"→ {source.get('recommendation')}"
                )
        data["ai_enrichment"] = result
        data["ai_enriched"] = True
        data["ai_enrichment_state"] = "applied"

    with open(ENRICHED_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Wrote {ENRICHED_PATH}")


if __name__ == "__main__":
    main()
