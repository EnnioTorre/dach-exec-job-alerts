"""Tests for source-suggestion stage gating."""

import ai_suggest_sources as suggestions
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
        "call_github_models",
        lambda *_args: pytest.fail("unexpected AI request"),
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
        "call_github_models",
        lambda *_args: pytest.fail("unexpected AI request"),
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

    def suggest(_prompt):
        calls.append(True)
        return {"new_sources": [], "source_improvements": []}

    monkeypatch.setattr(suggestions, "call_github_models", suggest)
    monkeypatch.setattr(suggestions, "EXTRA_SOURCES_PATH", str(out))

    with pytest.raises(SystemExit) as exc_info:
        suggestions.main()

    assert calls == [True]
    assert exc_info.value.code == 1
    assert not out.exists()
