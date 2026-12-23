"""Story 17: workflow budget wiring and independence from page-fetch caps."""

from pathlib import Path
from types import SimpleNamespace

import locations
import pytest
import scrape_jobs
import test_scraper_loop as loop

_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "dach-exec-job-alerts.yml"
_BUDGET = "LOCATION_GEOCODE_MAX: ${{ inputs.location_geocode_max || '150' }}"


def _step(text, name):
    return text.split(f"- name: {name}\n", 1)[1].split("- name:", 1)[0]


def test_scrape_steps_set_location_geocode_max_150():
    text = _WORKFLOW.read_text(encoding="utf-8")
    for name in ("Scrape jobs", "Validate scraper loop"):
        assert _BUDGET in _step(text, name)
    assert text.count("LOCATION_GEOCODE_MAX:") == 3
    assert 'LOCATION_GEOCODE_MAX: "150"' in _step(text, "Create digest issue")
    assert text.count('RANK_GEOCODE_MAX: "60"') == 3
    assert text.count("uses: actions/cache@v4") == 1
    cache = _step(text, "Restore geocode + location caches")
    for value in ("/tmp/jobs/geocode_cache.json", "/tmp/jobs/location_cache.json",
                  "key: geocode-cache-${{ github.run_id }}", "restore-keys:", "geocode-cache-"):
        assert value in cache


@pytest.mark.parametrize("value,expected", [("", 150), ("150", 150), ("400", 400)])
def test_dispatch_input_overrides_location_budget(monkeypatch, value, expected):
    text = _WORKFLOW.read_text(encoding="utf-8")
    dispatch = text.split("location_geocode_max:", 1)[1].split("ai_enabled:", 1)[0]
    for declaration in ("required: false", "type: string", 'default: ""'):
        assert declaration in dispatch
    for name in ("Scrape jobs", "Validate scraper loop"):
        assert _BUDGET in _step(text, name)
    monkeypatch.setenv("LOCATION_GEOCODE_MAX", value or "150")
    monkeypatch.setenv("RANK_GEOCODE_MAX", "60")
    assert locations._location_geocode_budget() == expected
    inherited = []

    def fake_run(cmd, **kwargs):
        inherited.append(kwargs["env"]["LOCATION_GEOCODE_MAX"])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(loop.subprocess, "run", fake_run)
    assert loop._run(["python3", ".github/scripts/scrape_jobs.py"]) == (0, "", "")
    assert inherited == [str(expected)]


@pytest.mark.parametrize("budget", ["150", "400"])
def test_location_budget_is_lookups_not_page_fetches(monkeypatch, budget):
    monkeypatch.setenv("LOCATION_GEOCODE_MAX", budget)
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH_MAX", "1")
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
    monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
    monkeypatch.setattr(scrape_jobs, "_PAGE_HTML_CACHE", {})
    monkeypatch.setattr(scrape_jobs, "_PAGE_LOCATION_CACHE", {})
    monkeypatch.setattr(locations, "_loc_geocode_used", int(budget) - 1)
    monkeypatch.setattr(locations, "_last_loc_geocode_ts", 0.0)
    monkeypatch.setattr(locations.time, "sleep", lambda *a: None)
    lookups, pages = [], []
    monkeypatch.setattr(
        locations, "_geocode_address_query",
        lambda place, countrycodes: lookups.append((place, countrycodes)) or None,
    )
    assert locations._geocode_lookup("Wien", "at") is None
    assert locations._geocode_lookup("Graz", "at") is None
    assert lookups == [("Wien", "at")]
    monkeypatch.setattr(scrape_jobs, "fetch", lambda url, **k: pages.append(url) or "<html></html>")
    first, second = "https://example.test/jobs/1", "https://example.test/jobs/2"
    assert scrape_jobs._fetch_job_page_location(first) is None
    assert scrape_jobs._fetch_job_page_location(first) is None
    assert scrape_jobs._fetch_job_page_location(second) is None
    scrape_jobs._PAGE_HTML_CACHE[second] = "<html></html>"
    assert scrape_jobs._fetch_job_page_location(second) is None
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "false")
    scrape_jobs._enrich_locations([{"location": "", "application_url": "https://example.test/jobs/3"}])
    assert pages == [first]
    assert scrape_jobs._location_enrich_used == 1
