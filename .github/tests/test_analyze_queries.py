import json

import analyze_queries as analysis
import pytest


def observation(**changes):
    return {"run": 0, "health": "healthy", "pool": 0, "shortlisted": 0,
            "publication_known": True, "published": [], **changes}


@pytest.mark.parametrize("count,expected", [(2, "inconclusive"), (3, "candidate")])
def test_three_healthy_observation_boundary(count, expected):
    assert analysis.classify([observation(run=n) for n in range(count)])[0] == expected


@pytest.mark.parametrize("changes", [{"health": "blocked_or_failed"}, {"health": "unknown"},
                                     {"pool": None}, {"publication_known": False}])
def test_incomplete_or_failed_evidence_is_not_zero_yield(changes):
    assert analysis.classify([observation(**changes)] * 5)[0] == "inconclusive"


@pytest.mark.parametrize("changes", [{"pool": 1}, {"shortlisted": 1},
                                     {"published": [{"title": "CTO", "url": "https://x"}]}])
def test_positive_evidence_protects_query(changes):
    assert analysis.classify([observation(**changes)])[0] == "keep"


def test_offline_report_protects_published_rows_and_splits_changed_query(tmp_path):
    url = "https://www.jobs.ch/job/1"
    for n in range(3):
        folder = tmp_path / str(n)
        folder.mkdir()
        files = {
            "run.json": {"databaseId": n, "headSha": str(n), "conclusion": "success"},
            "sources.json": {"sources": [{"name": "board", "type": "html", "url": f"https://x/{n}"}]},
            "position_filter.json": {"search_keyword_sets": {}},
            "jobs_raw.json": {"stats": {"board": 1}, "jobs": [
                {"source_name": "board", "title": "CTO", "application_url": url},
                {"source_name": "board", "title": "Warning", "application_url": url + "warn"}]},
            "jobs_pool.json": {"jobs": []},
            "jobs_ranked.json": {"ranked_funnel": {"by_source": {}}},
        }
        for name, data in files.items():
            (folder / name).write_text(json.dumps(data))
        (folder / "run.log").write_text("Fetching board [html]\nIssue created: https://github.com/x/1")
    (tmp_path / "issues.json").write_text(json.dumps([
        {"url": "https://github.com/x/1", "body": f"| 1 | [CTO]({url}) |\n> - [Warning]({url}warn)"}]))
    report = analysis.analyze(tmp_path)
    assert len(report["queries"]) == 3
    assert all(q["classification"] == "keep" for q in report["queries"])
    assert report["queries"][0]["observations"][0]["published"][0]["title"] == "CTO"
    assert len(report["queries"][0]["observations"][0]["published"]) == 1
    assert report == analysis.analyze(tmp_path)
    (tmp_path / "3").mkdir()
    for path in (tmp_path / "0").iterdir():
        (tmp_path / "3" / path.name).write_text(path.read_text())
    assert analysis.classify([observation()] * 3)[0] == "inconclusive"
    (tmp_path / "issues.json").unlink()
    for folder in tmp_path.iterdir():
        if folder.is_dir():
            meta = json.loads((folder / "run.json").read_text())
            (folder / "run.json").write_text(json.dumps({**meta, "conclusion": "failure"}))
    assert all(q["classification"] == "inconclusive" for q in analysis.analyze(tmp_path)["queries"])
    assert not any(o["publication_known"] for q in analysis.analyze(tmp_path)["queries"]
                   for o in q["observations"])
    (tmp_path / "0" / "jobs_pool.json").unlink()
    assert analysis.analyze(tmp_path)["queries"][0]["observations"][0]["pool"] is None


def test_missing_metadata_is_explicit(tmp_path):
    (tmp_path / "run").mkdir()
    with pytest.raises(ValueError, match="missing run.json"):
        analysis.analyze(tmp_path)


def test_blocked_source_log_is_not_healthy():
    blocks = analysis.health_blocks("Fetching li [linkedin_api]\nHTTP 429\nFetching x [html]\nok")
    assert "HTTP 429" in "\n".join(blocks["li"])
    assert "HTTP 429" not in "\n".join(blocks["x"])


def test_duplicate_runs_cannot_supply_third_observation():
    observations = [observation(run=1), observation(run=2), observation(run=2)]
    assert analysis.classify(observations)[0] == "inconclusive"
    observations.append(observation(run=3))
    assert analysis.classify(observations)[0] == "candidate"
