"""Bounded own-ad checks at the actual publication boundary."""

import os
import re
import time
from datetime import datetime
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from job_expiry import expired
from job_identity import deduplicate_jobs, posting_identity
from locations import normalize_location
from own_ad_cache import load_own_page, save_own_page
from rank_jobs import _row_out_of_geo, is_relevant, is_relevant_relaxed
from scoring import GeocodeUnavailable, score_job
from scrape_jobs import (
    _is_generic_location,
    _jsonld_job_location,
    _linkedin_own_page_location,
    _linkedin_posting_id,
    _own_jsonld_posting,
    _parse_linkedin_header_location,
    _parse_retry_after,
    _polite_delay,
    _same_job_url,
    extract_jsonld_jobs,
)

_BOARDS = {"linkedin.com", "arbeitnow.com", "jobs.ch", "karriere.at", "stepstone.at",
           "stepstone.de", "stepstone.ch", "indeed.com", "indeed.de"}
_EU_WIDE_LOCATIONS = {"eu", "european union", "europäische union"}

_LABELED_WORKPLACE = re.compile(
    r"(?im)^[ \t]*(?:work location|location|arbeitsort|standort)[ \t]*:[ \t]*([^\n]{1,100})$"
)
# Require an explicit workplace statement; keep periods in names such as St. Pölten.
_STATED_WORKPLACE = re.compile(
    r"(?im)(?:^|(?<=[.!?])[ \t]+)[ \t]*"
    r"(?:(?:this|the) (?:role|position|job) is (?:based|located) in|you will be based in"
    r"|(?:der )?arbeitsort ist)[ \t]+"
    r"((?:\b(?:st|ste|sankt)\.(?=[ \t])|[^.!?;\n]){1,100}?)(?=[.!?;\n]|$)"
)


def _body_workplaces(text: str) -> list[str]:
    return [match[1].strip() for pattern in (_LABELED_WORKPLACE, _STATED_WORKPLACE)
            for match in pattern.finditer(text)]


def _vague(location: str) -> bool:
    return _is_generic_location(location) or location.strip().lower() in {"at", "de", "ch"}


def _linkedin_card_posting(html: str, posting_id: str) -> dict | None:
    postings = extract_jsonld_jobs(html)
    matches = []
    for posting in postings:
        url = posting.get("url") or posting.get("sameAs")
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            if _linkedin_posting_id(url) == posting_id:
                matches.append(posting)
    if len(matches) > 1:
        raise RuntimeError("Ambiguous LinkedIn own-posting metadata")
    if matches:
        return matches[0]
    if len(postings) == 1 and not (postings[0].get("url") or postings[0].get("sameAs")):
        return postings[0]
    return None


