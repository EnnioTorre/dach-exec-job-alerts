"""Cross-process acceptance for the editable scoring config (BAC-3/5/7).

Every test uses temporary config files through the real loader in a child
process, so no editable default or live resource is involved.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import scoring_config

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent / "scripts"
_NESTED = "SCORING_VARIANT_RUN"
_CUSTOM = {
    "weights": {"location": 0.2, "language": 0.3, "it_relevance": 0.5},
    "distance": {"tiers": [{"max_km": 25, "score": 4.5}], "beyond": 2, "unknown": 3.0},
    "language": {"en": 5.0, "de": 4.0, "other": 1.2},
    "role_fit": {"it_leadership": 4.8, "engineering_leadership": 4.0, "it_ic": 2.5,
                 "engineering_ic": 2.0, "management_only": 1.5, "no_signal": 1.0, "excluded": 1.0},
}


def _write(tmp_path, cfg, name="scoring.json"):
    path = tmp_path / name
    path.write_text(cfg if isinstance(cfg, str) else json.dumps(cfg), encoding="utf-8")
    return path


def _env(path):
    return dict(os.environ, SCORING_CONFIG=str(path), RANK_GEOCODE="false", PYTHONPATH=str(_SCRIPTS))


def test_all_scoring_surfaces_share_custom_config(tmp_path):
    code = (
        "import digest_validation, pool_jobs, rank_jobs, scoring\n"
        "assert pool_jobs.score_job is rank_jobs.score_job is digest_validation.score_job is scoring.score_job\n"
        "job = dict(title='Head of Software Engineering', language_hint='de', place='—', region='—')\n"
        "pooled = pool_jobs.score_all([dict(job)])[0]['score']\n"
        "print(pooled, rank_jobs.score_job(dict(job)), digest_validation.score_job(dict(job)))\n"
    )
    result = subprocess.run([sys.executable, "-c", code], env=_env(_write(tmp_path, _CUSTOM)),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    # 0.2 * unknown 3.0 + 0.3 * German 4.0 + 0.5 * IT leadership 4.8; defaults would give 3.2.
    assert result.stdout == "4.2 4.2 4.2\n"


_INVALID = [
    ("{not json", "cannot load scoring config"),
    (json.dumps({**_CUSTOM, "weights": {**_CUSTOM["weights"], "language": -0.1}}), "weights.language"),
    (json.dumps({**_CUSTOM, "extra": {}}), "unexpected keys ['extra']"),
    (json.dumps({**_CUSTOM, "weights": {"location": 0.4, "language": 0.4, "it_relevance": 0.4}}), "total 1.2"),
]


@pytest.mark.parametrize("script", ["pool_jobs.py", "rank_jobs.py", "digest_validation.py", "create_issue.py"])
@pytest.mark.parametrize("raw,message", _INVALID)
def test_invalid_config_stops_before_scoring_and_publication(tmp_path, script, raw, message):
    path = _write(tmp_path, raw)
    result = subprocess.run([sys.executable, str(_SCRIPTS / script)], env=_env(path), cwd=tmp_path,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode != 0
    assert str(path) in result.stderr and message in result.stderr
    assert "gh issue" not in result.stdout + result.stderr


def test_failure_notify_watches_the_daily_workflow():
    workflows = _TESTS.parent / "workflows"
    daily = (workflows / "dach-exec-job-alerts.yml").read_text(encoding="utf-8")
    notify = (workflows / "dach-exec-job-alerts-failure-notify.yml").read_text(encoding="utf-8")
    assert daily.startswith("name: dach-exec-job-alerts\n")
    assert 'workflows: ["dach-exec-job-alerts"]' in notify and "'failure'" in notify


@pytest.mark.skipif(os.environ.get(_NESTED) == "1", reason="nested variant run")
@pytest.mark.parametrize("name,section,key,value", [
    ("weights", "weights", None, {"location": 0.2, "language": 0.3, "it_relevance": 0.5}),
    ("german", "language", "de", 4.0),
])
def test_valid_config_only_variants_pass_regression_suite(tmp_path, name, section, key, value):
    cfg = scoring_config.load_scoring_config()
    if key:
        cfg[section][key] = value
    else:
        cfg[section] = value
    path = _write(tmp_path, cfg, f"{name}.json")
    files = [str(_TESTS / f"test_{part}.py") for part in ("scoring", "rank_jobs", "pool_jobs", "create_issue")]
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-p", "no:cacheprovider", *files],
        env=dict(_env(path), **{_NESTED: "1"}), capture_output=True, text=True, timeout=300,
    )
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-500:]
