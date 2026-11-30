"""
Unit tests for `ai_pre_rank_enrich.py`.

Focus: the language_hint policy. The deterministic scraper detection (derived
from the actual posting body + German gender markers) must NOT be overridden by
the model, which only sees the short title/company line and mislabels
German postings with English-looking titles as "en". The model may only fill a
missing language_hint. Other AI fields (relevance, url_quality, location,
salary, note) are still applied.

Network is never hit: `complete_json`, the switch, and JSON paths are monkeypatched.
"""

import json

import ai_pre_rank_enrich as ape
import copilot_client as client
import pytest


def _run_main(monkeypatch, tmp_path, jobs, updates):
    """Run main() with the client and JSON paths stubbed; return output data."""
    out = tmp_path / "jobs_raw_ai.json"
    monkeypatch.setattr(ape, "load_raw", lambda: {"date": "2026-07-08", "jobs": jobs})
    monkeypatch.setattr(ape, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        ape,
        "complete_json",
        lambda prompt, *, context, parse: parse(json.dumps({"updates": updates})),
    )
    monkeypatch.setattr(ape, "RAW_AI_OUT", str(out))
    ape.main()
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def test_pre_rank_disabled_makes_no_request_and_marks_state(monkeypatch, tmp_path, capsys):
    out = tmp_path / "jobs_raw_ai.json"
    monkeypatch.setattr(ape, "load_raw", lambda: {"jobs": [{"title": "CTO"}]})
    monkeypatch.setattr(ape, "ai_enabled", lambda: False)
    monkeypatch.setattr(ape, "complete_json", lambda *_args, **_kwargs: pytest.fail("unexpected AI request"))
    monkeypatch.setattr(ape, "RAW_AI_OUT", str(out))

    ape.main()

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["ai_pre_rank_enriched"] is False
    assert data["ai_pre_rank_updates"] == 0
    assert data["ai_pre_rank_state"] == "disabled"
    assert "AI enrichment: disabled" in capsys.readouterr().out


class TestLanguagePolicy:
    def test_ai_does_not_override_existing_deterministic_language(self, monkeypatch, tmp_path):
        jobs = [{"title": "Engineering Lead (m/w/d) Enterprise Software",
                 "company": "beatvest", "language_hint": "de"}]
        updates = [{"id": "j0", "language_hint": "en"}]  # model tries to flip de->en
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        assert data["jobs"][0]["language_hint"] == "de"

    def test_ai_fills_missing_language(self, monkeypatch, tmp_path):
        jobs = [{"title": "Head of Platform", "company": "Acme", "language_hint": ""}]
        updates = [{"id": "j0", "language_hint": "en"}]
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        assert data["jobs"][0]["language_hint"] == "en"

    def test_ai_fills_absent_language_field(self, monkeypatch, tmp_path):
        jobs = [{"title": "Head of Platform", "company": "Acme"}]  # no key at all
        updates = [{"id": "j0", "language_hint": "de"}]
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        assert data["jobs"][0]["language_hint"] == "de"

    def test_invalid_ai_language_is_ignored(self, monkeypatch, tmp_path):
        jobs = [{"title": "Head of Platform", "company": "Acme", "language_hint": ""}]
        updates = [{"id": "j0", "language_hint": "french"}]
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        assert data["jobs"][0].get("language_hint", "") == ""


class TestOtherFieldsStillApplied:
    def test_relevance_and_url_quality_and_note_applied(self, monkeypatch, tmp_path):
        jobs = [{"title": "Head of Engineering", "company": "Acme", "language_hint": "en"}]
        updates = [{"id": "j0", "language_hint": "de", "relevance": "reject",
                    "url_quality": "listing", "note": "category page"}]
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        j = data["jobs"][0]
        assert j["language_hint"] == "en"      # language preserved
        assert j["ai_relevance"] == "reject"   # other fields still applied
        assert j["ai_url_quality"] == "listing"
        assert j["ai_note"] == "category page"

    def test_location_filled_and_salary_only_when_empty(self, monkeypatch, tmp_path):
        jobs = [{"title": "CTO", "company": "Acme", "language_hint": "en",
                 "location": "", "salary_text": "EUR 200k"}]
        updates = [{"id": "j0", "location": "Vienna", "salary_text": "EUR 999k"}]
        data = _run_main(monkeypatch, tmp_path, jobs, updates)
        j = data["jobs"][0]
        assert j["location"] == "Vienna"          # empty location filled
        assert j["salary_text"] == "EUR 200k"     # existing salary not overwritten


def test_pre_rank_applies_updates_and_reports_count(monkeypatch, tmp_path, capsys):
    data = _run_main(
        monkeypatch,
        tmp_path,
        [{"title": "CTO"}, {"title": "Head of Platform"}],
        [{"id": "j0", "location": "Vienna"}, {"id": "j1", "relevance": "high"}],
    )
    assert data["ai_pre_rank_enriched"] is True
    assert data["ai_pre_rank_updates"] == 2
    assert data["ai_pre_rank_state"] == "applied"
    assert "AI pre-rank updates applied: 2" in capsys.readouterr().out


def test_pre_rank_valid_empty_updates_is_processed_not_failure(monkeypatch, tmp_path):
    data = _run_main(monkeypatch, tmp_path, [{"title": "CTO"}], [])
    assert data["ai_pre_rank_enriched"] is False
    assert data["ai_pre_rank_updates"] == 0
    assert data["ai_pre_rank_state"] == "no_changes"


@pytest.mark.parametrize(
    "error_type",
    [client.AIUnavailable, client.AIConfigError, client.AIAllowanceExhausted],
)
def test_pre_rank_failure_raises_without_writing_output(monkeypatch, tmp_path, error_type):
    out = tmp_path / "jobs_raw_ai.json"
    out.write_text('{"stale": true}', encoding="utf-8")
    monkeypatch.setattr(ape, "load_raw", lambda: {"jobs": [{"title": "CTO"}]})
    monkeypatch.setattr(ape, "ai_enabled", lambda: True)

    def fail(*_args, **_kwargs):
        raise error_type("pre-rank", "failed")

    monkeypatch.setattr(ape, "complete_json", fail)
    monkeypatch.setattr(ape, "RAW_AI_OUT", str(out))

    with pytest.raises(error_type):
        ape.main()
    assert not out.exists()


@pytest.mark.parametrize(
    "content",
    [
        "not-json",
        "[]",
        "{}",
        '{"updates": null}',
        '{"updates": "wrong shape"}',
    ],
)
def test_pre_rank_unparsable_batch_is_rejected_by_parser(content):
    with pytest.raises(ValueError):
        ape._parse_updates(content)


def test_pre_rank_parser_accepts_valid_empty_updates():
    assert ape._parse_updates('{"updates": []}') == {"updates": []}
