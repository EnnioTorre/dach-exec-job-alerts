from datetime import UTC, datetime

import locations
import pytest
import rank_jobs
import scrape_jobs
from job_expiry import expired


@pytest.mark.parametrize("value,expected", [
    ("2026-12-22", True), ("2026-12-23", False), ("2026-12-24", False),
    ("2026-12-23T00:00:00Z", True), ("2026-12-23T15:00:00+02:00", False),
    ("", False), ("bad", False),
])
def test_expiry_clock(value, expected):
    assert expired(dict(valid_through=value), datetime(2026, 12, 23, 10, tzinfo=UTC)) == expected


def test_closed_posting_excluded_without_date():
    assert expired(dict(availability="closed"))
    assert not expired(dict(availability="unverified"))


@pytest.mark.parametrize("gate", [rank_jobs.is_relevant, rank_jobs.is_relevant_relaxed])
def test_hofer_space_role_rejected_even_with_technology_company_and_ai(gate):
    job = dict(title="Head of Space Engineering (m/f/d) bei hofer technology - LinkedIn",
               company="hofer technology", application_url="https://de.linkedin.com/jobs/view/4487491305",
               ai_relevance="high", body_text="We use software for mechanical design")
    assert not gate(job)
    job["title"] = "Head of Software Engineering"
    assert gate(job)
    job["title"] = "Head of Space Engineering"
    job["body_text"] = "You lead software engineering teams building cloud services."
    assert gate(job)


def test_location_budget_prioritizes_role_candidates(monkeypatch):
    monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
    calls = []
    monkeypatch.setattr(scrape_jobs, "_fetch_job_page_location", lambda url: calls.append(url) or "Bern, CH")
    irrelevant = dict(title="Sales clerk", location="", application_url="https://example.test/jobs/1")
    relevant = dict(title="Head of Software Engineering", location="", application_url="https://example.test/jobs/2")
    scrape_jobs._enrich_locations([irrelevant, relevant])
    assert calls[0] == relevant["application_url"]


def test_scrape_drops_all_copies_when_own_posting_is_closed():
    url = "https://at.linkedin.com/jobs/view/123"
    rows = [dict(title="CTO", company="Acme", place="Wien", application_url=url),
            dict(title="CTO search", availability="closed", application_url=url)]
    assert scrape_jobs._drop_expired_linkedin(rows) == []


def test_explicit_multi_city_metro_label_reuses_normal_city_resolution(monkeypatch):
    records = {
        "Linz": dict(place="Linz", region="Oberösterreich", country="Österreich", coords=(48.3, 14.3)),
        "Wels": dict(place="Wels", region="Oberösterreich", country="Österreich", coords=(48.16, 14.03)),
        "Steyr": dict(place="Steyr", region="Oberösterreich", country="Österreich", coords=(48.04, 14.42)),
    }
    monkeypatch.setattr(locations, "_geocode_address", records.get)
    assert locations.normalize_location("Linz-Wels-Steyr Area")["place"] in records
    assert locations.clean_location_parts("Frankfurt-am-Main Area") == ["Frankfurt-am-Main"]
    assert locations.clean_location_parts("Linz-Wels-Steyr") == ["Linz-Wels-Steyr"]


@pytest.mark.parametrize("raw,place", [("Stuttgart Region", "Stuttgart"), ("Berlin Metropolitan Area", "Berlin"),
                                    ("Greater Munich Area", "Munich"), ("Nürnberg Region", "Nürnberg")])
def test_explicit_linkedin_metro_suffix_keeps_named_place(raw, place):
    assert locations.clean_location_parts(raw) == [place]
