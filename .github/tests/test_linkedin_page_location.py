"""Own LinkedIn headers on search-discovered destination pages (Story 18)."""

from types import SimpleNamespace

import linkedin_details as details
import locations
import pytest
import rank_jobs
import scrape_jobs as scraper
from fetch_engine import FetchEngine

URL = "https://at.linkedin.com/jobs/view/head-of-engineering-hands-on-fullstack-at-imagetwin-4501149663"


@pytest.mark.parametrize("entry", ["serp", "page", "detect", "destination", "location", "company"])
@pytest.mark.parametrize("success", [True, False])
def test_provider_probe_uses_engine_without_legacy_fetch(monkeypatch, entry, success, tmp_path):
    monkeypatch.setenv("OWN_AD_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "2")
    monkeypatch.setattr(scraper, "_linkedin_429_streak", 99)
    monkeypatch.setattr(scraper, "fetch", lambda *a, **k: pytest.fail("legacy fetch"))
    monkeypatch.setattr(scraper, "_polite_delay", lambda url: None)
    monkeypatch.setattr(scraper, "_get_rate_limiter", lambda domain: SimpleNamespace(consume=lambda n: 0))
    calls, clock = [], [0]
    def get(url, **kwargs):
        calls.append(url)
        assert kwargs["headers"]["Accept-Language"].startswith("en")
        status = 200 if success and len(calls) == 2 else 429
        return SimpleNamespace(status_code=status, text=(
            '<html lang="en"><div class="description__text">Software leadership</div>'
            '<div class="top-card-layout"><h1>CTO</h1>'
            '<span class="top-card__flavor--bullet">Wien, Österreich</span></div>'
            if status == 200 else ""))
    monkeypatch.setattr(details.requests, "get", get)
    monkeypatch.setattr(details, "FetchEngine", lambda: FetchEngine(
        clock=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds)))
    url = "https://de.linkedin.com/jobs/view/chief-technology-officer-123"
    def probe():
        if entry == "serp":
            return scraper._serp_lang_hint("CTO", "", "", url)
        if entry == "page":
            return scraper._fetch_job_page_language(url)
        if entry == "destination":
            return "en" if scraper._fetch_destination_page(url) else ""
        if entry == "location":
            return "en" if scraper._fetch_job_page_location(url) else ""
        if entry == "company":
            return "en" if scraper.enrich_from_company_page({"application_url": url}) else ""
        return scraper.detect_job_language(url=url)
    assert probe() == ("en" if success else None if entry == "page" else "")
    assert len(calls) == (2 if success else 5)
    assert scraper._linkedin_lang_enrich_used == (1 if entry in {"serp", "page", "detect"} else 0)
    assert bool(list(tmp_path.iterdir())) == success
    assert probe() == ("en" if success else None if entry == "page" else "")
    scraper._fetch_job_page_location(url.replace("de.linkedin.com", "ch.linkedin.com"))
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "0")
    assert scraper._fetch_job_page_language(url) == ("en" if success else None)
    assert len(calls) == (2 if success else 5)


@pytest.mark.parametrize("url", ["https://www.linkedin.com/jobs/view/123/",
                               "https://ch.linkedin.com/jobs/view/cto-123"])
def test_cap_blocks_provider_probe_without_legacy_fetch(monkeypatch, url):
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "0")
    monkeypatch.setattr(scraper, "_run_linkedin_details", lambda ids: pytest.fail("over cap"))
    assert scraper._fetch_job_page_language(url) is None


