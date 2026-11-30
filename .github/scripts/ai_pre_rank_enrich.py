"""
Optional AI pre-ranking enrichment for raw job rows.

Uses the shared Copilot client to infer and correct per-job metadata before deterministic ranking:
  - language_hint (en/de)
  - location
  - salary_text
  - relevance label (high/medium/low/reject)
  - URL quality (job_ad/listing/search/unknown)

Reads  /tmp/jobs/jobs_pool.json (the bounded pool) — falls back to jobs_raw.json
Writes /tmp/jobs/jobs_raw_ai.json

When AI is disabled, writes a pass-through artifact. Enabled failures propagate before output is written.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from copilot_client import ai_enabled, complete_json

RAW_IN = "/tmp/jobs/jobs_raw.json"
POOL_IN = "/tmp/jobs/jobs_pool.json"
RAW_AI_OUT = "/tmp/jobs/jobs_raw_ai.json"

MAX_JOBS = 120
BATCH_SIZE = 20


def load_raw() -> dict:
    # Prefer the bounded merit pool (Story 4/5); fall back to the full scrape if
    # the pool stage was skipped.
    path = POOL_IN if os.path.exists(POOL_IN) else RAW_IN
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _job_to_line(job_id: str, j: dict) -> str:
    return (
        f"{job_id} | title={j.get('title', '')} | company={j.get('company', '')} "
        f"| location={j.get('location', '')} | salary={j.get('salary_text', '')} "
        f"| url={j.get('application_url') or j.get('source_url') or ''}"
    )


def build_prompt(today: str, lines: list[str]) -> str:
    joined = "\n".join(lines)
    return f"""You are classifying DACH engineering leadership job postings.
Today is {today}.

For each input row:
1) Set language_hint to en or de.
2) Infer best location string (city/country in DACH) if possible.
3) Infer salary_text only if clearly present; else empty string.
4) Set relevance:
   - high: clear senior engineering leadership in software/platform/cloud
   - medium: relevant tech role but less leadership/seniority
   - low: partially related but weak fit
   - reject: non-relevant (e.g., electrical/industrial sales/quality/etc.)
5) Set url_quality:
   - job_ad: specific job posting
   - listing: category/list page
   - search: search-engine result page
   - unknown: cannot tell

Input rows:
{joined}

Return JSON only:
{{
  "updates": [
    {{
      "id": "j0",
      "language_hint": "en|de",
      "location": "...",
      "salary_text": "...",
      "relevance": "high|medium|low|reject",
      "url_quality": "job_ad|listing|search|unknown",
      "note": "short reason"
    }}
  ]
}}
"""


def _parse_updates(content: str) -> dict:
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("pre-rank response is not valid JSON") from exc
    if not isinstance(result, dict) or not isinstance(result.get("updates"), list):
        raise ValueError("pre-rank response must be an object with an updates list")
    return result


def main() -> None:
    Path(RAW_AI_OUT).unlink(missing_ok=True)
    data = load_raw()
    jobs: list[dict] = data.get("jobs", [])
    today = data.get("date", str(date.today()))

    if not ai_enabled():
        data["ai_pre_rank_enriched"] = False
        data["ai_pre_rank_updates"] = 0
        data["ai_pre_rank_state"] = "disabled"
        print("AI enrichment: disabled")
        with open(RAW_AI_OUT, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Wrote {RAW_AI_OUT}")
        return

    if not jobs:
        data["ai_pre_rank_enriched"] = False
        data["ai_pre_rank_updates"] = 0
        data["ai_pre_rank_state"] = "no_changes"
        with open(RAW_AI_OUT, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"No jobs in input; wrote passthrough {RAW_AI_OUT}")
        return

    max_jobs = int(os.getenv("PRE_RANK_AI_MAX_JOBS", str(MAX_JOBS)))
    batch_size = int(os.getenv("PRE_RANK_AI_BATCH_SIZE", str(BATCH_SIZE)))
    rows = jobs[:max_jobs]

    id_to_idx: dict[str, int] = {}
    updates_merged: dict[str, dict] = {}

    for start in range(0, len(rows), batch_size):
        chunk = rows[start:start + batch_size]
        lines: list[str] = []
        for offset, j in enumerate(chunk):
            idx = start + offset
            jid = f"j{idx}"
            id_to_idx[jid] = idx
            lines.append(_job_to_line(jid, j))

        result = complete_json(
            build_prompt(today, lines),
            context="AI pre-rank enrichment",
            parse=_parse_updates,
        )

        for upd in result.get("updates", []):
            if not isinstance(upd, dict):
                continue
            jid = str(upd.get("id", "")).strip()
            if jid in id_to_idx:
                updates_merged[jid] = upd

    applied = 0
    for jid, upd in updates_merged.items():
        idx = id_to_idx[jid]
        j = jobs[idx]

        lang = (upd.get("language_hint") or "").strip().lower()
        # Do NOT override the deterministic language_hint from the scraper: it
        # is derived from the actual posting body (LinkedIn guest fetch) plus
        # German gender markers / umlauts, whereas the model only sees the
        # short title/company line and reliably mislabels German postings with
        # English-looking titles as "en". Use the model only to fill a gap.
        if lang in {"en", "de"} and not (j.get("language_hint") or "").strip():
            j["language_hint"] = lang

        loc = (upd.get("location") or "").strip()
        if loc:
            j["location"] = loc

        sal = (upd.get("salary_text") or "").strip()
        if sal and not (j.get("salary_text") or "").strip():
            j["salary_text"] = sal

        rel = (upd.get("relevance") or "").strip().lower()
        if rel in {"high", "medium", "low", "reject"}:
            j["ai_relevance"] = rel

        url_q = (upd.get("url_quality") or "").strip().lower()
        if url_q in {"job_ad", "listing", "search", "unknown"}:
            j["ai_url_quality"] = url_q

        note = (upd.get("note") or "").strip()
        if note:
            j["ai_note"] = note

        applied += 1

    data["ai_pre_rank_enriched"] = applied > 0
    data["ai_pre_rank_updates"] = applied
    data["ai_pre_rank_state"] = "applied" if applied else "no_changes"

    with open(RAW_AI_OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"AI pre-rank updates applied: {applied}")
    print(f"Wrote {RAW_AI_OUT}")


if __name__ == "__main__":
    main()
