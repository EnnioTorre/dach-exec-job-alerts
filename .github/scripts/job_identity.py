"""Stable own-posting identity and deterministic duplicate selection."""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from job_expiry import expired


def posting_identity(job: dict) -> str:
    url = (job.get("application_url") or job.get("source_url") or "").strip()
    try:
        parsed = urlsplit(url)
    except ValueError:
        parsed = None
    if parsed and parsed.scheme in {"http", "https"} and parsed.hostname:
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Posting URLs must not contain credentials")
        host = parsed.hostname.lower()
        if host in {"linkedin.com", "www.linkedin.com", "at.linkedin.com",
                    "de.linkedin.com", "ch.linkedin.com", "it.linkedin.com"}:
            match = re.fullmatch(r"/jobs/view/(?:[^/]+-)?(\d+)/?", parsed.path)
            if match:
                return f"linkedin:{match.group(1)}"
        query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in {"trk", "original_referer"}]
        return urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path.rstrip("/"),
                          urlencode(sorted(query)), ""))
    return "|".join(re.sub(r"\s+", " ", str(job.get(key) or "").strip().lower())
                             for key in ("title", "company"))


def deduplicate_jobs(jobs: list[dict]) -> list[dict]:
    """Keep the most informative complete row; never merge unrelated field evidence."""
    best = {}
    for job in jobs:
        key = posting_identity(job)
        quality = (
            expired(job),
            job.get("place") not in (None, "", "—"),
            job.get("region") not in (None, "", "—"),
            bool(job.get("body_text")),
            bool(job.get("company")),
            -len(job.get("title") or ""),
        )
        if key not in best or quality > best[key][0]:
            best[key] = (quality, job)
    return [entry[1] for entry in best.values()]
