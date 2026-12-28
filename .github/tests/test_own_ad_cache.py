import json
from pathlib import Path

import own_ad_cache as cache
import pytest


@pytest.fixture(autouse=True)
def run_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("OWN_AD_CACHE_DIR", str(tmp_path))


def test_guest_evidence_shared_across_matching_locale_ids():
    cache.save_own_page("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/123", "own")
    assert cache.load_own_page("https://at.linkedin.com/jobs/view/cto-123") == "own"
    assert cache.load_own_page("https://at.linkedin.com/jobs/view/cto-456") is None


def test_stale_evidence_requires_fresh_fetch(monkeypatch):
    monkeypatch.setattr(cache.time, "time", lambda: 0)
    cache.save_own_page("https://www.jobs.ch/job/123", "own")
    monkeypatch.setattr(cache.time, "time", lambda: 7201)
    assert cache.load_own_page("https://www.jobs.ch/job/123") is None


def test_corrupt_identity_is_explicit_error():
    url = "https://www.jobs.ch/job/123"
    cache.save_own_page(url, "own")
    path = cache._path(url)
    data = json.loads(path.read_text())
    data["url"] = "https://www.jobs.ch/job/456"
    path.write_text(json.dumps(data))
    with pytest.raises(RuntimeError, match="Mismatched"):
        cache.load_own_page(url)


def test_disabled_cache_does_not_write(monkeypatch, tmp_path):
    monkeypatch.delenv("OWN_AD_CACHE_DIR")
    cache.save_own_page("https://www.jobs.ch/job/123", "own")
    assert list(tmp_path.iterdir()) == []


def test_workflow_cache_is_attempt_scoped_without_unavailable_runner_context():
    workflow = Path(__file__).parents[1] / "workflows" / "dach-exec-job-alerts.yml"
    line = next(line for line in workflow.read_text().splitlines() if "OWN_AD_CACHE_DIR:" in line)
    assert "/tmp/own-ads-" in line
    assert "github.run_id" in line and "github.run_attempt" in line
    assert "runner." not in line


@pytest.mark.parametrize("redirected,verify,expected", [(False, True, "own"), (True, True, None),
                                                       (False, False, None)])
def test_scrape_shares_only_verified_nonredirected_pages(monkeypatch, redirected, verify, expected):
    from types import SimpleNamespace

    import scrape_jobs
    url = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/123"
    response = SimpleNamespace(status_code=200, text="own", history=[object()] if redirected else [])
    monkeypatch.setattr(scrape_jobs.requests, "Session", lambda: SimpleNamespace(
        headers={}, get=lambda *a, **k: response))
    monkeypatch.setattr(scrape_jobs, "_ssl_verify_option", lambda: verify)
    monkeypatch.setattr(scrape_jobs, "_get_rate_limiter", lambda fam: SimpleNamespace(consume=lambda n: 0))
    monkeypatch.setattr(scrape_jobs, "_polite_delay", lambda url: None)
    assert scrape_jobs.fetch(url, retries=1) == "own"
    assert cache.load_own_page("https://at.linkedin.com/jobs/view/123") == expected
