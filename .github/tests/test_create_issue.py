"""
Unit tests for the digest formatting in `create_issue.py`.

`format_body` builds the GitHub issue markdown. These tests verify the two
recent fixes:
  - the Salary column was removed from the Top 15 table
  - pipe characters in Role/Company/Location cells are escaped so titles like
    "... | Remote | Europe" no longer break the markdown table layout

`format_body` is pure (reads only the passed-in dict + a couple of env vars),
so no gh CLI / network calls are triggered.
"""

import builtins
import io
import json
import os
import subprocess
import sys

import create_issue
import pytest
import scoring
import scoring_config


@pytest.mark.parametrize("weights,expected", [
    ((0.35, 0.35, 0.30), "35% · language 35% · IT relevance 30%"),
    ((0.20, 0.30, 0.50), "20% · language 30% · IT relevance 50%"),
    ((0, 0.5, 0.5), "0% · language 50% · IT relevance 50%"),
    ((0.333, 0.333, 0.334), "33.3% · language 33.3% · IT relevance 33.4%"),
])
def test_digest_configured_weights_header_and_caption(monkeypatch, weights, expected):
    monkeypatch.setattr(scoring_config, "SCORING_CONFIG", {
        **scoring_config.SCORING_CONFIG,
        "weights": dict(zip(("location", "language", "it_relevance"), weights, strict=True)),
    })
    body = create_issue.format_body(_sample_data())
    assert f"**Ranking:** weighted formula (distance {expected})" in body
    assert f"_Weighted score = distance from Vienna {expected} (0–5 scale)._" in body


@pytest.mark.parametrize("weights,expected", [
    ((1, 0, 0), "distance 100% · language 0% · IT relevance 0%"),
    ((0.125, 0.375, 0.5), "distance 12.5% · language 37.5% · IT relevance 50%"),
    ((0.0005, 0.4995, 0.5), "distance 0.05% · language 49.95% · IT relevance 50%"),
    ((0.1, 0.2, 0.7), "distance 10% · language 20% · IT relevance 70%"),
    ((1e-05, 0.49999, 0.5), "distance 0.001% · language 49.999% · IT relevance 50%"),
])
def test_weights_text_precision_edges(monkeypatch, weights, expected):
    monkeypatch.setattr(scoring_config, "SCORING_CONFIG", {
        **scoring_config.SCORING_CONFIG,
        "weights": dict(zip(("location", "language", "it_relevance"), weights, strict=True)),
    })
    assert scoring.ranking_weights_text() == expected
    assert scoring.ranking_weights_text("km") == expected.replace("distance", "km", 1)


@pytest.mark.parametrize("weights,expected", [
    ((0.35, 0.35, 0.30), [4.7, 4.5]),
    ((0.2, 0.3, 0.5), [4.5, 4.7]),
    ((0, 0.5, 0.5), [4.5, 5.0]),
])
def test_configured_formula_golden_order_and_zero(monkeypatch, weights, expected):
    monkeypatch.setattr(scoring_config, "SCORING_CONFIG", {
        **scoring_config.SCORING_CONFIG,
        "weights": dict(zip(("location", "language", "it_relevance"), weights, strict=True)),
        "language": {"en": 5.0, "de": 3.0, "other": 1.2},
        "role_fit": {**scoring_config.SCORING_CONFIG["role_fit"],
                     "it_leadership": 5, "engineering_leadership": 4},
    })
    monkeypatch.setattr(scoring, "_location_distance_score", lambda job: job["distance_score"])
    jobs = [dict(title="Head of Engineering", language_hint="en", distance_score=5),
            dict(title="Head of Software Engineering", language_hint="en", distance_score=3.5)]
    assert [scoring.score_job(job) for job in jobs] == expected
    if weights[0] == 0:
        jobs[1]["distance_score"] = 1.8
        assert scoring.score_job(jobs[1]) == expected[1]


