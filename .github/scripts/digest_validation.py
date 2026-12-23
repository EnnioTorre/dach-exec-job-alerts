"""Verify final candidates against their own pages before publishing."""

from bs4 import BeautifulSoup
from job_expiry import expired
from job_identity import deduplicate_jobs
from locations import normalize_location
from rank_jobs import is_relevant, is_relevant_relaxed
from scoring import score_job
from scrape_jobs import (
    _jsonld_job_location,
    _linkedin_own_page_location,
    _linkedin_posting_id,
    _own_jsonld_posting,
    extract_jsonld_jobs,
    fetch,
)


def validate_digest(jobs: list[dict]) -> list[dict]:
    """Fail explicitly on unverifiable pages instead of certifying missing evidence."""
    result = []
    for job in deduplicate_jobs(jobs):
        if expired(job) or not (is_relevant(job) or is_relevant_relaxed(job)):
            print(f"Publication reject: expired or non-IT posting {job.get('title')!r}")
            continue
        url = job.get("application_url") or job.get("source_url") or ""
        html = fetch(url, retries=1)
        if not html:
            raise RuntimeError(f"Cannot verify final posting availability/location: {url}")
        soup = BeautifulSoup(html, "html.parser")
        own = _own_jsonld_posting(url, html)
        card = soup.select_one(".top-card-layout, .top-card-layout__card")
        canonical = soup.find("link", rel="canonical")
        if own is None and card and canonical and _linkedin_posting_id(url):
            if _linkedin_posting_id(canonical.get("href", "")) != _linkedin_posting_id(url):
                raise RuntimeError(f"Mismatched own-posting identity: {url}")
            postings = extract_jsonld_jobs(html)
            if len(postings) == 1:
                own = postings[0]
        closed = card and any(marker in card.get_text(" ", strip=True).lower() for marker in (
            "no longer accepting applications", "applications are closed", "keine bewerbungen mehr"))
        if closed or own and expired(own):
            print(f"Publication reject: own posting closed/expired {url}")
            continue
        if own is None and card is None:
            raise RuntimeError(f"Cannot establish own-posting evidence: {url}")
        location = _linkedin_own_page_location(url, html) or (_jsonld_job_location(own) if own else "")
        if location:
            norm = normalize_location(location)
            if norm["place"] == "—" and norm["region"] == "—" and location.count(","):
                raise RuntimeError(f"Explicit own-ad location unresolved: {url}: {location!r}")
            for key in ("place", "region", "country", "coords", "display"):
                job[key] = norm[key]
            job["location"] = norm["display"]
        if job.get("place") == "—" and job.get("region") == "—":
            job["coords"] = None
        job["score"] = score_job(job)
        result.append(job)
    return result