# TEMPORARY WORKAROUND (see create_issue._unverified_lines): remove with fetch engine story S5, #383.
class EvidenceUnavailable(RuntimeError):
    """The own page could not be fetched (throttled, server error or network failure)."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def fetch_own_page(url: str) -> tuple[int, str]:
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443)
            or not any(host == board or host.endswith("." + board) for board in _BOARDS)):
        raise RuntimeError("Final own-ad URL is not an approved HTTPS job-board URL")
    cached = load_own_page(url)
    if cached:
        print(f"Publication evidence: reusing fresh own page on {host}")
        return 200, cached
    linkedin = _linkedin_posting_id(url)
    target = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{linkedin}" if linkedin else url
    for attempt in range(2):
        _polite_delay(target)
        try:
            response = requests.get(target, timeout=(3.05, 20), allow_redirects=False,
                                    verify=os.getenv("SCRAPER_CA_BUNDLE") or True,
                                    headers={"User-Agent": "dach-exec-job-alerts/1.0",
                                             "Accept-Language": "en-US,en;q=0.9"})
        except requests.RequestException:
            raise EvidenceUnavailable(f"Cannot verify final own-ad evidence on {host}: request failed") from None
        if response.status_code != 429 or attempt == 1:
            break
        wait = min(_parse_retry_after(response) or 30, 60)
        print(f"Publication evidence on {host}: HTTP 429; retrying once after {wait}s")
        time.sleep(wait)
    if response.status_code == 200:
        save_own_page(target, response.text)
    return response.status_code, response.text


def validate_digest(jobs: list[dict], unverified: list[dict] | None = None) -> list[dict]:
    """Verify each row's own page.

    With ``unverified`` given (TEMPORARY WORKAROUND, remove with fetch engine story S7, #383), a
    row that cannot be verified is left out of the result and recorded there with its reason: it
    is never published unverified and never aborts the other rows. A geocoder outage still fails
    the run (ADR-0002). Without ``unverified`` any verification failure aborts as before.
    """
    result = []
    for job in deduplicate_jobs(jobs):
        try:
            result.extend(_validate_rows([job], unverified))
        except GeocodeUnavailable:
            raise
        except RuntimeError as exc:
            if unverified is None:
                raise
            unverified.append({"title": job.get("title", "N/A"), "company": job.get("company", "N/A"),
                               "url": job.get("application_url") or job.get("source_url") or "",
                               "reason": str(exc)})
    return result


def _validate_rows(jobs: list[dict], unverified: list[dict] | None = None) -> list[dict]:
    result = []
    for job in deduplicate_jobs(jobs):
        if expired(job):
            print("Publication reject: own-posting expiry metadata")
            continue
        url = job.get("application_url") or job.get("source_url") or ""
        try:
            status, html = fetch_own_page(url)
        except EvidenceUnavailable as exc:
            if unverified is None:
                raise
            unverified.append({"title": job.get("title", "N/A"), "company": job.get("company", "N/A"),
                               "url": url, "reason": str(exc)})
            continue
        if status in (404, 410):
            print("Publication reject: own posting removed")
            continue
        if status != 200 or not html:
            message = f"Cannot verify final own-ad evidence (HTTP {status})"
            if unverified is not None and (status == 429 or status >= 500):
                unverified.append({"title": job.get("title", "N/A"), "company": job.get("company", "N/A"),
                                   "url": url, "reason": message})
                continue
            raise RuntimeError(message)
        soup = BeautifulSoup(html, "html.parser")
        own = _own_jsonld_posting(url, html)
        canonical = soup.find("link", rel="canonical")
        canonical_url = canonical.get("href", "") if canonical else ""
        linkedin = _linkedin_posting_id(url)
        if own is None and urlsplit(url).hostname in {"www.karriere.at", "karriere.at"}:
            posting = re.fullmatch(r"/jobs/(\d+)/?", urlsplit(url).path)
            if posting and _same_job_url(url, canonical_url):
                matches = [
                    item for item in extract_jsonld_jobs(html)
                    if isinstance(item.get("identifier"), dict)
                    and item["identifier"].get("name") == "karriere.at"
                    and str(item["identifier"].get("value")) == posting.group(1)
                    and not (item.get("url") or item.get("sameAs"))
                ]
                if len(matches) == 1:
                    own = matches[0]
        card = soup.select_one(".top-card-layout, .top-card-layout__card") if linkedin else None
        if card:
            title_links = card.select("a.topcard__link")
            own_title_link = any(_linkedin_posting_id(a.get("href", "")) == linkedin for a in title_links)
            if ((canonical_url and _linkedin_posting_id(canonical_url) != linkedin)
                    or not canonical_url and not own_title_link):
                raise RuntimeError("Mismatched LinkedIn own-posting canonical identity")
            own = _linkedin_card_posting(html, linkedin)
        arbeitnow = (
            urlsplit(url).hostname in {"www.arbeitnow.com", "arbeitnow.com"}
            and _same_job_url(url, canonical_url)
            and any(posting_identity({"application_url": a.get("href", "")}) == posting_identity(job)
                    for a in soup.select('h1 a[itemprop="url"]'))
        )
        if own is None and card is None and not arbeitnow:
            raise RuntimeError("Cannot establish own-posting identity")
        if own is not None and "validThrough" in own:
            try:
                if not isinstance(own["validThrough"], str):
                    raise TypeError("Expiry must be a string")
                datetime.fromisoformat(own["validThrough"].replace("Z", "+00:00"))
            except (ValueError, TypeError) as exc:
                raise RuntimeError("Unparseable own-posting expiry") from exc
        closed = card and any(marker in card.get_text(" ", strip=True).lower() for marker in (
            "no longer accepting applications", "applications are closed", "keine bewerbungen mehr"))
        if closed or own and expired(own):
            print("Publication reject: own posting closed/expired")
            continue
        body = soup.select_one('[itemprop="description"]') if arbeitnow else soup.select_one(
            ".description__text, .show-more-less-html__markup")
        text = body.get_text("\n", strip=True) if body else BeautifulSoup(
            str(own.get("description", "")) if own else "", "html.parser").get_text("\n", strip=True)
        if text:
            job["body_text"] = text
        if not (is_relevant(job) or is_relevant_relaxed(job)):
            print("Publication reject: non-IT role")
            continue
        evidence = [_parse_linkedin_header_location(html) if card else _linkedin_own_page_location(url, html),
                    _jsonld_job_location(own) if own else ""]
        if arbeitnow:
            header = soup.select_one('h1[itemprop="title"]')
            own_card = header.find_parent("li", attrs={"data-slug": True}) if header else None
            place = own_card.select_one("p span.text-gray-600") if own_card else None
            evidence.insert(0, place.get_text(" ", strip=True) if place else "")
        evidence.extend(_body_workplaces(text))
        eu_wide = any(value.strip().casefold() in _EU_WIDE_LOCATIONS for value in evidence)
        evidence = [value for value in evidence if value and value.strip().casefold() not in _EU_WIDE_LOCATIONS]
        location = ""
        unresolved = []
        for candidate in sorted(evidence, key=_vague):
            location = candidate
            norm = normalize_location(candidate)
            if norm["place"] != "—" or norm["region"] != "—" or _row_out_of_geo(norm):
                break
            if not _vague(candidate):
                unresolved.append(candidate)
        if unresolved and (not location or norm["place"] == norm["region"] == "—") and not _row_out_of_geo(norm):
            raise RuntimeError(f"Explicit own-ad city/region could not be resolved: {unresolved[0]!r}")
        if eu_wide and (not location or norm["country"] in {"", "—"}):
            print("Publication reject: EU-wide posting has no verified country or region")
            continue
        if location:
            job.update(norm)
            job["location"] = norm["display"]
        else:
            job.update(place="—", region="—", coords=None, display=f"—, —, {job.get('country') or '—'}")
            job["location"] = job["display"]
        if job.get("place") == "—" and job.get("region") == "—":
            job["coords"] = None
        if _row_out_of_geo(job):
            print("Publication reject: own posting outside DACH/South Tyrol")
            continue
        job["score"] = score_job(job)
        result.append(job)
    return result