def test_config_only_override_changes_real_score_and_digest(tmp_path):
    cfg = scoring_config.load_scoring_config()
    cfg["weights"] = {"location": 0.2, "language": 0.3, "it_relevance": 0.5}
    cfg["distance"]["unknown"] = 1.8
    cfg["language"]["en"] = 5.0
    cfg["role_fit"]["it_leadership"] = 5
    path = tmp_path / "scoring.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, SCORING_CONFIG=str(path), RANK_GEOCODE="false",
               PYTHONPATH=os.path.dirname(scoring.__file__))
    code = (
        "import scoring, create_issue; "
        "job=dict(title='Head of Software Engineering', language_hint='en', place='—', region='—'); "
        "print(scoring.score_job(job)); print(create_issue.format_body({'jobs':[]}))"
    )
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("4.4\n")
    assert "**Ranking:** weighted formula (distance 20% · language 30% · IT relevance 50%)" in result.stdout
    assert "_Weighted score = distance from Vienna 20% · language 30% · IT relevance 50%" in result.stdout


def _sample_data():
    return {
        "date": "2026-07-07",
        "jobs": [
            {
                "title": "Engineering Manager, Core Platform | Remote | Europe",
                "company": "n8n",
                "location": "Österreich",
                "language_hint": "en",
                "score": 3.9,
                "application_url": "https://at.linkedin.com/jobs/view/123",
            },
            {
                "title": "Head of Engineering",
                "company": "Acme",
                "location": "Wien",
                "language_hint": "en",
                "score": 4.4,
                "application_url": "https://acme.com/jobs/1",
            },
        ],
        "source_stats": {"linkedin_at": 2},
    }


