import create_issue
import digest_validation as validation
import pytest

URL = "https://www.jobs.ch/en/vacancies/detail/123/"


@pytest.fixture(autouse=True)
def offline_score(monkeypatch):
    monkeypatch.setattr(validation, "score_job", lambda job: 5.0)


def row():
    return dict(title="Head of Software Engineering", company="Acme", application_url=URL,
                location="—, —, Schweiz", place="—", region="—", country="Schweiz")


def page(extra=""):
    return ('<script type="application/ld+json">{"@type":"JobPosting",'
            f'"url":"{URL}","title":"Head of Software Engineering"{extra}}}</script>')


def test_final_metadata_recovers_bern(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page(
        ',"jobLocation":{"address":{"addressRegion":"Bern","addressCountry":"CH"}}')))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    jobs = validation.validate_digest([row(), row()])
    assert len(jobs) == 1
    assert jobs[0]["location"] == "Bern, Bern, Schweiz"
    assert seen == ["Bern, CH"]


def test_expired_200_never_publishes(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page(',"validThrough":"2000-01-01"')))
    assert validation.validate_digest([row()]) == []


def test_blocked_page_not_certified_as_no_location(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (429, ""))
    with pytest.raises(RuntimeError, match="Cannot verify"):
        validation.validate_digest([row()])


def test_no_location_metadata_does_not_invent_coordinates(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page()))
    job = row()
    job["coords"] = (46.8, 8.2)
    assert validation.validate_digest([job])[0]["coords"] is None


@pytest.mark.parametrize("status", [404, 410])
def test_removed_posting_is_dropped_not_blocked(monkeypatch, status):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (status, ""))
    assert validation.validate_digest([row()]) == []


def test_country_only_does_not_erase_verified_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressCountry":"CH"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Schweiz", coords=None, display="—, —, Schweiz"))
    job = {**row(), "place": "Bern", "region": "Bern", "display": "Bern, Bern, Schweiz", "coords": (46.9, 7.4)}
    assert validation.validate_digest([job])[0]["location"] == "Bern, Bern, Schweiz"


@pytest.mark.parametrize("url", ["http://www.jobs.ch/job", "https://127.0.0.1/job",
                                "https://169.254.169.254/job", "https://jobs.ch.evil.test/job",
                                "https://user:secret@www.jobs.ch/job"])
def test_final_fetch_rejects_unsafe_url(url):
    with pytest.raises(RuntimeError, match="approved HTTPS"):
        validation.fetch_own_page(url)


def test_unrelated_nonlinkedin_card_is_not_own_evidence(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, '<div class="top-card-layout"><h1>Job</h1></div>'))
    with pytest.raises(RuntimeError, match="identity"):
        validation.validate_digest([row()])


def test_issue_main_formats_only_verified_rows(monkeypatch):
    original = [row(), {**row(), "title": "Expired"}]
    verified = [{**row(), "location": "Bern, Bern, Schweiz", "source_name": "jobs_ch"}]
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": original, "date": "2026-12-23"})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs: verified)
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    rendered = []
    monkeypatch.setattr(create_issue, "format_body", lambda data: rendered.extend(data["jobs"]) or "verified")
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: True)
    with pytest.raises(SystemExit) as exc:
        create_issue.main()
    assert exc.value.code == 0
    assert rendered == verified


def test_final_threshold_failure_cannot_publish(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "10")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row()]})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs: [])
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: pytest.fail("must not publish"))
    with pytest.raises(RuntimeError, match="thresholds"):
        create_issue.main()
