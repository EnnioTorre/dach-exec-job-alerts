"""
Unit tests for the scraper validation loop (test_scraper_loop.py).

Covers:
  - the pure `validate()` threshold logic
  - the new read-only fast path in `main()`: when existing artifacts already
    pass validation, the scraper must NOT be re-run (this is the fix for the
    stale-stats desync where re-scraping clobbered jobs_raw.json while
    jobs_raw_ai.json kept first-pass data).

`main()` shells out via `_run`; tests monkeypatch it so nothing is executed.
"""

import json
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_scraper_loop as loop


def _write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def _point_files(monkeypatch, tmp_path, raw_obj, ranked_obj):
    raw = tmp_path / "jobs_raw.json"
    ranked = tmp_path / "jobs_ranked.json"
    _write(raw, raw_obj)
    _write(ranked, ranked_obj)
    monkeypatch.setattr(loop, "RAW", raw)
    monkeypatch.setattr(loop, "RANKED", ranked)
    return raw, ranked


def _good_raw():
    return {
        "jobs": [{"title": f"Job {i}", "source_name": "linkedin_at_leader_0"} for i in range(15)],
        "stats": {"linkedin_at_leader_0": 10, "stepstone_at_cto": 5},
    }


def _good_ranked():
    return {
        "jobs": [
            {"title": "A", "source_name": "linkedin_at_leader_0"},
            {"title": "B", "source_name": "stepstone_at_cto"},
        ]
    }


class TestValidate:
    def test_passes_on_healthy_output(self, monkeypatch, tmp_path):
        _point_files(monkeypatch, tmp_path, _good_raw(), _good_ranked())
        ok, reason = loop.validate(10, 1, 2, 2, 1, 1)
        assert ok is True
        assert "valid result" in reason

    def test_fails_when_raw_too_low(self, monkeypatch, tmp_path):
        _point_files(monkeypatch, tmp_path, {"jobs": [{"title": "x"}], "stats": {"a": 1, "b": 1}}, _good_ranked())
        ok, reason = loop.validate(10, 1, 2, 2, 1, 1)
        assert ok is False
        assert "raw jobs too low" in reason

    def test_fails_when_missing_raw(self, monkeypatch, tmp_path):
        ranked = tmp_path / "jobs_ranked.json"
        _write(ranked, _good_ranked())
        monkeypatch.setattr(loop, "RAW", tmp_path / "does_not_exist.json")
        monkeypatch.setattr(loop, "RANKED", ranked)
        ok, reason = loop.validate(10, 1, 2, 2, 1, 1)
        assert ok is False
        assert "missing" in reason

    def test_fails_when_all_ranked_are_karriere(self, monkeypatch, tmp_path):
        ranked = {"jobs": [{"title": "A", "source_name": "karriere_at_cto"}]}
        _point_files(monkeypatch, tmp_path, _good_raw(), ranked)
        ok, reason = loop.validate(10, 1, 2, 1, 1, 1)
        assert ok is False
        assert "non-karriere" in reason


class TestReadOnlyFastPath:
    def test_skips_rescrape_when_already_valid(self, monkeypatch, tmp_path):
        _point_files(monkeypatch, tmp_path, _good_raw(), _good_ranked())

        # If the scraper is invoked, the test must fail — the whole point of the
        # fix is that valid existing output is not clobbered by a re-scrape.
        def _boom(*a, **k):
            raise AssertionError("_run must not be called when output is valid")

        monkeypatch.setattr(loop, "_run", _boom)
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_MIN_RAW", "10")
        monkeypatch.setenv("TEST_MIN_RANKED", "1")
        monkeypatch.setenv("TEST_MIN_ACTIVE_SOURCES", "2")
        monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "2")

        assert loop.main() == 0

    def test_enters_loop_when_output_invalid(self, monkeypatch, tmp_path):
        # Raw too low → not valid → must attempt a re-scrape (here mocked to
        # "fail" so we don't actually run anything and the loop exits non-zero).
        _point_files(monkeypatch, tmp_path, {"jobs": [], "stats": {}}, {"jobs": []})

        calls = {"n": 0}

        def _fake_run(cmd, extra_env=None):
            calls["n"] += 1
            return (1, "", "boom")  # non-zero → attempt fails

        monkeypatch.setattr(loop, "_run", _fake_run)
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_ATTEMPTS", "1")
        monkeypatch.setenv("TEST_MIN_RAW", "10")

        rc = loop.main()
        assert rc == 1
        assert calls["n"] >= 1  # the scraper WAS invoked for the invalid case


# ---------------------------------------------------------------------------
# Fail-loud geolocation end-to-end (Story 12 / ADR-0002)
# ---------------------------------------------------------------------------


