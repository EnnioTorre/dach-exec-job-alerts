from types import SimpleNamespace

import linkedin_details as details
import pytest
import scrape_jobs as scraper
from fetch_engine import DONE, FAILED, FetchEngine

HTML = '<div class="description__text">Software engineering leadership</div>'


def engine():
    now = [0]
    return FetchEngine(clock=lambda: now[0], sleep=lambda seconds: now.__setitem__(0, now[0] + seconds))


@pytest.mark.parametrize("statuses", [[429, 200], [503] * 5, [404], [200] * 5])
def test_bounded_requests_cache_only_valid_pages(monkeypatch, statuses, tmp_path):
    monkeypatch.setenv("OWN_AD_CACHE_DIR", str(tmp_path))
    responses, calls = iter(statuses), []
    def get(url, **kwargs):
        calls.append((url, kwargs))
        status = next(responses)
        return SimpleNamespace(status_code=status, text=HTML if statuses == [429, 200] else "")
    monkeypatch.setattr(details.requests, "get", get)
    (report,) = details.fetch_details(["123", "123"], lambda url: None, True, engine())
    assert report.attempts == len(statuses) == len(calls)
    assert bool(list(tmp_path.iterdir())) == (report.status == DONE)
    assert calls[0][1]["allow_redirects"] is False
    if report.status == DONE:
        monkeypatch.setattr(details.requests, "get", lambda *a, **k: pytest.fail("cached"))
        assert details.fetch_details(["123"], lambda url: None, True, engine())[0].value == HTML
    else:
        assert report.value is None and "HTTP" in report.reason


def test_network_failures_are_explicit_after_five_attempts(monkeypatch):
    monkeypatch.delenv("OWN_AD_CACHE_DIR", raising=False)
    def fail(*args, **kwargs):
        raise details.requests.Timeout("unavailable")
    monkeypatch.setattr(details.requests, "get", fail)
    (report,) = details.fetch_details(["123"], lambda url: None, True, engine())
    assert report.status == FAILED and report.attempts == 5 and "Timeout" in report.reason


def test_non_job_jsonld_is_not_cached_as_valid_evidence(monkeypatch, tmp_path):
    monkeypatch.setenv("OWN_AD_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(details.requests, "get", lambda *a, **k: SimpleNamespace(
        status_code=200, text='<script type="application/ld+json">{"@type":"Organization"}</script>'))
    (report,) = details.fetch_details(["123"], lambda url: None, True, engine())
    assert report.status == FAILED and not list(tmp_path.iterdir())


def test_prefetch_preserves_separate_caps_and_metadata(monkeypatch):
    monkeypatch.setattr(scraper, "_LINKEDIN_DETAIL_REPORTS", {}, raising=False)
    for cache in (scraper._LINKEDIN_LANG_CACHE, scraper._LINKEDIN_BODY_CACHE,
                  scraper._LINKEDIN_LOCATION_CACHE, scraper._LINKEDIN_CRITERIA_CACHE):
        monkeypatch.setattr(scraper, next(k for k, v in vars(scraper).items() if v is cache), {})
    monkeypatch.setattr(scraper, "_linkedin_lang_enrich_used", 0)
    monkeypatch.setattr(scraper, "_linkedin_classify_used", 0)
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "1")
    monkeypatch.setenv("SCRAPER_LINKEDIN_CLASSIFY_MAX", "1")
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")
    from fetch_engine import Report
    seen = []
    def batch(ids, *args):
        seen.extend(ids)
        return [Report(i, "linkedin.com", DONE, 2, "", '<html lang="en">' + HTML) for i in ids]
    monkeypatch.setattr(details, "fetch_details", batch)
    cards = "".join(f'<div data-entity-urn="urn:li:jobPosting:{i}"><h3 class="base-search-card__title">'
                    f'{title}</h3></div>' for i, title in [("1", "CTO"), ("2", "Head of IT (m/w/d)"),
                                                        ("3", "CTO")])
    scraper._prefetch_linkedin_details(cards)
    assert seen == ["1", "2"]
    assert scraper._linkedin_lang_enrich_used == scraper._linkedin_classify_used == 1
    assert scraper._LINKEDIN_BODY_CACHE["1"] == "Software engineering leadership"
    assert scraper._fetch_linkedin_job_language("1") == "en"


@pytest.mark.parametrize("heading", ["", '<h3 class="base-search-card__title"></h3>'])
def test_prefetch_then_parse_handles_fallback_without_legacy_fetch(monkeypatch, heading):
    monkeypatch.setattr(scraper, "_LINKEDIN_DETAIL_REPORTS", {}, raising=False)
    from fetch_engine import Report
    monkeypatch.setattr(scraper, "_LINKEDIN_LANG_CACHE", {})
    monkeypatch.setattr(scraper, "_linkedin_lang_enrich_used", 0)
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")
    monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "60")
    seen = []
    def batch(ids, *args):
        seen.extend(ids)
        return [Report(i, "linkedin.com", DONE, 1, "", '<html lang="en">' + HTML) for i in ids]
    monkeypatch.setattr(details, "fetch_details", batch)
    monkeypatch.setattr(scraper, "fetch", lambda *a, **k: pytest.fail("legacy fetch bypass"))
    card = (f'<li><div data-entity-urn="urn:li:jobPosting:123">{heading}'
            '<a href="https://www.linkedin.com/jobs/view/123"><span class="sr-only">CTO</span>'
            '</a></div></li>')
    scraper._prefetch_linkedin_details(card)
    rows = scraper.parse_linkedin_guest_api(card, "linkedin_at_leader_0")
    assert seen == ["123"] and len(rows) == 1
    assert rows[0]["title"] == "CTO" and rows[0]["body_text"] == "Software engineering leadership"