def page(location="Wien, Wien, Österreich", canonical=URL):
    return (f'<link rel="canonical" href="{canonical}"><div class="top-card-layout">'
            f'<h1>Head of Engineering</h1><span class="top-card__flavor--bullet">{location}</span></div>')


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.setattr(scraper, "_PAGE_HTML_CACHE", {})
    monkeypatch.setattr(scraper, "_PAGE_LOCATION_CACHE", {})
    monkeypatch.setattr(scraper, "_PAGE_LANG_CACHE", {})
    monkeypatch.setattr(scraper, "_LINKEDIN_LOCATION_CACHE", {})
    monkeypatch.setattr(scraper, "_LINKEDIN_LANG_CACHE", {})
    monkeypatch.setattr(scraper, "_LINKEDIN_DETAIL_REPORTS", {})
    monkeypatch.setattr(scraper, "_LINKEDIN_EXPIRED_IDS", set())
    monkeypatch.setattr(scraper, "_linkedin_lang_enrich_used", 0)
    monkeypatch.setattr(scraper, "_location_enrich_used", 0)
    monkeypatch.setattr(scraper, "_page_lang_enrich_used", 0)
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH_MAX", "1")


def mock_page(monkeypatch, fetch_page):
    monkeypatch.setattr(scraper, "_run_linkedin_details",
                        lambda ids: [SimpleNamespace(value=fetch_page(URL)) for _ in ids])


@pytest.mark.parametrize("status", [403, 404, 410])
@pytest.mark.parametrize("stage", ["serp", "location"])
def test_terminal_detail_removal(monkeypatch, status, stage):
    from fetch_engine import PERMANENT, Report
    monkeypatch.setattr(details, "fetch_details", lambda ids, *a: [
        Report(i, "linkedin.com", PERMANENT, 1, f"HTTP {status}; unavailable") for i in ids])
    if stage == "serp":
        scraper._serp_lang_hint("CTO", "", "", URL)
    else:
        scraper._fetch_job_page_location(URL)
    rows = [{"application_url": URL}]
    assert scraper._drop_expired_linkedin(rows) == (rows if status == 403 else [])


def test_search_discovered_linkedin_header_location(monkeypatch):
    mock_page(monkeypatch, lambda *a, **k: page())
    seen = []

    def normalize(raw):
        seen.append(raw)
        return dict(place="Wien", region="Wien", country="Österreich",
                    coords=(48.2082, 16.3738), display="Wien, Wien, Österreich")

    monkeypatch.setattr(scraper, "normalize_location", normalize)
    row = dict(title="Head of Engineering", application_url=URL, location="", source_name="search_proxy")
    scraper._enrich_locations([row])
    scraper._normalize_locations([row])
    assert seen == ["Wien, Wien, Österreich"]
    assert row["display"] == "Wien, Wien, Österreich"
    assert row["coords"] == (48.2082, 16.3738)


def test_linkedin_header_reuses_language_stage_html(monkeypatch):
    calls = []
    mock_page(monkeypatch, lambda u, **k: calls.append(u) or page())
    monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH_MAX", "5")
    scraper._fetch_job_page_language(URL)
    assert scraper._fetch_job_page_location(URL) == "Wien, Wien, Österreich"
    assert calls == [URL]


@pytest.mark.parametrize("url,html", [
    ("https://linkedin.com.evil.test/jobs/view/4501149663", page()),
    ("https://at.linkedin.com/company/imagetwin", page()),
    ("https://at.linkedin.com/jobs/search", page()),
    (URL, page(canonical="https://www.linkedin.com/jobs/view/123")),
    (URL, '<div class="recommendation"><span class="top-card__flavor--bullet">Wien</span></div>'),
])
def test_linkedin_page_header_requires_own_ad(url, html):
    assert scraper._linkedin_own_page_location(url, html) == ""


def test_linkedin_header_fallback_and_specific_location(monkeypatch):
    structured = ('<script type="application/ld+json">{"@type":"JobPosting",'
                  f'"url":"{URL}","title":"CTO","jobLocation":{{"address":'
                  '{"addressLocality":"Graz","addressCountry":"Österreich"}}}</script>')
    mock_page(monkeypatch, lambda *a, **k: page() + structured)
    assert scraper._fetch_job_page_location(URL) == "Wien, Wien, Österreich"
    scraper._PAGE_LOCATION_CACHE.clear()
    scraper._PAGE_HTML_CACHE[URL] = page("Wien / Graz") + structured
    assert scraper._fetch_job_page_location(URL) == "Graz, Österreich"
    row = dict(location="Linz", application_url=URL)
    scraper._enrich_locations([row])
    assert row["location"] == "Linz"
    assert scraper._linkedin_own_page_location("https://www.linkedin.com/jobs/view/4501149663", page()) == "Wien, Wien, Österreich"


