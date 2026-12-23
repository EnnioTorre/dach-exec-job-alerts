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
    monkeypatch.setattr(validation, "fetch", lambda *a, **k: page(
        ',"jobLocation":{"address":{"addressRegion":"Bern","addressCountry":"CH"}}'))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    jobs = validation.validate_digest([row(), row()])
    assert len(jobs) == 1
    assert jobs[0]["location"] == "Bern, Bern, Schweiz"
    assert seen == ["Bern, CH"]


def test_expired_200_never_publishes(monkeypatch):
    monkeypatch.setattr(validation, "fetch", lambda *a, **k: page(',"validThrough":"2000-01-01"'))
    assert validation.validate_digest([row()]) == []


def test_blocked_page_not_certified_as_no_location(monkeypatch):
    monkeypatch.setattr(validation, "fetch", lambda *a, **k: None)
    with pytest.raises(RuntimeError, match="Cannot verify"):
        validation.validate_digest([row()])


def test_no_location_metadata_does_not_invent_coordinates(monkeypatch):
    monkeypatch.setattr(validation, "fetch", lambda *a, **k: page())
    job = row()
    job["coords"] = (46.8, 8.2)
    assert validation.validate_digest([job])[0]["coords"] is None
