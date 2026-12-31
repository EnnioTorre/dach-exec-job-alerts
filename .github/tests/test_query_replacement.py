import json
from pathlib import Path

import pytest
import scrape_jobs
from bs4 import BeautifulSoup

CONFIG = Path(__file__).resolve().parents[1] / "config" / "sources.json"
FIXTURE = Path(__file__).parent / "fixtures" / "karriere_executive_queries.html"
REPLACEMENTS = {"karriere_at_software": "head-of-software", "karriere_at_cloud": "head-of-it"}


@pytest.mark.parametrize("name,query", REPLACEMENTS.items())
def test_executive_queries_validate_and_keep_own_posting_links(monkeypatch, name, query):
    sources, _ = scrape_jobs._load_source_config(str(CONFIG))
    source = next(s for s in sources if s["name"] == name)
    assert source["url"] == f"https://www.karriere.at/jobs/{query}"
    monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
    soup = BeautifulSoup(FIXTURE.read_text(), "html.parser")
    card = soup.select_one(f'[data-query="{query}"]')
    rows = scrape_jobs.parse_karriere_at(str(card), name)
    assert len(rows) == 1 and "Head of" in rows[0]["title"]
    expected = "7912703" if query == "head-of-software" else "10043139"
    assert rows[0]["application_url"] == f"https://www.karriere.at/jobs/{expected}"
    assert rows[0]["source_name"] == name


def test_deferred_queries_and_shared_keyword_sets_are_unchanged():
    sources = {s["name"]: s for s in json.loads(CONFIG.read_text())["sources"]}
    assert sources["jobs_ch"]["url"] == "https://www.jobs.ch/en/vacancies/?term=head+of+engineering"
    assert sources["karriere_at_hoe"]["url"] == "https://www.karriere.at/jobs/head-of-engineering"
    assert sources["stepstone_at_hoe"]["url"] == "https://www.stepstone.at/jobs/head-of-engineering"
    assert sources["linkedin_frankfurt_0"]["keyword_set"] == "city"
    assert all("keyword_set" not in sources[name] for name in REPLACEMENTS)
