"""Tests for the optional AI enrichment stage."""

import json

import ai_enrich as ae
import copilot_client as client
import pytest


def test_enrich_disabled_makes_no_request_and_writes_passthrough(monkeypatch, tmp_path, capsys):
    ranked = {"date": "2026-07-08", "jobs": [{"title": "CTO"}]}
    out = tmp_path / "jobs_enriched.json"
    monkeypatch.setattr(ae, "load_ranked", lambda: ranked.copy())
    monkeypatch.setattr(ae, "ai_enabled", lambda: False)
    monkeypatch.setattr(ae, "complete_json", lambda *_args, **_kwargs: pytest.fail("unexpected AI request"))
    monkeypatch.setattr(ae, "ENRICHED_PATH", str(out))

    ae.main()

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data == {
        "date": "2026-07-08",
        "jobs": [{"title": "CTO"}],
        "ai_enriched": False,
        "ai_enrichment_state": "disabled",
    }
    assert "AI enrichment: disabled" in capsys.readouterr().out


def test_enrich_success_writes_source_analysis(monkeypatch, tmp_path):
    out = tmp_path / "jobs_enriched.json"
    expected = {
        "top_jobs": [{"rank": 1, "title": "CTO", "company": "Acme"}],
        "source_analysis": [{"source": "board", "quality_rating": 4, "recommendation": "keep"}],
    }
    monkeypatch.setattr(
        ae,
        "load_ranked",
        lambda: {
            "date": "2026-07-08",
            "jobs": [{"title": "CTO", "company": "Acme", "location": "Vienna", "score": 0.9}],
        },
    )
    monkeypatch.setattr(ae, "ai_enabled", lambda: True)

    def complete(prompt, *, context, parse):
        assert "CTO @ Acme" in prompt
        assert context == "AI enrichment"
        return parse(json.dumps(expected))

    monkeypatch.setattr(ae, "complete_json", complete)
    monkeypatch.setattr(ae, "ENRICHED_PATH", str(out))

    ae.main()

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["ai_enrichment"] == expected
    assert data["ai_enriched"] is True
    assert data["ai_enrichment_state"] == "applied"


@pytest.mark.parametrize(
    "error_type",
    [client.AIUnavailable, client.AIConfigError, client.AIAllowanceExhausted],
)
def test_enrich_failure_raises_without_writing_enriched_file(
    monkeypatch, tmp_path, error_type
):
    out = tmp_path / "jobs_enriched.json"
    out.write_text('{"stale": true}', encoding="utf-8")
    monkeypatch.setattr(
        ae,
        "load_ranked",
        lambda: {
            "jobs": [
                {
                    "title": "CTO",
                    "company": "Acme",
                    "location": "Vienna",
                    "score": 0.9,
                }
            ]
        },
    )
    monkeypatch.setattr(ae, "ai_enabled", lambda: True)

    def fail(*_args, **_kwargs):
        raise error_type("AI enrichment", "failed")

    monkeypatch.setattr(ae, "complete_json", fail)
    monkeypatch.setattr(ae, "ENRICHED_PATH", str(out))

    with pytest.raises(error_type):
        ae.main()
    assert not out.exists()


@pytest.mark.parametrize(
    "content",
    [
        "not-json",
        "[]",
        "{}",
        '{"source_analysis": null}',
        '{"source_analysis": "wrong shape"}',
        '{"source_analysis": [{}]}',
        '{"source_analysis": [{"source": null}]}',
        '{"source_analysis": [{"source": ""}]}',
        '{"source_analysis": ["board"]}',
    ],
)
def test_enrich_rejects_malformed_response_shape(content):
    with pytest.raises(ValueError):
        ae._parse_enrichment(content)


def test_enrich_malformed_source_analysis_item_treated_unreadable(monkeypatch, tmp_path):
    out = tmp_path / "jobs_enriched.json"
    monkeypatch.setattr(
        ae,
        "load_ranked",
        lambda: {
            "jobs": [
                {
                    "title": "CTO",
                    "company": "Acme",
                    "location": "Vienna",
                    "score": 0.9,
                }
            ]
        },
    )
    monkeypatch.setattr(ae, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        client,
        "request_once",
        lambda *_args, **_kwargs: '{"source_analysis": [{}]}',
    )
    monkeypatch.setenv("AI_MAX_ATTEMPTS", "1")
    monkeypatch.setattr(ae, "ENRICHED_PATH", str(out))

    with pytest.raises(client.AIUnavailable, match="AI enrichment"):
        ae.main()
    assert not out.exists()


def test_enrich_parser_accepts_valid_empty_source_analysis():
    assert ae._parse_enrichment('{"source_analysis": []}') == {"source_analysis": []}
