"""Batched, bounded own-page requests; no nested fetch retries."""

import json
from functools import partial

import requests
from bs4 import BeautifulSoup
from fetch_engine import DONE, PERMANENT, TRANSIENT, FetchEngine, Result, Unit
from own_ad_cache import load_own_page, save_own_page


def fetch_details(ids, prepare, verify, engine=None):
    def request(job_id):
        url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
        cached = load_own_page(url)
        if cached:
            return Result(DONE, cached, "fresh cache")
        prepare(url)
        response = requests.get(url, timeout=(3.05, 20), allow_redirects=False, verify=verify,
                                headers={"User-Agent": "dach-exec-job-alerts/1.0",
                                         "Accept-Language": "en-US,en;q=0.9"})
        status, html = response.status_code, response.text
        soup = BeautifulSoup(html, "html.parser")
        description = soup.select_one(".description__text, .show-more-less-html__markup")
        valid = bool(description and description.get_text(strip=True))
        for script in soup.select("script[type='application/ld+json']"):
            try:
                data = json.loads(script.string or script.get_text())
            except json.JSONDecodeError:
                continue
            items = data if isinstance(data, list) else [data]
            valid |= any(isinstance(item, dict) and item.get("@type") == "JobPosting"
                         and item.get("description") for item in items)
        if status == 200 and valid:
            save_own_page(url, html)
            return Result(DONE, html)
        state = PERMANENT if status in (403, 404, 410) else TRANSIENT
        return Result(state, reason=f"HTTP {status}; own-page content unavailable")
    units = [Unit(job_id, "linkedin.com", partial(request, job_id)) for job_id in dict.fromkeys(ids)]
    return (engine or FetchEngine()).run(units)