def test_linkedin_page_location_respects_caps_and_failures(monkeypatch):
    calls = []
    mock_page(monkeypatch, lambda u, **k: calls.append(u) or "")
    assert scraper._fetch_job_page_location(URL) is None
    assert scraper._fetch_job_page_location(URL) is None
    other = "https://www.linkedin.com/jobs/view/123"
    assert scraper._fetch_job_page_location(other) is None
    scraper._PAGE_HTML_CACHE[other] = page(canonical=other)
    assert scraper._fetch_job_page_location(other) == "Wien, Wien, Österreich"
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "false")
    scraper._enrich_locations([dict(location="", application_url=other)])
    assert calls == [URL]


def test_linkedin_search_title_and_company_never_set_location(monkeypatch):
    mock_page(monkeypatch, lambda *a, **k: '<h1>CTO Wien</h1><p>Company offices in Wien</p>')
    row = dict(title="CTO Wien", location="", application_url=URL)
    scraper._enrich_locations([row])
    assert row["location"] == ""


@pytest.mark.parametrize("city,local", [("Vienna", "Wien"), ("Munich", "München")])
def test_ai_city_spelling_matches_real_geocode_record(city, local):
    assert locations._record_matches_query(city, dict(
        place=local, region=local, country="Deutschland", result_class="place", result_type="city"))


def test_ai_rewrite_does_not_discard_verified_place(monkeypatch, capsys):
    row = dict(location="Vienna, Austria", place="Wien", region="Wien", country="Österreich",
               coords=(48.2, 16.4), display="Wien, Wien, Österreich")
    monkeypatch.setattr(rank_jobs, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Österreich", coords=(47.6, 14.1), display="—, —, Österreich"))
    rank_jobs._renormalize_rows([row])
    assert row["location"] == "Wien, Wien, Österreich"
    assert row["coords"] == (48.2, 16.4)
    assert "rewritten location lost its stated place" in capsys.readouterr().out


def test_ai_country_correction_is_not_reverted(monkeypatch):
    row = dict(location="United States", place="Wien", region="Wien", country="Österreich",
               display="Wien, Wien, Österreich")
    monkeypatch.setattr(rank_jobs, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Vereinigte Staaten", coords=None,
        display="—, —, Vereinigte Staaten"))
    rank_jobs._renormalize_rows([row])
    assert row["country"] == "Vereinigte Staaten"


def test_search_duplicate_reuses_own_linkedin_api_header_at_cap(monkeypatch):
    monkeypatch.setattr(scraper, "_location_enrich_used", 1)
    scraper._LINKEDIN_LOCATION_CACHE["4501149663"] = "Wien, Wien, Österreich"
    monkeypatch.setattr(scraper, "fetch", lambda *a, **k: pytest.fail("cached header must not fetch"))
    row = dict(title="Head of Engineering", location="", application_url=URL)
    scraper._enrich_locations([row])
    assert row["location"] == "Wien, Wien, Österreich"


def test_city_exonym_reuses_verified_cache_not_old_miss(monkeypatch):
    record = dict(place="München", region="Bayern", country="Deutschland", coords=(48.1, 11.6),
                  result_class="place", result_type="city")
    monkeypatch.setattr(locations, "_LOCATION_CACHE", {"munich": None, "münchen": record})
    monkeypatch.setattr(locations, "_geocode_lookup", lambda *a, **k: pytest.fail("cache must be reused"))
    assert locations._geocode_address("Munich") == record


def test_current_linkedin_topcard_markup(monkeypatch):
    html = page("Nürtingen").replace('class="top-card-layout"', 'class="top-card-layout__card"')
    html = html.replace("top-card__flavor--bullet", "topcard__flavor--bullet")
    mock_page(monkeypatch, lambda *a, **k: html)
    assert scraper._fetch_job_page_location(URL) == "Nürtingen"
    assert scraper._parse_linkedin_header_location(html) == "Nürtingen"
