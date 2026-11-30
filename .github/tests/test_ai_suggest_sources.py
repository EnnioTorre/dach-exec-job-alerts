"""Tests for optional AI source suggestions."""

import json

import ai_suggest_sources as suggestions
import copilot_client as client
import pytest


def _ranked(total_deduped=2, source_names=("board_a",)):
    return {
        "total_deduped": total_deduped,
        "jobs": [{"source_name": name} for name in source_names],
    }


def test_suggest_skipped_without_request_when_results_sufficient(
    monkeypatch, tmp_path
):
    out = tmp_path / "extra_sources.json"
    out.write_text('{"stale": true}', encoding="utf-8")
    monkeypatch.setattr(suggestions, "load_ranked", lambda: _ranked(8, ("a", "b")))
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        suggestions,
        "complete_json",
        lambda *_args, **_kwargs: pytest.fail("unexpected AI request"),
    )
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))
    monkeypatch.delenv("AI_FORCE_THIN", raising=False)

    with pytest.raises(SystemExit) as exc_info:
        suggestions.main()

    assert exc_info.value.code == 0
    assert not out.exists()


def test_suggest_disabled_makes_no_request(monkeypatch, tmp_path, capsys):
    out = tmp_path / "extra_sources.json"
    out.write_text('{"stale": true}', encoding="utf-8")
    monkeypatch.setattr(suggestions, "load_ranked", _ranked)
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: False)
    monkeypatch.setattr(
        suggestions,
        "complete_json",
        lambda *_args, **_kwargs: pytest.fail("unexpected AI request"),
    )
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))

    suggestions.main()

    assert not out.exists()
    assert "AI enrichment: disabled" in capsys.readouterr().out


def test_suggest_force_thin_knob_triggers_request(monkeypatch, tmp_path):
    out = tmp_path / "extra_sources.json"
    monkeypatch.setattr(suggestions, "load_ranked", lambda: _ranked(20, ("a", "b")))
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)
    monkeypatch.setenv("AI_FORCE_THIN", "true")
    calls = []

    def suggest(_prompt, *, context, parse):
        calls.append(True)
        assert context == "AI source suggestion"
        return parse(
            '{"new_sources": [{"name": "board", "url": "https://example.test"}], '
            '"source_improvements": []}'
        )

    monkeypatch.setattr(suggestions, "complete_json", suggest)
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))

    suggestions.main()

    assert calls == [True]
    assert json.loads(out.read_text(encoding="utf-8"))["new_sources"][0]["name"] == "board"


def test_suggest_valid_empty_suggestions_exits_zero_without_file(monkeypatch, tmp_path):
    out = tmp_path / "extra_sources.json"
    monkeypatch.setattr(suggestions, "load_ranked", _ranked)
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        suggestions,
        "complete_json",
        lambda _prompt, *, context, parse: parse(
            '{"new_sources": [], "source_improvements": []}'
        ),
    )
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))

    suggestions.main()
    assert not out.exists()


def test_suggest_valid_suggestions_written(monkeypatch, tmp_path):
    out = tmp_path / "extra_sources.json"
    response = {
        "new_sources": [{"name": "board_at", "url": "https://example.test/jobs"}],
        "source_improvements": [
            {"source": "board_a", "improved_url": "https://example.test/search"}
        ],
    }
    monkeypatch.setattr(suggestions, "load_ranked", _ranked)
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)

    def complete(prompt, *, context, parse):
        assert "DACH tech recruitment specialist" in prompt
        assert context == "AI source suggestion"
        return parse(json.dumps(response))

    monkeypatch.setattr(suggestions, "complete_json", complete)
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))
    suggestions.main()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["new_sources"] == response["new_sources"]
    assert payload["source_improvements"] == response["source_improvements"]


@pytest.mark.parametrize(
    "content",
    [
        "not-json",
        "[]",
        "{}",
        '{"new_sources": null, "source_improvements": []}',
        '{"new_sources": [], "source_improvements": null}',
        '{"new_sources": ["bad"], "source_improvements": []}',
        '{"new_sources": [{"name": "board"}], "source_improvements": []}',
        '{"new_sources": [], "source_improvements": ["bad"]}',
        '{"new_sources": [], "source_improvements": [{"source": "board"}]}',
    ],
)
def test_suggest_rejects_wrong_shaped_answer(content):
    with pytest.raises(ValueError):
        suggestions._parse_suggestions(content)


def test_suggest_wrong_shaped_answer_treated_unreadable(monkeypatch, tmp_path):
    out = tmp_path / "extra_sources.json"
    monkeypatch.setattr(suggestions, "load_ranked", _ranked)
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        client, "request_once", lambda *_args, **_kwargs: '{"new_sources": null}'
    )
    monkeypatch.setenv("AI_MAX_ATTEMPTS", "1")
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))
    with pytest.raises(client.AIUnavailable, match="AI source suggestion"):
        suggestions.main()
    assert not out.exists()


def test_suggest_ai_failure_propagates(monkeypatch, tmp_path):
    out = tmp_path / "extra_sources.json"
    monkeypatch.setattr(suggestions, "load_ranked", _ranked)
    monkeypatch.setattr(suggestions, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        suggestions,
        "complete_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            client.AIUnavailable("AI source suggestion", "failed")
        ),
    )
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))
    with pytest.raises(client.AIUnavailable):
        suggestions.main()
    assert not out.exists()