class TestFormatBody:
    def test_returns_string(self):
        assert isinstance(create_issue.format_body(_sample_data()), str)

    def test_header_shows_disabled_when_ai_switch_off(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        body = create_issue.format_body(_sample_data())
        assert "**AI enrichment: disabled**" in body
        assert "AI pre-rank cleanup:" not in body

    def test_header_shows_yes_when_pre_rank_applied(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: True)
        data = _sample_data()
        data["ai_pre_rank_enriched"] = True
        body = create_issue.format_body(data)
        assert "**AI pre-rank cleanup: Yes**" in body

    def test_header_shows_no_changes_when_ai_ran_without_updates(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: True)
        body = create_issue.format_body(_sample_data())
        assert "**AI pre-rank cleanup: ran, no changes needed**" in body

    def test_ai_source_columns_absent_when_ai_disabled(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        body = create_issue.format_body(_funnel_data())
        assert "AI Quality" not in body
        assert "Recommendation" not in body

    def test_no_salary_column_in_top15_header(self):
        body = create_issue.format_body(_sample_data())
        # The ranked-roles header must not contain a Salary column anymore.
        header = "| # | Role | Company | Location | Lang | Score |"
        assert header in body
        assert "Salary |" not in body

    def test_weighting_note_has_no_salary_term(self):
        body = create_issue.format_body(_sample_data())
        assert "salary" not in body.lower()

    def test_pipe_in_title_is_escaped(self):
        body = create_issue.format_body(_sample_data())
        # The literal pipes inside the title must be backslash-escaped.
        assert r"Core Platform \| Remote \| Europe" in body

    def test_top15_rows_have_consistent_column_count(self):
        body = create_issue.format_body(_sample_data())
        lines = body.splitlines()
        header_idx = next(i for i, line in enumerate(lines) if line.startswith("| # | Role |"))

        # Count only *unescaped* pipes — the real column delimiters. Escaped
        # pipes (\|) inside cells are literals and must not split columns.
        def _delimiters(row: str) -> int:
            return row.replace(r"\|", "").count("|")

        header_pipes = _delimiters(lines[header_idx])
        for row in lines[header_idx + 2:header_idx + 4]:
            assert _delimiters(row) == header_pipes

    def test_includes_both_job_titles(self):
        body = create_issue.format_body(_sample_data())
        assert "Head of Engineering" in body
        assert "Engineering Manager, Core Platform" in body

    def test_empty_jobs_still_renders_without_error(self):
        data = {"date": "2026-07-07", "jobs": [], "source_stats": {}}
        body = create_issue.format_body(data)
        assert "Top 15 Ranked Roles" in body

    def test_digest_renders_display_field_when_present(self):
        data = {
            "date": "2026-07-07",
            "jobs": [
                {
                    "title": "CTO",
                    "company": "Acme",
                    "display": "Graz, Steiermark, Österreich",
                    "location": "raw-unused-location",
                    "language_hint": "de",
                    "score": 4.1,
                    "application_url": "https://acme.com/jobs/1",
                }
            ],
            "source_stats": {},
        }
        body = create_issue.format_body(data)
        assert "Graz, Steiermark, Österreich" in body
        assert "raw-unused-location" not in body

    def test_digest_falls_back_to_raw_location_when_no_display(self):
        data = {
            "date": "2026-07-07",
            "jobs": [
                {
                    "title": "Head of Engineering",
                    "company": "Acme",
                    "location": "Wien, Österreich",
                    "language_hint": "de",
                    "score": 4.4,
                    "application_url": "https://acme.com/jobs/2",
                }
            ],
            "source_stats": {},
        }
        body = create_issue.format_body(data)
        assert "Wien, Österreich" in body


class TestBlockedSourceDigest:
    def test_digest_header_lists_blocked_sources(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        data = _sample_data()
        data["blocked_sources"] = {"stepstone_at_hoe": {
            "host": "stepstone.at", "cause": "timeout", "collected_before_block": 0,
        }, "stepstone_at_cto": {"host": "stepstone.at", "cause": "HTTP 403", "collected_before_block": 2}}
        lines = [line for line in create_issue.format_body(data).splitlines() if line.startswith("- Blocked:")]
        assert lines == [
            r"- Blocked: stepstone\_at\_cto (stepstone\.at, HTTP 403, 2 jobs collected before the block)",
            r"- Blocked: stepstone\_at\_hoe (stepstone\.at, timeout or same\-brand breaker skip, 0 jobs collected before unavailable)",
        ]

    def test_digest_header_omits_blocked_line_when_none(self, monkeypatch):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        assert "Blocked:" not in create_issue.format_body(_sample_data())
        assert "Blocked:" not in create_issue.format_body({**_sample_data(), "blocked_sources": {}})

    @pytest.fixture
    def data_files(self, monkeypatch, tmp_path):
        base_path = "/tmp/jobs/jobs_enriched.json"
        raw_path = tmp_path / "jobs_raw.json"
        real_open = builtins.open
        monkeypatch.setattr(create_issue, "RAW_JOBS_PATH", str(raw_path), raising=False)
        monkeypatch.setattr(create_issue.Path, "exists", lambda path: str(path) == base_path)
        monkeypatch.setattr(
            create_issue, "open", lambda path, *a, **k: io.StringIO(
                '{"jobs":[],"blocked_sources":{"stale":{"host":"old.example"}}}'
            ) if path == base_path else real_open(path, *a, **k),
            raising=False,
        )
        return raw_path

    def test_digest_survives_missing_raw_file(self, data_files):
        assert create_issue.load_data()["blocked_sources"] == {}
        blocked = {"source_x": {
            "host": "jobs.example", "cause": "HTTP 403", "collected_before_block": 1,
        }}
        data_files.write_text(json.dumps({"blocked_sources": blocked}), encoding="utf-8")
        assert create_issue.load_data()["blocked_sources"] == blocked
        data_files.write_bytes(b"\xff")
        assert create_issue.load_data()["blocked_sources"] == {}

    @pytest.mark.parametrize(
        ("content", "message"),
        [
            ("not-json", "could not read blocked-source metadata"),
            ("[]", "ignoring malformed raw jobs metadata"),
            ('{"blocked_sources":[]}', "ignoring malformed blocked_sources metadata"),
            (PermissionError("denied"), "could not read blocked-source metadata"),
        ],
    )
    def test_digest_survives_malformed_raw_metadata(self, monkeypatch, capsys, content, message):
        base_path = "/tmp/jobs/jobs_enriched.json"
        monkeypatch.setattr(create_issue, "RAW_JOBS_PATH", "/tmp/jobs/jobs_raw.json", raising=False)
        monkeypatch.setattr(create_issue.Path, "exists", lambda path: str(path) == base_path)

        def fake_open(path, *args, **kwargs):
            if path != base_path and isinstance(content, Exception):
                raise content
            return io.StringIO('{"jobs":[]}' if path == base_path else content)

        monkeypatch.setattr(create_issue, "open", fake_open, raising=False)
        data = create_issue.load_data()
        assert data["jobs"] == []
        assert data["blocked_sources"] == {}
        assert message in capsys.readouterr().err

    def test_digest_header_escapes_untrusted_fields(self, monkeypatch, capsys):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        data = _sample_data()
        data["blocked_sources"] = {"evil](https://attacker.example)\n#heading\u2028\u2029<script>x</script><https://evil.example>": {
            "host": "safe.example`[x]\u2028", "cause": "HTTP 403\n**forged**", "collected_before_block": 1,
        }, "malformed": {"host": "", "cause": "timeout", "collected_before_block": 0}}
        body = create_issue.format_body(data)
        lines = [line for line in body.splitlines() if line.startswith("- Blocked:")]
        assert len(lines) == 1
        assert r"evil\]\(https\:\/\/attacker\.example\) \#heading" in lines[0]
        assert r"\<script\>x\<\/script\>\<https\:\/\/evil\.example\>" in lines[0]
        assert r"safe\.example\`\[x\]" in lines[0]
        assert r"HTTP 403 \*\*forged\*\*" in lines[0]
        assert len(body.splitlines()) == len(body.split("\n"))
        assert "skipping malformed blocked-source record" in capsys.readouterr().err

    def test_digest_malformed_records_warn_and_render_no_lines(self, monkeypatch, capsys):
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        data = _sample_data()
        data["blocked_sources"] = {k: {"host": "jobs.example", "cause": "timeout", "collected_before_block": v}
                                   for k, v in {"bool": True, "string": "1", "negative": -1}.items()}
        body = create_issue.format_body(data)
        assert "Blocked:" not in body
        assert capsys.readouterr().err.count("skipping malformed blocked-source record") == 3

    @pytest.mark.parametrize("jobs", [[], _sample_data()["jobs"]])
    def test_no_jobs_digest_includes_blocked_sources(self, monkeypatch, jobs):
        published = []
        monkeypatch.setattr(create_issue.copilot_client, "ai_enabled", lambda: False)
        monkeypatch.setattr(create_issue, "load_data", lambda: {**_sample_data(), "jobs": jobs,
            "blocked_sources": {"stepstone_at_cto": {"host": "stepstone.at", "cause": "timeout", "collected_before_block": 0}}})
        monkeypatch.setattr(create_issue, "ensure_label", lambda *args: True)
        monkeypatch.setattr(create_issue, "create_issue",
                            lambda title, body, labels: published.append((title, body)) or True)
        with pytest.raises(SystemExit) as exc:
            create_issue.main()
        assert exc.value.code == 0
        assert ("No Listings Retrieved" in published[0][0]) is (not jobs)
        assert "\n\n- Blocked: " in published[0][1]


def _funnel_data():
    # A pool/reached/passed/shortlisted funnel across three sources: a board
    # source that passes, a LinkedIn search source with a 50% pass-share, and a
    # Google source whose rows never reached ranking.
    return {
        "date": "2026-11-11",
        "jobs": [],
        "source_stats": {"karriere_at_cto": 5, "linkedin_at": 10, "google_jobs_at": 3},
        "ranked_funnel": {
            "by_source": {
                "karriere_at_cto": {"pool": 5, "reached": 4, "passed": 3, "shortlisted": 2},
                "linkedin_at": {"pool": 10, "reached": 10, "passed": 5, "shortlisted": 1},
                "google_jobs_at": {"pool": 0, "reached": 0, "passed": 0, "shortlisted": 0},
            },
            "by_family": {
                "linkedin": {"pool": 10},
                "google": {"pool": 0},
                "board": {"pool": 5},
            },
        },
    }


def _source_row(body: str, src: str) -> str:
    return next(ln for ln in body.splitlines() if f"`{src}`" in ln)


class TestSourcePerformanceFunnel:
    def test_funnel_reports_reached_and_passed_per_source(self):
        body = create_issue.format_body(_funnel_data())
        assert "| Source | Scraped | Pool | Reached | Passed | Shortlist | Top 15 | Pass-share |" in body
        row = _source_row(body, "karriere_at_cto")
        # Scraped 5, Pool 5, Reached 4, Passed 3, Shortlist 2 in order.
        assert "| 5 | 5 | 4 | 3 | 2 |" in row

    def test_funnel_reports_family_pool_contribution(self):
        body = create_issue.format_body(_funnel_data())
        assert "Pool contribution by family:" in body
        assert "linkedin 10" in body
        assert "board 5" in body

    def test_funnel_no_100pct_yield_for_unranked_source(self):
        body = create_issue.format_body(_funnel_data())
        row = _source_row(body, "google_jobs_at")
        # reached == 0 → pass-share is '—', never a false 100%.
        assert row.rstrip().endswith("| — |")
        assert "100%" not in row

    def test_funnel_reports_search_source_pass_share(self):
        body = create_issue.format_body(_funnel_data())
        row = _source_row(body, "linkedin_at")
        # passed 5 / reached 10 = 50% pass-share.
        assert row.rstrip().endswith("| 50% |")

    def test_funnel_summary_drops_after_filter_dedup_wording(self):
        body = create_issue.format_body(_funnel_data())
        assert "after filter + dedup" not in body
        # Pin the honest totals: reached = 4+10+0, passed = 3+5+0.
        assert "**14** reached ranking" in body
        assert "**8** passed the role filter" in body

    def test_funnel_counts_pool_source_absent_from_scrape_stats(self):
        # A source present only in the funnel (e.g. an MCP/second-pass merge, no
        # scrape-stats row) must still get a table row and be counted in the
        # totals — otherwise passed < shortlisted and the funnel is non-monotonic.
        data = _funnel_data()
        data["ranked_funnel"]["by_source"]["mcp_merge"] = {
            "pool": 2, "reached": 2, "passed": 2, "shortlisted": 1,
        }
        body = create_issue.format_body(data)
        row = _source_row(body, "mcp_merge")
        # Scraped falls back to 0; its funnel counts still render.
        assert "| 0 | 2 | 2 | 2 | 1 |" in row
        # Totals now include it: reached 14+2, passed 8+2.
        assert "**16** reached ranking" in body
        assert "**10** passed the role filter" in body

    def test_funnel_table_renders_ai_columns_when_present(self):
        data = _funnel_data()
        data["ai_enrichment"] = {
            "source_analysis": [
                {
                    "source": "linkedin_at",
                    "quality_rating": 4,
                    "recommendation": "keep",
                    "note": "strong roles",
                },
            ]
        }
        body = create_issue.format_body(data)
        assert "| Source | Scraped | Pool | Reached | Passed | Shortlist | Top 15 | Pass-share | AI Quality | Recommendation |" in body
        row = _source_row(body, "linkedin_at")
        assert "4/5" in row
        assert "keep — strong roles" in row

    def test_source_table_falls_back_without_funnel(self):
        # A pre-Story-8 artifact (no ranked_funnel) renders the legacy table.
        data = {
            "date": "2026-11-11",
            "jobs": [],
            "source_stats": {"karriere_at_cto": 5},
            "deduped_source_stats": {"karriere_at_cto": 3},
        }
        body = create_issue.format_body(data)
        assert "| Source | Scraped | Unique | Shortlist | Top 15 | Yield |" in body
        assert "after filter + dedup" in body
        assert "Reached | Passed" not in body