class TestGeocodeOutageLoop:
    @pytest.mark.parametrize("prior_failure", [False, True])
    def test_loop_does_not_retry_scrape_location_outage(self, monkeypatch, tmp_path, capsys, prior_failure):
        monkeypatch.setattr(loop, "RAW", tmp_path / "missing_raw.json")
        monkeypatch.setattr(loop, "RANKED", tmp_path / "missing_ranked.json")
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_ATTEMPTS", "3")
        calls = []

        def fake_run(cmd, extra_env=None):
            calls.append(cmd)
            return (1 if prior_failure and len(calls) == 1 else 3, "", "GEOCODE_UNAVAILABLE: down")

        def unexpected_validation(*a, **k):
            pytest.fail("failed scrape must not reach validation")

        monkeypatch.setattr(loop, "_run", fake_run)
        monkeypatch.setattr(loop, "validate", unexpected_validation)
        assert loop.main() == 3
        assert calls == [["python3", ".github/scripts/scrape_jobs.py"]] * (2 if prior_failure else 1)
        assert "scrape hit a geolocation outage (exit 3); aborting without retry" in capsys.readouterr().out

    @pytest.mark.parametrize("recover", [False, True])
    def test_loop_still_retries_other_scrape_failures(self, monkeypatch, tmp_path, recover):
        monkeypatch.setattr(loop, "RAW", tmp_path / "missing_raw.json")
        monkeypatch.setattr(loop, "RANKED", tmp_path / "missing_ranked.json")
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_ATTEMPTS", "3")
        calls = []
        validations = []

        def fake_run(cmd, extra_env=None):
            calls.append(cmd[1])
            return (0 if recover and len(calls) > 1 else 1, "", "")

        monkeypatch.setattr(loop, "_run", fake_run)
        monkeypatch.setattr(loop, "validate", lambda *a: validations.append(1) or (True, "valid"))
        assert loop.main() == (0 if recover else 1)
        scrape = ".github/scripts/scrape_jobs.py"
        assert calls == ([scrape, scrape, ".github/scripts/rank_jobs.py"] if recover else [scrape] * 3)
        assert validations == ([1] if recover else [])

    def test_scraper_loop_does_not_retry_on_geocode_outage(self, monkeypatch, tmp_path):
        # Invalid existing output → enter the loop. Rank reports a hard outage;
        # the loop must abort immediately (no second attempt) and return the code.
        _point_files(monkeypatch, tmp_path, {"jobs": [], "stats": {}}, {"jobs": []})
        rank_calls = {"n": 0}

        def _fake_run(cmd, extra_env=None):
            if "rank_jobs.py" in cmd[1]:
                rank_calls["n"] += 1
                return (loop.EXIT_GEOCODE_UNAVAILABLE, "", "GEOCODE_UNAVAILABLE: down")
            return (0, "", "")  # scrape ok

        monkeypatch.setattr(loop, "_run", _fake_run)
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_ATTEMPTS", "3")

        rc = loop.main()
        assert rc == loop.EXIT_GEOCODE_UNAVAILABLE
        assert rank_calls["n"] == 1  # aborted — not retried 3×

    def test_scraper_loop_still_retries_genuine_bad_pass(self, monkeypatch, tmp_path):
        # A plain non-zero rank exit still retries up to TEST_ATTEMPTS.
        _point_files(monkeypatch, tmp_path, {"jobs": [], "stats": {}}, {"jobs": []})
        rank_calls = {"n": 0}

        def _fake_run(cmd, extra_env=None):
            if "rank_jobs.py" in cmd[1]:
                rank_calls["n"] += 1
                return (1, "", "boom")  # generic failure
            return (0, "", "")

        monkeypatch.setattr(loop, "_run", _fake_run)
        monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
        monkeypatch.setenv("TEST_ATTEMPTS", "2")

        rc = loop.main()
        assert rc == 1
        assert rank_calls["n"] == 2  # retried, not aborted


def test_workflow_final_rerank_not_continue_on_error():
    # The authoritative Stage-3c re-rank must fail the run on an outage, while the
    # optional AI stages stay continue-on-error (ADR-0002 end-to-end).
    wf = Path(__file__).resolve().parents[1] / "workflows" / "dach-exec-job-alerts.yml"
    text = wf.read_text(encoding="utf-8")
    # The step's own YAML, bounded by the next stage's comment banner.
    block = text.split("- name: Re-rank after second pass", 1)[1].split("# ---", 1)[0]
    assert "continue-on-error" not in block
    assert "continue-on-error: true" in text  # the AI stages still have it


def test_location_outage_fails_run_no_digest(monkeypatch, tmp_path):
    raw, ranked = _point_files(monkeypatch, tmp_path, {"jobs": [], "stats": {}}, {"jobs": []})
    real_exists, real_open = Path.exists, Path.open
    artifacts = {Path("/tmp/jobs/jobs_raw.json"): raw, Path("/tmp/jobs/jobs_ranked.json"): ranked}
    monkeypatch.setattr(Path, "exists", lambda p: real_exists(artifacts.get(p, p)))
    monkeypatch.setattr(Path, "open", lambda p, *a, **k: real_open(artifacts.get(p, p), *a, **k))
    monkeypatch.setattr(loop.os, "makedirs", lambda *a, **k: None)
    monkeypatch.setenv("TEST_ATTEMPTS", "3")
    calls = []

    def fake_subprocess(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=3, stdout="", stderr="GEOCODE_UNAVAILABLE: down")

    monkeypatch.setattr(loop.subprocess, "run", fake_subprocess)
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(Path(loop.__file__)), run_name="__main__")
    assert exc.value.code == 3
    assert calls == [["python3", ".github/scripts/scrape_jobs.py"]]
    assert json.loads(raw.read_text()) == {"jobs": [], "stats": {}}
    wf = Path(__file__).resolve().parents[1] / "workflows" / "dach-exec-job-alerts.yml"
    steps = wf.read_text(encoding="utf-8").split("      - name: ")
    validation = next(step for step in steps if step.startswith("Validate scraper loop\n"))
    publication = next(step for step in steps if step.startswith("Create digest issue\n"))
    assert steps.index(validation) < steps.index(publication)
    for step in (validation, publication):
        yaml = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
        assert "continue-on-error:" not in yaml
        assert "if:" not in yaml  # Default success() gates publication on prior steps.
