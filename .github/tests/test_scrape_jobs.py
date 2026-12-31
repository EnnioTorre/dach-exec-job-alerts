"""
Unit tests for the pure helpers in `scrape_jobs.py`.

Focus areas:
  - `_infer_language_hint`: the DE/EN heuristic detector (recently overhauled)
  - `_market_lang_hint`: German-market default + title-free page probing
  - URL/host helpers: `_domain_family`, `_is_google_url`, `_extract_company_from_host`
  - misc: `_clean_text`, `_extract_salary`, `_parse_retry_after`,
    `_exponential_backoff_delay`
  - refactor-extracted helpers: `_source_family`, `_dedup_by_source_family`,
    `_count_by`, `_parse_source_content`

Network is never hit: the one function that would fetch a page
(`_market_lang_hint`) is exercised with monkeypatched enrichment.
"""

import json
import re
from pathlib import Path

import pytest
import scrape_jobs


@pytest.fixture(autouse=True)
def _clear_shared_page_html_cache():
    scrape_jobs._PAGE_HTML_CACHE.clear()


# ---------------------------------------------------------------------------
# _infer_language_hint
# ---------------------------------------------------------------------------

class TestInferLanguageHint:
    def test_empty_text_defaults_to_english(self):
        assert scrape_jobs._infer_language_hint("") == "en"
        assert scrape_jobs._infer_language_hint("   ") == "en"

    def test_clear_english_description(self):
        text = "We are looking for a Head of Engineering to join our team and lead our platform."
        assert scrape_jobs._infer_language_hint(text) == "en"

    def test_clear_german_description(self):
        text = "Wir suchen einen Leiter für unser Unternehmen mit Erfahrung im Bereich Entwicklung."
        assert scrape_jobs._infer_language_hint(text) == "de"

    def test_umlauts_signal_german(self):
        assert scrape_jobs._infer_language_hint("Softwareentwickler in München") == "de"

    def test_gender_notation_flags_german_even_with_english_title(self):
        # English-looking title, but German gender marker (m/w/d) → German audience.
        assert scrape_jobs._infer_language_hint("Software Engineer (m/w/d)") == "de"

    def test_explicit_german_requirement_wins_immediately(self):
        assert scrape_jobs._infer_language_hint("Fluent Deutschkenntnisse required") == "de"

    def test_english_exec_title_stays_english(self):
        assert scrape_jobs._infer_language_hint("Chief Technology Officer") == "en"

    def test_gender_neutral_suffix_flags_german(self):
        assert scrape_jobs._infer_language_hint("Mitarbeiter:innen gesucht") == "de"

    def test_library_verdict_used_for_long_body(self, monkeypatch):
        # When the optional library reports a confident verdict for a long body,
        # it is trusted (this is the issue #44 path: long German ad misread by
        # the pure heuristic). We stub the library layer to stay offline.
        monkeypatch.setattr(scrape_jobs, "_detect_lang_via_library", lambda text: "de")
        long_text = "This English wording alone " * 5
        assert scrape_jobs._infer_language_hint(long_text) == "de"

    def test_gender_marker_overrides_library(self, monkeypatch):
        # DACH audience markers must win even if the library says English.
        monkeypatch.setattr(scrape_jobs, "_detect_lang_via_library", lambda text: "en")
        assert scrape_jobs._infer_language_hint("Software Engineer (m/w/d)") == "de"


# ---------------------------------------------------------------------------
# _normalize_for_langdetect / _detect_lang_via_library
# ---------------------------------------------------------------------------

class TestNormalizeForLangDetect:
    def test_keeps_umlauts_drops_noise(self):
        raw = "Geschäftsführer (m/w/d) — 120.000€ — mail@x.co https://x.co/jobs?id=7 🚀"
        out = scrape_jobs._normalize_for_langdetect(raw)
        assert "Geschäftsführer" in out
        # digits, urls, emails, currency, emoji and punctuation are stripped
        assert "120" not in out and "€" not in out
        assert "http" not in out and "@" not in out and "🚀" not in out

    def test_respects_max_chars(self):
        assert len(scrape_jobs._normalize_for_langdetect("wort " * 500, max_chars=50)) <= 50


class TestDetectLangViaLibrary:
    def test_returns_none_when_library_absent(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_ld_detect_langs", None)
        assert scrape_jobs._detect_lang_via_library("Wir suchen einen Leiter") is None

    def test_returns_none_for_short_sample(self, monkeypatch):
        # Even with a "library" present, too-short samples are not trusted.
        monkeypatch.setattr(scrape_jobs, "_ld_detect_langs", lambda s: [])
        assert scrape_jobs._detect_lang_via_library("kurz") is None

    def test_picks_confident_de_en_candidate(self, monkeypatch):
        class _Cand:
            def __init__(self, lang, prob):
                self.lang, self.prob = lang, prob

        monkeypatch.setattr(scrape_jobs, "_ld_detect_langs", lambda s: [_Cand("de", 0.95)])
        long_text = "Wir suchen einen erfahrenen Leiter für unser Unternehmen im Bereich Entwicklung."
        assert scrape_jobs._detect_lang_via_library(long_text) == "de"

    def test_ignores_low_confidence(self, monkeypatch):
        class _Cand:
            def __init__(self, lang, prob):
                self.lang, self.prob = lang, prob

        monkeypatch.setattr(scrape_jobs, "_ld_detect_langs", lambda s: [_Cand("de", 0.40)])
        long_text = "Wir suchen einen erfahrenen Leiter für unser Unternehmen im Bereich Entwicklung."
        assert scrape_jobs._detect_lang_via_library(long_text) is None


# ---------------------------------------------------------------------------
# detect_language ("which language is this?" — does NOT collapse to de/en)
# ---------------------------------------------------------------------------

class TestDetectLanguage:
    def test_blank_is_undetermined(self):
        assert scrape_jobs.detect_language("") == "und"
        assert scrape_jobs.detect_language("   ") == "und"

    def test_audience_marker_pins_german(self, monkeypatch):
        # (m/w/d) wins even if the library would say English.
        monkeypatch.setattr(scrape_jobs, "_langdetect_top", lambda text, **k: ("en", 0.99))
        assert scrape_jobs.detect_language("Software Engineer (m/w/d)") == "de"

    def test_third_language_surfaces_as_its_own_code(self, monkeypatch):
        # A confident non-de/en verdict is reported as-is (the "rest" bucket).
        monkeypatch.setattr(scrape_jobs, "_langdetect_top", lambda text, **k: ("fr", 0.97))
        assert scrape_jobs.detect_language("Nous recherchons un ingénieur logiciel expérimenté.") == "fr"

    def test_low_confidence_falls_back_to_heuristic(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_langdetect_top", lambda text, **k: ("fr", 0.30))
        text = "We are looking for a Head of Engineering to join our team and lead our platform."
        assert scrape_jobs.detect_language(text) == "en"

    def test_falls_back_to_heuristic_without_library(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_langdetect_top", lambda text, **k: None)
        assert scrape_jobs.detect_language("Wir suchen einen Leiter im Bereich Entwicklung.") == "de"


# ---------------------------------------------------------------------------
# Reliable language tags: _normalize_lang_tag / _language_tag_from_html
# ---------------------------------------------------------------------------

class TestLanguageTags:
    @pytest.mark.parametrize("raw,expected", [
        ("de", "de"), ("de-DE", "de"), ("de_AT", "de"), ("German", "de"),
        ("Deutsch", "de"), ("en", "en"), ("en-GB", "en"), ("English", "en"),
        ("fr-FR", "fr"), ("Italian", "it"), ("es", "es"),
        ("", None), (None, None), ("!!", None), ("xyzzy", None),
    ])
    def test_normalize_lang_tag(self, raw, expected):
        assert scrape_jobs._normalize_lang_tag(raw) == expected

    def test_tag_from_jsonld_inlanguage(self):
        html = (
            '<html lang="en"><script type="application/ld+json">'
            '{"@type":"JobPosting","title":"X","inLanguage":"de-DE"}'
            '</script></html>'
        )
        # JSON-LD inLanguage is per-posting → wins over the page <html lang>.
        assert scrape_jobs._language_tag_from_html(html) == "de"

    def test_tag_from_html_lang_attribute(self):
        assert scrape_jobs._language_tag_from_html('<html lang="de-AT"></html>') == "de"

    def test_tag_from_meta_content_language(self):
        html = '<html><head><meta http-equiv="content-language" content="fr"></head></html>'
        assert scrape_jobs._language_tag_from_html(html) == "fr"

    def test_no_tag_returns_none(self):
        assert scrape_jobs._language_tag_from_html("<html><body>hi</body></html>") is None


# ---------------------------------------------------------------------------
# detect_job_language — title prose never decides the language
# ---------------------------------------------------------------------------

class TestDetectJobLanguage:
    def test_explicit_tag_wins(self):
        assert scrape_jobs.detect_job_language(tag="de-DE", body="totally english body text here") == "de"

    def test_html_tag_used_when_no_explicit_tag(self):
        assert scrape_jobs.detect_job_language(html='<html lang="fr"></html>') == "fr"

    def test_body_detection_when_no_tag(self):
        body = "Wir suchen einen erfahrenen Leiter für unser Unternehmen im Bereich Entwicklung."
        assert scrape_jobs.detect_job_language(body=body, allow_fetch=False) == "de"

    def test_title_prose_alone_is_not_used(self):
        # English title, no body/tag, no fetch → unknown, NOT 'en'.
        assert scrape_jobs.detect_job_language(markers_text="Chief Technology Officer", allow_fetch=False) == ""

    def test_title_marker_counts(self):
        # (m/w/d) in the title is a structural locale marker → 'de'.
        assert scrape_jobs.detect_job_language(markers_text="Cloud Architect (m/w/d)", allow_fetch=False) == "de"

    def test_fetch_used_as_last_resort(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: "en")
        assert scrape_jobs.detect_job_language(url="https://x.co/job/1") == "en"

    def test_market_default_when_all_else_fails(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
        assert scrape_jobs.detect_job_language(url="https://x.co/job/1", market_default="de") == "de"


# ---------------------------------------------------------------------------
# _market_lang_hint (card boards — title prose ignored; tag/body or default)
# ---------------------------------------------------------------------------

class TestMarketLangHint:
    def test_german_market_title_prose_is_ignored(self, monkeypatch):
        # A German-looking title alone must NOT decide the language; with a
        # German-market host and no fetch result, we lean on the market default.
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
        assert scrape_jobs._market_lang_hint("https://karriere.at/jobs/1", "karriere_at", "Leiter Entwicklung") == "de"

    def test_audience_marker_in_title_returns_de_without_fetch(self, monkeypatch):
        # (m/w/d) is a structural locale marker, not title prose → 'de', no fetch.
        def _boom(url):  # pragma: no cover - must not be called
            raise AssertionError("page fetch should not happen when a marker is present")

        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", _boom)
        assert scrape_jobs._market_lang_hint("https://karriere.at/jobs/2", "karriere_at", "Cloud Architect (m/w/d)") == "de"

    def test_defaults_de_when_enrichment_disabled(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "false")
        assert scrape_jobs._market_lang_hint("https://karriere.at/jobs/3", "karriere_at", "Chief Technology Officer") == "de"

    def test_uses_page_language_when_enabled(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: "en")
        assert scrape_jobs._market_lang_hint("https://karriere.at/jobs/4", "karriere_at", "Chief Technology Officer") == "en"

    def test_neutral_host_is_unknown_when_probe_returns_none(self, monkeypatch):
        # jobs.ch is multilingual → no safe default; unknown ('') beats a guess.
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
        assert scrape_jobs._market_lang_hint("https://www.jobs.ch/en/vacancies/5", "jobs_ch", "Chief Technology Officer") == ""


# ---------------------------------------------------------------------------
# _serp_lang_hint
# ---------------------------------------------------------------------------

class TestSerpLangHint:
    def test_german_snippet_returns_de_without_enrichment(self, monkeypatch):
        # A clearly German snippet must not trigger any network enrichment.
        def _boom(*a, **k):  # pragma: no cover - must not be called
            raise AssertionError("enrichment should not run for a German snippet")

        monkeypatch.setattr(scrape_jobs, "_fetch_linkedin_job_language", _boom)
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", _boom)
        lang = scrape_jobs._serp_lang_hint(
            "Softwareentwickler (m/w/d)", "Acme GmbH",
            "Wir suchen einen Leiter für unser Unternehmen mit Erfahrung.",
            "https://www.linkedin.com/jobs/view/123",
        )
        assert lang == "de"

    def test_english_linkedin_row_uses_linkedin_enrichment(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        seen = {}

        def _ld(job_id):
            seen["job_id"] = job_id
            return "de"

        monkeypatch.setattr(scrape_jobs, "_fetch_linkedin_job_language", _ld)
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language",
                            lambda url: (_ for _ in ()).throw(AssertionError("wrong enricher")))
        lang = scrape_jobs._serp_lang_hint(
            "Head of Engineering", "Acme",
            "Lead our platform team.",
            "https://www.linkedin.com/jobs/view/4055123/",
        )
        assert lang == "de"
        assert seen["job_id"] == "4055123"

    def test_english_generic_row_uses_page_enrichment(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: "de")
        lang = scrape_jobs._serp_lang_hint(
            "Engineering Manager", "Acme",
            "Join our team.",
            "https://www.stepstone.de/jobs/12345",
        )
        assert lang == "de"

    def test_disabled_enrichment_leans_de_on_german_market_host(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "false")
        lang = scrape_jobs._serp_lang_hint(
            "Engineering Manager", "Acme",
            "Join our team.",
            "https://www.stepstone.at/jobs/999",
        )
        assert lang == "de"

    def test_disabled_enrichment_keeps_en_on_neutral_host(self, monkeypatch):
        # Neutral host, no substantial body, enrichment off → unknown (''), not a
        # title-prose guess. The AI pre-rank step fills it later.
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "false")
        lang = scrape_jobs._serp_lang_hint(
            "Engineering Manager", "Acme",
            "Join our team.",
            "https://www.jobs.ch/en/vacancies/12345",
        )
        assert lang == ""

    def test_enrichment_unavailable_keeps_en_on_neutral_host(self, monkeypatch):
        # LinkedIn URL but enrichment returns None → unknown ('') on a neutral
        # host (linkedin.com is not a German-market fallback), not a title guess.
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_linkedin_job_language", lambda job_id: None)
        lang = scrape_jobs._serp_lang_hint(
            "Head of Engineering", "Acme",
            "Lead our platform team.",
            "https://www.linkedin.com/jobs/view/777/",
        )
        assert lang == ""


# ---------------------------------------------------------------------------
# Bolzano / South Tyrol source coverage
# ---------------------------------------------------------------------------

class TestBolzanoSources:
    def test_linkedin_bolzano_source_present(self):
        names = {s["name"] for s in scrape_jobs.SOURCES}
        assert "linkedin_bolzano_0" in names

    def test_google_bolzano_source_present_and_mapped(self):
        by_name = {s["name"]: s for s in scrape_jobs.SOURCES}
        assert "google_jobs_bolzano" in by_name
        assert by_name["google_jobs_bolzano"]["region"] == "IT"
        # The parser mapping for the google Bolzano source must exist.
        assert "google_jobs_bolzano" in scrape_jobs.PARSER_MAP

    def test_italy_region_matches_bolzano_locations(self):
        assert scrape_jobs._region_matches("Bolzano, Italy", "IT")
        assert scrape_jobs._region_matches("Bozen, Südtirol", "IT")
        assert not scrape_jobs._region_matches("Berlin, Germany", "IT")


# ---------------------------------------------------------------------------
# _domain_family / _is_google_url
# ---------------------------------------------------------------------------

class TestDomainFamily:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("https://www.google.com/search?q=x", "google"),
            ("https://www.google.de/search", "google"),
            ("https://at.linkedin.com/jobs/view/1", "linkedin.com"),
            ("https://www.karriere.at/jobs/1", "karriere.at"),
            ("https://arbeitnow.com/api/job-board-api", "arbeitnow.com"),
        ],
    )
    def test_domain_family(self, url, expected):
        assert scrape_jobs._domain_family(url) == expected

    def test_is_google_url_true(self):
        assert scrape_jobs._is_google_url("https://www.google.at/search?q=cto") is True

    def test_is_google_url_false(self):
        assert scrape_jobs._is_google_url("https://at.linkedin.com/jobs") is False


# ---------------------------------------------------------------------------
# _extract_company_from_host
# ---------------------------------------------------------------------------

class TestExtractCompanyFromHost:
    def test_strips_www_and_titlecases(self):
        assert scrape_jobs._extract_company_from_host("https://www.acme-corp.com/jobs/1") == "Acme Corp"

    def test_underscores_become_spaces(self):
        assert scrape_jobs._extract_company_from_host("https://tgs_international.io/x") == "Tgs International"


# ---------------------------------------------------------------------------
# _clean_text
# ---------------------------------------------------------------------------

class TestCleanText:
    def test_collapses_whitespace_and_trims(self):
        assert scrape_jobs._clean_text("  Head  of\n  Engineering \t") == "Head of Engineering"

    def test_empty_string(self):
        assert scrape_jobs._clean_text("") == ""


# ---------------------------------------------------------------------------
# _extract_salary
# ---------------------------------------------------------------------------

class TestExtractSalary:
    def test_extracts_eur_range(self):
        assert scrape_jobs._extract_salary("Gehalt: EUR 80.000 - EUR 120.000 brutto") == "EUR 80.000 - EUR 120.000"

    def test_no_salary_returns_empty(self):
        assert scrape_jobs._extract_salary("A great role with a great team.") == ""


# ---------------------------------------------------------------------------
# _parse_retry_after
# ---------------------------------------------------------------------------

class _FakeResponse:
    def __init__(self, headers):
        self.headers = headers


class TestParseRetryAfter:
    def test_parses_integer_seconds(self):
        assert scrape_jobs._parse_retry_after(_FakeResponse({"Retry-After": "30"})) == 30

    def test_missing_header_returns_none(self):
        assert scrape_jobs._parse_retry_after(_FakeResponse({})) is None

    def test_non_integer_returns_none(self):
        assert scrape_jobs._parse_retry_after(_FakeResponse({"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})) is None

    def test_clamps_to_minimum_one(self):
        assert scrape_jobs._parse_retry_after(_FakeResponse({"Retry-After": "0"})) == 1


# ---------------------------------------------------------------------------
# LinkedIn 429 backoff + breaker (16-Nov runs: 26-42 LinkedIn 429s per run)
# ---------------------------------------------------------------------------

class _StatusResp:
    def __init__(self, status: int, text: str = "ok"):
        self.status_code = status
        self.text = text
        self.headers: dict[str, str] = {}


class TestLinkedin429Backoff:
    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        self.sleeps: list[float] = []
        monkeypatch.setattr(scrape_jobs.time, "sleep", self.sleeps.append)
        monkeypatch.setattr(scrape_jobs, "_polite_delay", lambda url: None)
        monkeypatch.setattr(scrape_jobs, "_linkedin_429_streak", 0)
        monkeypatch.setattr(scrape_jobs, "_linkedin_429_retries", 0)
        monkeypatch.setattr(scrape_jobs, "_linkedin_posting_skipped", 0)
        monkeypatch.setattr(scrape_jobs, "_linkedin_lang_enrich_used", 0)
        scrape_jobs._LINKEDIN_LANG_CACHE.clear()
        monkeypatch.setenv("SCRAPER_LINKEDIN_429_BACKOFF", "20")

    def _serve(self, monkeypatch, statuses: list[int]) -> list[str]:
        calls: list[str] = []
        queue = list(statuses)

        class _Session:
            headers: dict = {}

            def get(self, url, **_):
                calls.append(url)
                return _StatusResp(queue.pop(0))

        monkeypatch.setattr(scrape_jobs.requests, "Session", _Session)
        return calls

    def test_linkedin_429_backs_off_once_and_retries(self, monkeypatch):
        calls = self._serve(monkeypatch, [429, 200])
        assert scrape_jobs.fetch("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/1", retries=1) == "ok"
        assert len(calls) == 2
        assert 20 in self.sleeps
        assert scrape_jobs._linkedin_429_streak == 0

    def test_non_linkedin_429_not_retried(self, monkeypatch):
        calls = self._serve(monkeypatch, [429, 200])
        assert scrape_jobs.fetch("https://www.stepstone.at/jobs/1", retries=1) is None
        assert len(calls) == 1

    def test_breaker_stops_backoff_and_posting_fetches(self, monkeypatch):
        # After N consecutive post-retry 429s: no more backoff waits, and posting
        # fetches are skipped without a request or budget use.
        monkeypatch.setenv("SCRAPER_LINKEDIN_429_BREAKER", "2")
        calls = self._serve(monkeypatch, [429] * 4 + [429])
        url = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"
        assert scrape_jobs.fetch(url.format(1), retries=1) is None
        assert scrape_jobs.fetch(url.format(2), retries=1) is None
        assert scrape_jobs._linkedin_429_streak == 2
        assert scrape_jobs.fetch(url.format(3), retries=1) is None
        assert len(calls) == 5                      # 2x(429+retry) + 1 without retry
        assert self.sleeps.count(20) == 2
        from fetch_engine import FAILED, Report
        monkeypatch.setattr(scrape_jobs, "_run_linkedin_details",
                            lambda ids: [Report("4", "linkedin.com", FAILED, 5, "HTTP 429")])
        assert scrape_jobs._fetch_linkedin_job_language("4") is None
        assert len(calls) == 5                      # skipped: no request
        assert scrape_jobs._linkedin_posting_failed >= 1
        assert scrape_jobs._linkedin_lang_enrich_used == 1

    def test_backoff_retries_capped_per_run(self, monkeypatch):
        # Retries that succeed reset the streak, so the per-run cap is what bounds runtime.
        monkeypatch.setenv("SCRAPER_LINKEDIN_429_RETRY_MAX", "1")
        calls = self._serve(monkeypatch, [429, 200, 429])
        url = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"
        assert scrape_jobs.fetch(url.format(1), retries=1) == "ok"
        assert scrape_jobs.fetch(url.format(2), retries=1) is None
        assert len(calls) == 3
        assert self.sleeps.count(20) == 1


class TestExpiredLinkedinDropped:
    """16-Nov: expired SERP postings (e.g. MOSTLY AI 3844015611) logged 404 but stayed ranked."""

    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs.time, "sleep", lambda s: None)
        monkeypatch.setattr(scrape_jobs, "_polite_delay", lambda url: None)
        monkeypatch.setattr(scrape_jobs, "_linkedin_429_streak", 0)
        monkeypatch.setattr(scrape_jobs, "_LINKEDIN_EXPIRED_IDS", set())

    _serve = TestLinkedin429Backoff._serve

    def test_404_on_slug_url_drops_every_copy(self, monkeypatch):
        self._serve(monkeypatch, [404])
        slug = "https://at.linkedin.com/jobs/view/head-of-software-engineering-at-mostly-ai-3844015611"
        assert scrape_jobs.fetch(slug, retries=1) is None
        rows = [
            {"application_url": slug},
            {"application_url": "https://www.linkedin.com/jobs/view/3844015611/"},
            {"application_url": "https://www.linkedin.com/jobs/view/4489479379/"},
            {"application_url": "https://www.karriere.at/jobs/3844015611"},
        ]
        kept = scrape_jobs._drop_expired_linkedin(rows)
        assert [r["application_url"] for r in kept] == [
            "https://www.linkedin.com/jobs/view/4489479379/",
            "https://www.karriere.at/jobs/3844015611",
        ]

    def test_429_and_non_linkedin_404_do_not_expire(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_LINKEDIN_429_RETRY_MAX", "0")
        self._serve(monkeypatch, [429, 404])
        scrape_jobs.fetch("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/1234567", retries=1)
        scrape_jobs.fetch("https://www.stepstone.at/jobs/view/7654321", retries=1)
        assert scrape_jobs._LINKEDIN_EXPIRED_IDS == set()


class TestTimedOutHostSkipped:
    """13-16 Nov: Stepstone read-timed-out 3x25s per source on blocked runner IPs (~4 min/run)."""

    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs.time, "sleep", lambda s: None)
        monkeypatch.setattr(scrape_jobs, "_polite_delay", lambda url: None)
        monkeypatch.setattr(scrape_jobs, "_TIMED_OUT_HOSTS", set())
        monkeypatch.setattr(scrape_jobs, "_FETCH_BLOCK_CAUSE", {})

    def _serve(self, monkeypatch, outcomes: list) -> list[str]:
        calls: list[str] = []
        queue = list(outcomes)

        class _Session:
            headers: dict = {}

            def get(self, url, **_):
                calls.append(url)
                out = queue.pop(0)
                if isinstance(out, Exception):
                    raise out
                return _StatusResp(out)

        monkeypatch.setattr(scrape_jobs.requests, "Session", _Session)
        return calls

    def test_all_attempts_timed_out_skips_brand_across_tlds(self, monkeypatch):
        calls = self._serve(monkeypatch, [scrape_jobs.requests.ReadTimeout()] * 3)
        assert scrape_jobs.fetch("https://www.stepstone.at/jobs/cto") is None
        assert scrape_jobs.fetch("https://www.stepstone.de/jobs/head-of-engineering") is None
        assert len(calls) == 3                      # .de skipped without a request
        assert scrape_jobs._TIMED_OUT_HOSTS == {"stepstone"}

    def test_partial_timeouts_or_single_attempt_do_not_skip(self, monkeypatch):
        self._serve(monkeypatch, [scrape_jobs.requests.ReadTimeout(), 403, scrape_jobs.requests.ReadTimeout(),
                                  scrape_jobs.requests.ReadTimeout()])
        scrape_jobs.fetch("https://www.stepstone.at/jobs/head-of-engineering", retries=3)
        scrape_jobs.fetch("https://www.karriere.at/jobs/1", retries=1)
        assert scrape_jobs._TIMED_OUT_HOSTS == set()

    def test_timed_out_source_recorded_as_blocked_with_cause(self, monkeypatch):
        self._serve(monkeypatch, [scrape_jobs.requests.ReadTimeout()] * 3)
        url = "https://www.stepstone.at/jobs/cto"
        assert scrape_jobs.fetch(url) is None
        assert scrape_jobs._FETCH_BLOCK_CAUSE == {url: "timeout"}

    def test_brand_skipped_source_recorded_as_blocked(self, monkeypatch):
        self._serve(monkeypatch, [scrape_jobs.requests.ReadTimeout()] * 3)
        scrape_jobs.fetch("https://www.stepstone.at/jobs/cto")
        skipped = "https://www.stepstone.de/jobs/head-of-engineering"
        assert scrape_jobs.fetch(skipped) is None  # skip without a request is asserted by the brand test above
        assert scrape_jobs._FETCH_BLOCK_CAUSE[skipped] == "timeout"

    def test_http_403_after_retries_recorded_as_blocked(self, monkeypatch):
        self._serve(monkeypatch, [403] * 3)
        url = "https://www.stepstone.at/jobs/cto"
        assert scrape_jobs.fetch(url) is None
        assert scrape_jobs._FETCH_BLOCK_CAUSE == {url: "HTTP 403"}
        assert scrape_jobs._TIMED_OUT_HOSTS == set()

    def test_mixed_or_single_failure_not_recorded_as_blocked(self, monkeypatch):
        timeout = scrape_jobs.requests.ReadTimeout
        self._serve(monkeypatch, [timeout(), 403, timeout(), 403, 503, 403, 403, 404])
        scrape_jobs.fetch("https://www.stepstone.at/jobs/a", retries=3)
        scrape_jobs.fetch("https://jobs.example/mixed", retries=3)
        scrape_jobs.fetch("https://www.karriere.at/jobs/1", retries=1)
        scrape_jobs.fetch("https://jobs.example/x", retries=2)
        assert scrape_jobs._FETCH_BLOCK_CAUSE == {}

    def test_successful_fetch_clears_stale_block_cause(self, monkeypatch):
        self._serve(monkeypatch, [403, 403, 403, 200])
        url = "https://jobs.example/feed"
        assert scrape_jobs.fetch(url) is None
        assert url in scrape_jobs._FETCH_BLOCK_CAUSE
        assert scrape_jobs.fetch(url) == "ok"
        assert url not in scrape_jobs._FETCH_BLOCK_CAUSE


_JOBS_CH_CARD = '<article class="job"><h2>Head of Engineering</h2><a href="/en/vacancies/detail/1/">x</a></article>'
_FEED_JOB = json.dumps({"data": [{"title": "CTO", "company_name": "Acme", "location": "Wien",
                                  "url": "https://feed.example/jobs/1"}]})


class TestMainBlockedSources:
    """BAC-27: a blocked source is logged and written to jobs_raw.json with host, cause and N collected."""

    @pytest.fixture
    def offline_main(self, monkeypatch, tmp_path, capsys):
        def run(sources, fallbacks, outcomes, stale=None, strict=False) -> tuple[dict, str]:
            out = tmp_path / "jobs_raw.json"
            monkeypatch.setattr(scrape_jobs, "SOURCES", sources)
            monkeypatch.setattr(scrape_jobs, "SOURCE_URL_FALLBACKS", fallbacks)
            monkeypatch.setattr(scrape_jobs, "RAW_OUT_PATH", str(out))
            monkeypatch.setattr(scrape_jobs.time, "sleep", lambda s: None)
            monkeypatch.setattr(scrape_jobs, "_TIMED_OUT_HOSTS", set())
            monkeypatch.setattr(scrape_jobs, "_FETCH_BLOCK_CAUSE", dict(stale or {}))
            for fn in ("_polite_delay", "_fetch_job_page_language", "_enrich_locations", "_normalize_locations",
                       "load_location_cache", "save_location_cache"):
                monkeypatch.setattr(scrape_jobs, fn, lambda *a, **k: None)
            for key, val in {"SCRAPER_FAIL_ON_FETCH_ERROR": str(strict).lower(), "SCRAPER_SOURCE_BACKFILL": "false",
                             "SCRAPER_SKIP_SEARCH_PROXIES": "false", "SCRAPER_MIN_REAL_PER_SOURCE": "3",
                             "SCRAPER_AVOID_GOOGLE_FALLBACKS": "true"}.items():
                monkeypatch.setenv(key, val)
            queues = {u: list(v) for u, v in outcomes.items()}

            class _Session:
                headers: dict = {}

                def get(self, url, **_):
                    res = queues[url].pop(0)
                    if isinstance(res, Exception):
                        raise res
                    status, text = res if isinstance(res, tuple) else (res, "")
                    return _StatusResp(status, text)

            monkeypatch.setattr(scrape_jobs.requests, "Session", _Session)
            scrape_jobs.main()
            return json.loads(out.read_text(encoding="utf-8")), capsys.readouterr().out
        return run

    def test_blocked_sources_written_to_jobs_raw_and_run_succeeds(self, offline_main):
        sources = [{"name": n, "url": u, "type": "html"} for n, u in [("stepstone_at_cto", "https://www.stepstone.at/jobs/cto"),
                   ("stepstone_at_hoe", "https://www.stepstone.at/jobs/hoe"), ("jobs_ch", "https://jobs.example/cto")]]
        outcomes = {sources[0]["url"]: [scrape_jobs.requests.ReadTimeout()] * 3, sources[2]["url"]: [(200, _JOBS_CH_CARD)]}
        # The fallback is skipped by the breaker too: the record names the first fetched URL (the primary).
        data, log = offline_main(sources, {"stepstone_at_cto": ["https://www.stepstone.de/jobs/cto"]}, outcomes)
        record = {"host": "stepstone.at", "cause": "timeout", "collected_before_block": 0}
        assert data["blocked_sources"] == {"stepstone_at_cto": record, "stepstone_at_hoe": record}
        assert list(data)[:3] == ["date", "stats", "blocked_sources"]
        assert all(isinstance(v, int) for v in data["stats"].values())
        assert "BLOCKED stepstone_at_cto: stepstone.at, timeout, 0 jobs collected before the block" in log
        assert "SKIP stepstone_at_cto" not in log

    def test_blocked_source_keeps_rows_collected_before_block(self, offline_main):
        sources = [{"name": "feed_x", "url": "https://www.feed.example/api", "type": "json_api"}]
        alts = ["https://user:pw@www.feed.example:8443/api2", "https://other.example/api"]  # 2nd must not overwrite
        outcomes = {"https://www.feed.example/api": [(200, _FEED_JOB)], alts[0]: [403, 403], alts[1]: [403, 403]}
        data, log = offline_main(sources, {"feed_x": alts}, outcomes)
        assert data["stats"] == {"feed_x": 1}
        assert [j["title"] for j in data["jobs"]] == ["CTO"]
        assert data["blocked_sources"] == {"feed_x": {"host": "feed.example", "cause": "HTTP 403", "collected_before_block": 1}}
        assert "BLOCKED feed_x: feed.example, HTTP 403, 1 jobs collected before the block" in log

    def test_html_fallback_block_not_reported(self, offline_main):
        sources = [{"name": "jobs_ch", "url": "https://jobs.example/cto", "type": "html"}]
        outcomes = {"https://jobs.example/cto": [(200, _JOBS_CH_CARD)], "https://jobs.example/alt": [403, 403]}
        data, log = offline_main(sources, {"jobs_ch": ["https://jobs.example/alt"]}, outcomes)
        assert data["stats"] == {"jobs_ch": 1}
        assert data["blocked_sources"] == {}
        assert "BLOCKED" not in log

    def test_skipped_fallback_with_stale_cause_not_reported(self, offline_main):
        google = "https://www.google.com/search?q=cto"
        sources = [{"name": "bing_x", "url": "https://www.bing.com/search?q=cto", "type": "search_proxy"}]
        outcomes = {"https://www.bing.com/search?q=cto": [404]}
        data, log = offline_main(sources, {"bing_x": [google]}, outcomes, stale={google: "HTTP 403"})
        assert data["blocked_sources"] == {}
        assert "SKIP bing_x: fetch failed" in log

    def test_no_block_writes_empty_blocked_sources(self, offline_main):
        sources = [{"name": "jobs_ch", "url": "https://jobs.example/cto", "type": "html"}]
        alt = "https://jobs.example/alt"  # primary blocked, fallback recovers: not reported
        outcomes = {"https://jobs.example/cto": [403] * 3, alt: [(200, _JOBS_CH_CARD)] * 2}
        data, _ = offline_main(sources, {"jobs_ch": [alt]}, outcomes)
        assert data["blocked_sources"] == {}  # KeyError if the key is missing

    def test_strict_mode_still_exits_on_blocked_source(self, offline_main, tmp_path):
        sources = [{"name": "stepstone_at_cto", "url": "https://www.stepstone.at/jobs/cto", "type": "html"}]
        with pytest.raises(SystemExit) as exc:
            offline_main(sources, {}, {"https://www.stepstone.at/jobs/cto": [403] * 3}, strict=True)
        assert exc.value.code == 2 and not (tmp_path / "jobs_raw.json").exists()


# ---------------------------------------------------------------------------
# _exponential_backoff_delay
# ---------------------------------------------------------------------------

class TestExponentialBackoffDelay:
    @pytest.mark.parametrize("attempt", [0, 1, 2, 3])
    def test_delay_within_expected_bounds(self, attempt):
        # delay = min(base*2^attempt, max) + jitter in [0, delay]; so result is
        # within [base*2^attempt, 2*base*2^attempt] (before max clamp).
        base = 1.0
        d = scrape_jobs._exponential_backoff_delay(attempt, base=base, max_delay=60.0)
        expected = min(base * (2 ** attempt), 60.0)
        assert expected <= d <= 2 * expected

    def test_respects_max_delay_ceiling(self):
        d = scrape_jobs._exponential_backoff_delay(20, base=1.0, max_delay=5.0)
        # capped delay is 5.0, jitter adds up to 5.0 → never exceeds 10.0
        assert d <= 10.0


# ---------------------------------------------------------------------------
# _source_family (extracted from main() during refactor)
# ---------------------------------------------------------------------------

class TestSourceFamily:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("https://www.karriere.at/jobs/123", "karriere.at"),
            ("https://www.stepstone.de/stellenangebote/1", "stepstone"),
            ("https://at.linkedin.com/jobs/view/1", "linkedin"),
            ("https://de.indeed.com/viewjob?jk=1", "indeed"),
            ("https://www.jobs.ch/en/vacancies/1", "jobs.ch"),
            ("https://www.arbeitnow.com/jobs/1", "arbeitnow"),
        ],
    )
    def test_known_families(self, url, expected):
        assert scrape_jobs._source_family({"application_url": url}) == expected

    def test_falls_back_to_source_url(self):
        assert scrape_jobs._source_family({"source_url": "https://www.karriere.at/x"}) == "karriere.at"

    def test_unknown_host_returns_host(self):
        assert scrape_jobs._source_family({"application_url": "https://acme.io/jobs/1"}) == "acme.io"

    def test_no_url_returns_unknown(self):
        assert scrape_jobs._source_family({}) == "unknown"


# ---------------------------------------------------------------------------
# _dedup_by_source_family (extracted from main() during refactor)
# ---------------------------------------------------------------------------

class TestDedupBySourceFamily:
    def test_collapses_same_title_company_and_family(self):
        jobs = [
            {"title": "CTO", "company": "Acme", "application_url": "https://karriere.at/jobs/1"},
            {"title": "cto", "company": "acme", "application_url": "https://karriere.at/jobs/2"},
        ]
        assert len(scrape_jobs._dedup_by_source_family(jobs)) == 1

    def test_keeps_same_role_across_different_boards(self):
        jobs = [
            {"title": "CTO", "company": "Acme", "application_url": "https://karriere.at/jobs/1"},
            {"title": "CTO", "company": "Acme", "application_url": "https://at.linkedin.com/jobs/view/2"},
        ]
        assert len(scrape_jobs._dedup_by_source_family(jobs)) == 2

    def test_preserves_input_order(self):
        jobs = [
            {"title": "A", "company": "X", "application_url": "https://karriere.at/1"},
            {"title": "B", "company": "Y", "application_url": "https://karriere.at/2"},
        ]
        out = scrape_jobs._dedup_by_source_family(jobs)
        assert [j["title"] for j in out] == ["A", "B"]

    def test_empty_input(self):
        assert scrape_jobs._dedup_by_source_family([]) == []


# ---------------------------------------------------------------------------
# _count_by (extracted from main() during refactor)
# ---------------------------------------------------------------------------

class TestCountBy:
    def test_counts_by_source_name(self):
        jobs = [
            {"source_name": "a"},
            {"source_name": "a"},
            {"source_name": "b"},
        ]
        assert scrape_jobs._count_by(jobs, lambda j: j.get("source_name", "unknown")) == {"a": 2, "b": 1}

    def test_missing_key_uses_default(self):
        jobs = [{}, {"source_name": "a"}]
        assert scrape_jobs._count_by(jobs, lambda j: j.get("source_name", "unknown")) == {"unknown": 1, "a": 1}

    def test_empty_input(self):
        assert scrape_jobs._count_by([], lambda j: "x") == {}


# ---------------------------------------------------------------------------
# _parse_source_content (extracted dispatch; behavior-preserving)
# ---------------------------------------------------------------------------

class TestParseSourceContent:
    def test_rss_dispatches_to_parse_rss(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "parse_rss", lambda c, n: [{"via": "rss"}])
        assert scrape_jobs._parse_source_content("x", "src", "rss") == [{"via": "rss"}]

    def test_json_api_dispatches_to_parse_json_jobs(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "parse_json_jobs", lambda c, n: [{"via": "json"}])
        assert scrape_jobs._parse_source_content("x", "src", "json_api") == [{"via": "json"}]

    def test_linkedin_api_dispatches_to_guest_parser(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "parse_linkedin_guest_api", lambda c, n: [{"via": "li"}])
        assert scrape_jobs._parse_source_content("x", "src", "linkedin_api") == [{"via": "li"}]

    def test_proxy_xml_body_uses_rss(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_looks_like_xml", lambda c: True)
        monkeypatch.setattr(scrape_jobs, "parse_rss", lambda c, n: [{"via": "proxy_rss"}])
        assert scrape_jobs._parse_source_content("<xml/>", "src", "google_proxy") == [{"via": "proxy_rss"}]

    def test_proxy_html_body_uses_google_jobs(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_looks_like_xml", lambda c: False)
        monkeypatch.setattr(scrape_jobs, "parse_google_jobs", lambda c, n: [{"via": "serp"}])
        assert scrape_jobs._parse_source_content("<html/>", "src", "search_proxy") == [{"via": "serp"}]

    def test_html_prefers_jsonld_when_present(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "extract_jsonld_jobs", lambda c: [{"raw": 1}])
        monkeypatch.setattr(scrape_jobs, "normalize_jsonld", lambda j, n: {"via": "jsonld"})
        assert scrape_jobs._parse_source_content("<html/>", "src", "html") == [{"via": "jsonld"}]

    def test_html_falls_back_to_site_parser(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "extract_jsonld_jobs", lambda c: [])
        monkeypatch.setattr(scrape_jobs, "PARSER_MAP", {"karriere_at_cto": lambda c, n: [{"via": "html_parser"}]})
        assert scrape_jobs._parse_source_content("<html/>", "karriere_at_cto", "html") == [{"via": "html_parser"}]

    def test_html_no_jsonld_no_parser_returns_empty(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "extract_jsonld_jobs", lambda c: [])
        monkeypatch.setattr(scrape_jobs, "PARSER_MAP", {})
        assert scrape_jobs._parse_source_content("<html/>", "unknown_src", "html") == []


# ---------------------------------------------------------------------------
# parse_json_jobs — language detection uses the posting body, not just title
# ---------------------------------------------------------------------------

class TestParseJsonJobsLanguage:
    def _feed(self, title, description):
        return json.dumps({"data": [{
            "title": title,
            "company_name": "Wohnio GmbH",
            "location": "Vienna, Austria",
            "url": "https://www.arbeitnow.com/jobs/1",
            "description": description,
            "created_at": "2026-07-09",
        }]})

    def test_english_title_german_body_is_de(self):
        # Regression (issue #43): English-looking title over a German body must
        # be classified 'de', not 'en'.
        feed = self._feed(
            "Head of Software & IoT - GreenTech Scale Up",
            "<p>Deine Aufgaben: Du leitest die Entwicklung unseres Teams und "
            "verantwortest die technische Ausrichtung. Wir freuen uns auf deine "
            "Bewerbung. Sehr gute Deutschkenntnisse erforderlich.</p>",
        )
        jobs = scrape_jobs.parse_json_jobs(feed, "arbeitnow_dach")
        assert len(jobs) == 1
        assert jobs[0]["language_hint"] == "de"

    def test_english_title_english_body_is_en(self):
        feed = self._feed(
            "Head of Software & IoT - GreenTech Scale Up",
            "<p>Your mission: you lead the development of our team and own the "
            "technical direction. We look forward to your application.</p>",
        )
        jobs = scrape_jobs.parse_json_jobs(feed, "arbeitnow_dach")
        assert jobs[0]["language_hint"] == "en"

    def test_missing_description_falls_back_to_title(self):
        feed = json.dumps({"data": [{
            "title": "Geschäftsführer Entwicklung (m/w/d)",
            "company_name": "X",
            "location": "Wien",
            "url": "https://www.arbeitnow.com/jobs/2",
        }]})
        jobs = scrape_jobs.parse_json_jobs(feed, "arbeitnow_dach")
        assert jobs[0]["language_hint"] == "de"


# ---------------------------------------------------------------------------
# parse_karriere_at — card city extraction (replaces hardcoded "Austria")
# ---------------------------------------------------------------------------

class TestParseKarriereAtLocation:
    # SCRAPER_PAGE_LANG_ENRICH is disabled so _market_lang_hint never fetches.
    def test_parse_karriere_at_uses_card_city_when_present(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "false")
        html = """
        <div class="m-jobsListItem">
          <h2>Head of Engineering</h2>
          <span class="company">Acme</span>
          <span class="location">Graz</span>
          <a href="/jobs/123">view</a>
        </div>
        """
        jobs = scrape_jobs.parse_karriere_at(html, "karriere_at_cto")
        assert len(jobs) == 1
        assert jobs[0]["location"] == "Graz"

    def test_parse_karriere_at_falls_back_to_austria_when_no_city(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH", "false")
        html = """
        <div class="m-jobsListItem">
          <h2>Head of Engineering</h2>
          <span class="company">Acme</span>
          <a href="/jobs/123">view</a>
        </div>
        """
        jobs = scrape_jobs.parse_karriere_at(html, "karriere_at_cto")
        assert len(jobs) == 1
        assert jobs[0]["location"] == "Austria"


# ---------------------------------------------------------------------------
# Location enrichment — recover a city/region for country-only rows
# ---------------------------------------------------------------------------

class TestLocationEnrichment:
    def test_location_enrichment_recovers_city_for_country_only_row(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_location", lambda url: "Linz")
        jobs = [
            {"location": "Austria", "application_url": "https://www.karriere.at/jobs/1"},
            {"location": "Graz", "application_url": "https://www.karriere.at/jobs/2"},
        ]
        scrape_jobs._enrich_locations(jobs)
        assert jobs[0]["location"] == "Linz"   # generic row recovered
        assert jobs[1]["location"] == "Graz"   # specific row left untouched

    def test_location_enrichment_respects_per_run_budget(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH_MAX", "1")
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LOCATION_CACHE.clear()
        calls: list[str] = []

        def fake_fetch(url, retries=1):
            calls.append(url)
            return (
                '<script type="application/ld+json">'
                f'{{"@type":"JobPosting","url":"{url}","jobLocation":'
                '{"address":{"addressLocality":"Linz"}}}'
                "</script>"
            )

        monkeypatch.setattr(scrape_jobs, "fetch", fake_fetch)
        first = scrape_jobs._fetch_job_page_location("https://example.test/1")
        second = scrape_jobs._fetch_job_page_location("https://example.test/2")
        assert first == "Linz"
        assert second is None          # budget exhausted after one fetch
        assert calls == ["https://example.test/1"]

    def test_location_enrichment_returns_none_on_fetch_failure(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LOCATION_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "fetch", lambda url, retries=1: None)
        assert scrape_jobs._fetch_job_page_location("https://www.karriere.at/x") is None
        jobs = [{"location": "Austria", "application_url": "https://www.karriere.at/x"}]
        scrape_jobs._enrich_locations(jobs)
        assert jobs[0]["location"] == "Austria"   # unchanged, no exception

    def test_page_location_from_jsonld_job_location(self, monkeypatch):
        related = {"@type": "JobPosting", "url": "https://example.test/jobs/other", "jobLocation": {"address": {"addressLocality": "Berlin"}}}
        posting = {"@type": "JobPosting", "title": "Head of Jobs Platform",
                   "url": "https://example.test/jobs/123", "jobLocation": {
                       "address": {"addressLocality": "Linz", "addressRegion": "Oberösterreich",
                                   "addressCountry": "Österreich"}}}
        def page(postings):
            return f'<script type="application/ld+json">{json.dumps({"@type": "ItemList", "itemListElement": [{"item": p} for p in postings]})}</script>'

        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LOCATION_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "fetch", lambda url, retries=1: page([related, posting]))
        assert scrape_jobs._fetch_job_page_location("https://example.test/jobs/123") == (
            "Linz, Oberösterreich, Österreich"
        )
        scrape_jobs._PAGE_LOCATION_CACHE.clear()
        scrape_jobs._PAGE_HTML_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "fetch", lambda url, retries=1: page([posting, posting]))
        assert scrape_jobs._fetch_job_page_location("https://example.test/jobs/123") is None

    def test_page_suggestion_text_ignored(self, monkeypatch):
        fixture = Path(__file__).parent / "fixtures" / "toptal_location_suggestions.html"
        html = fixture.read_text(encoding="utf-8")
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LOCATION_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "fetch", lambda url, retries=1: html)
        jobs = [{
            "title": "Chief Technology Officer",
            "location": "Austria",
            "application_url": "https://www.toptal.com/careers/cto",
        }]

        scrape_jobs._enrich_locations(jobs)

        assert jobs[0]["location"] == "Austria"
        assert scrape_jobs._fetch_job_page_location(jobs[0]["application_url"]) is None

    def test_search_or_category_page_yields_no_location(self, monkeypatch):
        def unexpected_fetch(url):
            raise AssertionError(f"category result fetched: {url}")

        monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_location", unexpected_fetch)
        jobs = [{
            "title": "Aktuelle Jobs und Stellenangebote in Tirol - Stepstone",
            "location": "Austria",
            "application_url": "https://www.stepstone.at/jobs/in/tirol",
        }]
        scrape_jobs._enrich_locations(jobs)
        assert jobs[0]["location"] == "Austria"

        html = """
        <script type="application/ld+json">
        {"@type":"JobPosting","title":"Aktuelle Jobs und Stellenangebote in Tirol - Stepstone","url":"https://www.stepstone.at/jobs/in/tirol","jobLocation":{"address":{"addressLocality":"Innsbruck","addressCountry":"Austria"}}}</script>
        """
        rows = scrape_jobs.parse_google_jobs(html, "stepstone_at")
        assert len(rows) == 1
        assert rows[0]["location"] == ""

    def test_search_result_title_does_not_set_location(self):
        html = """
        <div class="g"><a href="https://careers.affinidi.com/jobs/123">
          <h3>Affinidi sucht Director of Engineering in Berlin, Berlin, Deutschland</h3>
        </a><div class="VwiC3b">Berlin, Deutschland</div></div>
        """
        rows = scrape_jobs.parse_google_jobs(html, "google_proxy_cto")
        assert len(rows) == 1
        assert rows[0]["location"] == ""

    def test_page_location_adds_no_fetches(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH", "true")
        calls = []

        def fetch_location(url):
            calls.append(url)
            return "Linz, Oberösterreich, Österreich"

        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_location", fetch_location)
        jobs = [
            {"location": "Austria", "application_url": "https://example.test/jobs/1"},
            {"title": "Aktuelle Jobs und Stellenangebote in Tirol - Stepstone", "location": "Austria",
             "application_url": "https://www.stepstone.at/jobs/in/tirol"},
            {"location": "Graz", "application_url": "https://example.test/jobs/2"},
        ]
        scrape_jobs._enrich_locations(jobs)
        assert calls == ["https://example.test/jobs/1"]

    def test_location_read_from_language_step_html(self, monkeypatch):
        url = "https://example.test/jobs/123"
        html = (
            '<html lang="en"><script type="application/ld+json">'
            '{"@type":"JobPosting","url":"https://example.test/jobs/123",'
            '"jobLocation":{"address":{"addressLocality":"Linz","addressRegion":"Oberösterreich",'
            '"addressCountry":"Österreich"}},"description":"Lead the cloud team."}'
            "</script></html>"
        )
        calls = []

        def fake_fetch(requested_url, retries=1):
            calls.append(requested_url)
            return html

        monkeypatch.setattr(scrape_jobs, "fetch", fake_fetch)
        monkeypatch.setattr(scrape_jobs, "_page_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LANG_CACHE.clear()
        scrape_jobs._PAGE_LOCATION_CACHE.clear()

        assert scrape_jobs._fetch_job_page_language(url) == "en"
        assert scrape_jobs._fetch_job_page_location(url) == (
            "Linz, Oberösterreich, Österreich"
        )
        assert calls == [url]
        assert scrape_jobs._location_enrich_used == 0

    def test_no_second_fetch_for_language_step_url(self, monkeypatch):
        url = "https://example.test/jobs/123"
        html = (
            '<html lang="de"><script type="application/ld+json">'
            '{"@type":"JobPosting","url":"https://example.test/jobs/123",'
            '"jobLocation":{"address":{"addressLocality":"Graz"}}}'
            "</script></html>"
        )
        calls = []
        monkeypatch.setattr(scrape_jobs, "fetch", lambda requested_url, retries=1: calls.append(requested_url) or html)
        monkeypatch.setattr(scrape_jobs, "_page_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH_MAX", "1")
        monkeypatch.setenv("SCRAPER_PAGE_LOCATION_ENRICH_MAX", "0")
        scrape_jobs._PAGE_LANG_CACHE.clear()
        scrape_jobs._PAGE_LOCATION_CACHE.clear()

        assert scrape_jobs._fetch_job_page_language(url) == "de"
        assert scrape_jobs._fetch_job_page_location(url) == "Graz"
        assert calls == [url]
        assert scrape_jobs._location_enrich_used == 0

    def test_language_read_from_location_step_html(self, monkeypatch):
        url = "https://example.test/jobs/123"
        html = (
            '<html lang="de"><script type="application/ld+json">'
            '{"@type":"JobPosting","url":"https://example.test/jobs/123",'
            '"jobLocation":{"address":{"addressLocality":"Graz"}}}'
            "</script></html>"
        )
        calls = []
        monkeypatch.setattr(scrape_jobs, "fetch", lambda requested_url, retries=1: calls.append(requested_url) or html)
        monkeypatch.setattr(scrape_jobs, "_page_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH_MAX", "0")
        scrape_jobs._PAGE_LANG_CACHE.clear()
        scrape_jobs._PAGE_LOCATION_CACHE.clear()

        assert scrape_jobs._fetch_job_page_location(url) == "Graz"
        assert scrape_jobs._fetch_job_page_language(url) == "de"
        assert calls == [url]
        assert scrape_jobs._page_lang_enrich_used == 0

    def test_capped_stage_leaves_miss_uncached_for_other_stage(self, monkeypatch):
        url = "https://example.test/jobs/123"
        html = (
            '<html lang="de"><script type="application/ld+json">'
            '{"@type":"JobPosting","url":"https://example.test/jobs/123",'
            '"jobLocation":{"address":{"addressLocality":"Graz"}}}'
            "</script></html>"
        )
        calls = []
        monkeypatch.setattr(scrape_jobs, "fetch", lambda requested_url, retries=1: calls.append(requested_url) or html)
        monkeypatch.setattr(scrape_jobs, "_page_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH_MAX", "0")
        scrape_jobs._PAGE_LANG_CACHE.clear()
        scrape_jobs._PAGE_LOCATION_CACHE.clear()

        assert scrape_jobs._fetch_job_page_language(url) is None
        assert calls == []
        assert url not in scrape_jobs._PAGE_HTML_CACHE
        assert scrape_jobs._fetch_job_page_location(url) == "Graz"
        assert calls == [url]

    def test_failed_shared_page_fetch_is_not_retried(self, monkeypatch):
        url = "https://example.test/jobs/failed"
        calls = []
        monkeypatch.setattr(scrape_jobs, "fetch", lambda requested_url, retries=1: calls.append(requested_url) or "")
        monkeypatch.setattr(scrape_jobs, "_page_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_location_enrich_used", 0)
        scrape_jobs._PAGE_LANG_CACHE.clear()
        scrape_jobs._PAGE_LOCATION_CACHE.clear()

        assert scrape_jobs._fetch_job_page_language(url) is None
        assert scrape_jobs._fetch_job_page_location(url) is None
        assert calls == [url]


class TestOwnTitlePlaces:
    @staticmethod
    def _norm(raw):
        table = {
            "São Paulo, Brasilien": ("São Paulo", "São Paulo", "Brasilien", None),
            "Munich, Sao Paulo": ("München", "Bayern", "Deutschland", (48.1, 11.6)),
        }
        place, region, country, coords = table.get(raw, ("—", "—", "—", None))
        return {"place": place, "region": region, "country": country, "coords": coords,
                "display": f"{place}, {region}, {country}"}

    def _run(self, monkeypatch, row):
        monkeypatch.setattr(scrape_jobs, "normalize_location", self._norm)
        scrape_jobs._normalize_locations([row])
        return row

    def test_own_title_places_extraction(self):
        assert scrape_jobs._own_title_places("VP Engineering – Munich / Sao Paulo / Remote") == "Munich, Sao Paulo"
        assert scrape_jobs._own_title_places("CTO (m/w/d) – Wien") == ""
        assert scrape_jobs._own_title_places("Head of Engineering – Remote / Hybrid") == ""
        assert scrape_jobs._own_title_places("Head of Engineering") == ""
        assert scrape_jobs._own_title_places("CTO – Frankfurt (Oder) / Sao Paulo (m/w/d)") == "Frankfurt (Oder), Sao Paulo"

    def test_own_title_places_override_foreign_header(self, monkeypatch):
        row = self._run(monkeypatch, {
            "title": "VP Engineering – Munich / Sao Paulo / Remote",
            "own_title": "VP Engineering – Munich / Sao Paulo / Remote",
            "location": "São Paulo, Brasilien",
        })
        assert row["display"] == "München, Bayern, Deutschland"
        assert "own_title" not in row

    def test_body_text_places_do_not_set_location(self, monkeypatch):
        row = self._run(monkeypatch, {
            "title": "VP Engineering",
            "own_title": "VP Engineering",
            "location": "São Paulo, Brasilien",
            "body_text": "Offices in Munich / Sao Paulo / Remote",
        })
        assert row["country"] == "Brasilien"

    def test_search_result_title_never_decides_between_places(self, monkeypatch):
        row = self._run(monkeypatch, {
            "title": "FINN sucht VP Engineering – Munich / Sao Paulo / Remote",
            "location": "São Paulo, Brasilien",
            "application_url": "https://example.test/jobs/unfetched",
        })
        assert row["country"] == "Brasilien"

    def test_dach_header_with_own_title_is_unchanged(self, monkeypatch):
        table = {"Wien": ("Wien", "Wien", "Österreich", (48.2, 16.4))}
        monkeypatch.setattr(
            scrape_jobs, "normalize_location",
            lambda raw: ({"place": table[raw][0], "region": table[raw][1], "country": table[raw][2],
                          "coords": table[raw][3], "display": raw} if raw in table else self._norm(raw)),
        )
        row = {"title": "x", "own_title": "VP – Munich / Sao Paulo", "location": "Wien"}
        scrape_jobs._normalize_locations([row])
        assert row["place"] == "Wien"

    def test_row_without_location_or_page_stays_unset(self, monkeypatch):
        row = self._run(monkeypatch, {
            "title": "FINN sucht VP Engineering – Munich / Sao Paulo",
            "location": "",
            "application_url": "https://example.test/jobs/unfetched",
        })
        assert row["country"] == "—"

    @staticmethod
    def _page(title, url="https://example.test/jobs/1"):
        return (
            '<html><head><title>Job</title><script type="application/ld+json">'
            + json.dumps({"@type": "JobPosting", "title": title, "url": url})
            + "</script></head></html>"
        )

    def test_language_stage_fetched_page_own_title_is_used_without_extra_fetch(self, monkeypatch):
        url = "https://example.test/jobs/1"
        calls = []
        monkeypatch.setattr(scrape_jobs, "normalize_location", self._norm)
        monkeypatch.setattr(
            scrape_jobs, "fetch",
            lambda u, retries=1, **_: calls.append(u) or self._page("VP Engineering – Munich / Sao Paulo"),
        )
        monkeypatch.setenv("SCRAPER_PAGE_LANG_ENRICH_MAX", "5")
        scrape_jobs._fetch_job_page_language(url)  # language stage caches the HTML
        row = {"title": "x", "location": "São Paulo, Brasilien", "application_url": url}
        scrape_jobs._enrich_locations([row])  # specific header: no location fetch
        scrape_jobs._normalize_locations([row])
        assert row["display"] == "München, Bayern, Deutschland"
        assert calls == [url]

    def test_unresolvable_or_foreign_alternatives_keep_header(self, monkeypatch):
        url = "https://example.test/jobs/1"
        monkeypatch.setattr(scrape_jobs, "normalize_location", self._norm)
        for alt in ("Nowhere / Elsewhere", "Sao Paulo / Sao Paulo"):
            scrape_jobs._PAGE_HTML_CACHE[url] = self._page(f"VP Engineering – {alt}")
            row = {"title": "x", "location": "São Paulo, Brasilien", "application_url": url}
            scrape_jobs._normalize_locations([row])
            assert row["country"] == "Brasilien"

    def test_linkedin_parser_sets_own_title_without_lang_enrich(self, monkeypatch):
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "false")
        html = _guest_card("777", "VP Engineering – Munich / Sao Paulo")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert jobs[0]["own_title"] == "VP Engineering – Munich / Sao Paulo"


class TestNormalizeLocations:
    _WELS = {
        "place": "Wels", "region": "Oberösterreich", "country": "Österreich",
        "coords": (48.1575, 14.0289), "display": "Wels, Oberösterreich, Österreich",
    }

    def test_scrape_normalizes_messy_location_to_display_and_fields(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "normalize_location", lambda raw: self._WELS)
        rows = [{"location": "Wels,"}]
        scrape_jobs._normalize_locations(rows)
        assert rows[0]["location"] == "Wels, Oberösterreich, Österreich"

    def test_scrape_normalization_attaches_structured_fields(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "normalize_location", lambda raw: self._WELS)
        rows = [{"location": "Wels,"}]
        scrape_jobs._normalize_locations(rows)
        assert rows[0]["place"] == "Wels"
        assert rows[0]["region"] == "Oberösterreich"
        assert rows[0]["country"] == "Österreich"
        assert rows[0]["coords"] == (48.1575, 14.0289)
        assert rows[0]["display"] == "Wels, Oberösterreich, Österreich"

    def test_scrape_normalization_rejects_filter_list_text(self, monkeypatch):
        # Real normalize_location: a >MAX_LOCATION_PARTS filter list is rejected by
        # the cleaner before any geocode (digest #121 role #4).
        monkeypatch.setenv("RANK_GEOCODE", "false")
        filter_list = (
            "Steiermark,Wien,Vorarlberg,Kärnten,Niederösterreich,Burgenland,"
            "Tirol,Salzburg,Österreich,Oberösterreich,"
        )
        rows = [{"location": filter_list}]
        scrape_jobs._normalize_locations(rows)
        assert rows[0]["location"] == "—, —, —"

    def test_scrape_normalization_never_raises_on_bad_location(self, monkeypatch):
        # A missing and a None location must degrade, not crash the scrape.
        monkeypatch.setenv("RANK_GEOCODE", "false")
        rows = [{"title": "X"}, {"location": None}]
        scrape_jobs._normalize_locations(rows)  # must not raise
        assert rows[0]["location"] == "—, —, —"
        assert rows[1]["location"] == "—, —, —"


# ---------------------------------------------------------------------------
# LinkedIn posting body retention (Story 6) — the body already fetched for
# language detection is kept on the row for the ranker's IT-context check.
# ---------------------------------------------------------------------------

def _guest_card(job_id: str, title: str) -> str:
    """One LinkedIn guest search-result card for `parse_linkedin_guest_api`."""
    return (
        f'<li><div data-entity-urn="urn:li:jobPosting:{job_id}"></div>'
        f'<a href="https://www.linkedin.com/jobs/view/{job_id}/?trk=x">link</a>'
        f'<h3 class="base-search-card__title">{title}</h3>'
        f'<h4 class="base-search-card__subtitle">Acme</h4>'
        f'<span class="job-search-card__location">Wien</span></li>'
    )


def _guest_body(text: str) -> str:
    return f'<div class="show-more-less-html__markup">{text}</div>'


def _mock_linkedin_details(monkeypatch, fetch_page):
    from types import SimpleNamespace
    monkeypatch.setattr(scrape_jobs, "_run_linkedin_details", lambda ids: [
        SimpleNamespace(value=fetch_page(
            f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}",
            accept_language="en-US,en;q=0.9")) for job_id in ids])


class TestLinkedinBodyRetention:
    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        scrape_jobs._LINKEDIN_LANG_CACHE.clear()
        scrape_jobs._LINKEDIN_BODY_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "_linkedin_lang_enrich_used", 0)
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")

    def test_linkedin_body_retained_on_row(self, monkeypatch):
        # An English title (no (m/w/d) marker) triggers the bounded guest-body
        # fetch; the row must carry the fetched description text.
        body = "We seek a Head of Engineering to lead our Kubernetes platform team."
        _mock_linkedin_details(monkeypatch, lambda url, **_: _guest_body(body))
        html = _guest_card("12345", "Head of Engineering")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 1
        assert jobs[0]["body_text"] == body

    def test_linkedin_body_fetch_respects_existing_cap(self, monkeypatch):
        # With the enrichment cap at 1, only the first card fetches a body; the
        # second is past the cap and carries an empty body — no extra fetch.
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "1")
        calls: list[str] = []

        def fake_fetch(url, retries=1, **_):
            calls.append(url)
            return _guest_body("Lead the cloud platform team.")

        _mock_linkedin_details(monkeypatch, fake_fetch)
        html = _guest_card("111", "Head of Engineering") + _guest_card("222", "VP Engineering")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 2
        assert len(calls) == 1                      # cap honoured — one fetch only
        assert jobs[0]["body_text"] != ""           # first card retained its body
        assert jobs[1]["body_text"] == ""           # past the cap → no body


class TestLinkedinHeaderLocation:
    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        scrape_jobs._LINKEDIN_LANG_CACHE.clear()
        scrape_jobs._LINKEDIN_BODY_CACHE.clear()
        scrape_jobs._LINKEDIN_LOCATION_CACHE.clear()
        scrape_jobs._LINKEDIN_CRITERIA_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "_linkedin_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_linkedin_classify_used", 0)
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")

    def test_linkedin_header_location_parsed(self):
        fixture = Path(__file__).parent / "fixtures" / "linkedin_guest_location.html"
        assert scrape_jobs._parse_linkedin_header_location(fixture.read_text(encoding="utf-8")) == (
            "Graz, Styria, Austria"
        )
        assert scrape_jobs._parse_linkedin_header_location(
            '<div class="show-more-less-html__markup">Berlin, Germany</div>'
        ) == ""

    def test_header_single_place_overrides_listing(self, monkeypatch):
        fixture = Path(__file__).parent / "fixtures" / "linkedin_guest_location.html"
        page = fixture.read_text(encoding="utf-8")
        _mock_linkedin_details(monkeypatch, lambda url, **_: page)
        jobs = scrape_jobs.parse_linkedin_guest_api(
            _guest_card("12345", "Head of Engineering"), "linkedin_at"
        )
        assert jobs[0]["location"] == "Graz, Styria, Austria"

    @pytest.mark.parametrize("location", [
        "Berlin / São Paulo",
        "Munich, Germany · São Paulo, Brazil",
        "Munich, Germany • São Paulo, Brazil",
        "Berlin & Munich",
        "Berlin ＆ Munich",
    ])
    def test_unparseable_header_keeps_listing_location(self, monkeypatch, location):
        page = (
            '<div class="top-card-layout"><span class="top-card__flavor--bullet">'
            f'{location}</span></div>'
        )
        _mock_linkedin_details(monkeypatch, lambda url, **_: page)
        jobs = scrape_jobs.parse_linkedin_guest_api(
            _guest_card("12345", "Head of Engineering"), "linkedin_at"
        )
        assert jobs[0]["location"] == "Wien"

    def test_linkedin_header_adds_no_fetches(self, monkeypatch):
        fixture = Path(__file__).parent / "fixtures" / "linkedin_guest_location.html"
        page = fixture.read_text(encoding="utf-8")
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH_MAX", "1")
        monkeypatch.setenv("SCRAPER_LINKEDIN_CLASSIFY_MAX", "1")
        calls = []

        def fake_fetch(url, retries=1, **_):
            calls.append(url)
            return page

        _mock_linkedin_details(monkeypatch, fake_fetch)
        cards = (
            _guest_card("11111", "Head of Engineering")
            + _guest_card("33333", "VP Engineering")
            + _guest_card("22222", "Leiter Entwicklung (m/w/d)")
            + _guest_card("44444", "CTO (m/w/d)")
        )
        jobs = scrape_jobs.parse_linkedin_guest_api(cards, "linkedin_at")
        assert [job["location"] for job in jobs] == [
            "Graz, Styria, Austria", "Wien", "Graz, Styria, Austria", "Wien",
        ]
        scrape_jobs.parse_linkedin_guest_api(cards, "linkedin_at")
        assert len(calls) == 2
        assert scrape_jobs._linkedin_lang_enrich_used == 1
        assert scrape_jobs._linkedin_classify_used == 1


# ---------------------------------------------------------------------------
# LinkedIn job-criteria capture (Story 5) — Seniority level and Industries are
# parsed from the same guest fetch and retained as transient row fields.
# ---------------------------------------------------------------------------

def _guest_criteria(seniority: str, industries: str) -> str:
    return (
        '<ul class="description__job-criteria-list">'
        '<li class="description__job-criteria-item">'
        '<h3 class="description__job-criteria-subheader">Seniority level</h3>'
        f'<span class="description__job-criteria-text description__job-criteria-text--criteria">{seniority}</span></li>'
        '<li class="description__job-criteria-item">'
        '<h3 class="description__job-criteria-subheader">Industries</h3>'
        f'<span class="description__job-criteria-text description__job-criteria-text--criteria">{industries}</span></li>'
        '</ul>'
    )


class TestLinkedinCriteriaCapture:
    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        scrape_jobs._LINKEDIN_LANG_CACHE.clear()
        scrape_jobs._LINKEDIN_BODY_CACHE.clear()
        scrape_jobs._LINKEDIN_CRITERIA_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "_linkedin_lang_enrich_used", 0)
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")

    def test_linkedin_criteria_seniority_and_industries_captured(self, monkeypatch):
        # The guest page carries a job-criteria block → the row retains both the
        # body and the parsed seniority/industries from the same fetch.
        page = _guest_body("Lead our cloud platform team.") + _guest_criteria(
            "Mid-Senior level", "Software Development"
        )
        _mock_linkedin_details(monkeypatch, lambda url, **_: page)
        html = _guest_card("12345", "Head of Engineering")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 1
        assert jobs[0]["seniority"] == "Mid-Senior level"
        assert jobs[0]["industries"] == "Software Development"
        assert jobs[0]["body_text"] == "Lead our cloud platform team."

    def test_missing_criteria_block_leaves_fields_empty(self, monkeypatch):
        # A page with no criteria block yields empty seniority/industries and
        # does not raise (parsers-never-raise); the body is still captured.
        _mock_linkedin_details(monkeypatch, lambda url, **_: _guest_body("Own the backend platform."))
        html = _guest_card("67890", "VP Engineering")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 1
        assert jobs[0]["seniority"] == ""
        assert jobs[0]["industries"] == ""
        assert jobs[0]["body_text"] == "Own the backend platform."

    def test_pages_without_criteria_are_counted(self, monkeypatch):
        # Story 10: a fetched page with no parsed criteria is counted, so a markup/label
        # change shows in the scrape log instead of silently emptying industries.
        monkeypatch.setattr(scrape_jobs, "_linkedin_criteria_missing", 0)
        pages = {"111": _guest_body("Cloud.") + _guest_criteria("Director", "Software Development"),
                 "222": _guest_body("Cloud.")}
        _mock_linkedin_details(monkeypatch, lambda url, **_: pages[url.rsplit("/", 1)[-1]])
        html = _guest_card("111", "Head of Engineering") + _guest_card("222", "VP Engineering")
        scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert scrape_jobs._linkedin_criteria_missing == 1

    def test_posting_fetch_requests_english_criteria(self, monkeypatch):
        # Production 15-Nov: the scraper-wide de-AT header made LinkedIn return
        # German labels/values, so no row got criteria. The posting fetch must ask
        # for English, and a German-labelled page must stay unparsed (not mistaken
        # for an English non-IT industry).
        german = (
            '<li class="description__job-criteria-item">'
            '<h3 class="description__job-criteria-subheader">Branchen</h3>'
            '<span class="description__job-criteria-text">IT-Dienstleistungen und IT-Beratung</span></li>'
        )
        english = _guest_criteria("Not Applicable", "IT Services and IT Consulting")

        def fake_fetch(url, retries=1, accept_language=None):
            return _guest_body("Own the platform.") + (
                english if (accept_language or "").startswith("en") else german
            )

        _mock_linkedin_details(monkeypatch, fake_fetch)
        jobs = scrape_jobs.parse_linkedin_guest_api(_guest_card("4242", "VP Engineering"), "linkedin_at")
        assert jobs[0]["industries"] == "IT Services and IT Consulting"
        assert jobs[0]["seniority"] == "Not Applicable"


# ---------------------------------------------------------------------------
# German-titled LinkedIn posting fetch (Story 6) — a (m/w/d)-titled row still
# fetches its body + criteria, under its own bounded budget.
# ---------------------------------------------------------------------------

class TestGermanTitlePostingFetch:
    @pytest.fixture(autouse=True)
    def _reset(self, monkeypatch):
        scrape_jobs._LINKEDIN_LANG_CACHE.clear()
        scrape_jobs._LINKEDIN_BODY_CACHE.clear()
        scrape_jobs._LINKEDIN_CRITERIA_CACHE.clear()
        monkeypatch.setattr(scrape_jobs, "_linkedin_lang_enrich_used", 0)
        monkeypatch.setattr(scrape_jobs, "_linkedin_classify_used", 0)
        monkeypatch.setenv("SCRAPER_LINKEDIN_LANG_ENRICH", "true")

    def test_german_titled_row_fetches_body_and_criteria(self, monkeypatch):
        # A (m/w/d) title no longer skips the fetch: the row now carries the
        # body, seniority and industries, while keeping the German lang marker.
        page = _guest_body("Leite unser Cloud-Plattform-Team.") + _guest_criteria(
            "Mid-Senior level", "IT Services and IT Consulting"
        )
        _mock_linkedin_details(monkeypatch, lambda url, **_: page)
        html = _guest_card("12345", "Leiter Softwareentwicklung (m/w/d)")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 1
        assert jobs[0]["language_hint"] == "de"
        assert jobs[0]["body_text"] == "Leite unser Cloud-Plattform-Team."
        assert jobs[0]["seniority"] == "Mid-Senior level"
        assert jobs[0]["industries"] == "IT Services and IT Consulting"

    def test_german_title_fetch_respects_own_budget(self, monkeypatch):
        # With the classify cap at 1, only the first German card fetches; the
        # second stays title-only, and the language-enrichment budget is untouched.
        monkeypatch.setenv("SCRAPER_LINKEDIN_CLASSIFY_MAX", "1")
        calls: list[str] = []

        def fake_fetch(url, retries=1, **_):
            calls.append(url)
            return _guest_body("Cloud-Plattform.") + _guest_criteria("Director", "Software Development")

        _mock_linkedin_details(monkeypatch, fake_fetch)
        html = (_guest_card("111", "Leiter Entwicklung (m/w/d)")
                + _guest_card("222", "Leiterin Technik (m/w/d)"))
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 2
        assert len(calls) == 1                      # classify cap honoured
        assert jobs[0]["body_text"] != ""           # first fetched
        assert jobs[1]["body_text"] == ""           # past the cap → title-only
        assert scrape_jobs._linkedin_lang_enrich_used == 0  # separate budget untouched

    def test_german_title_fetch_failure_keeps_title_only(self, monkeypatch):
        # A failed fetch leaves the German-titled row title-only (empty body /
        # criteria, lang marker kept) and does not raise.
        _mock_linkedin_details(monkeypatch, lambda url, **_: "")
        html = _guest_card("99999", "Technischer Leiter (m/w/d)")
        jobs = scrape_jobs.parse_linkedin_guest_api(html, "linkedin_at")
        assert len(jobs) == 1
        assert jobs[0]["language_hint"] == "de"
        assert jobs[0]["body_text"] == ""
        assert jobs[0]["seniority"] == ""
        assert jobs[0]["industries"] == ""




# ---------------------------------------------------------------------------
# parse_karriere_at — each row links to its own posting (BAC-24)
# ---------------------------------------------------------------------------

class TestParseKarriereAtPostingLink:
    FIXTURE = Path(__file__).parent / "fixtures" / "karriere_cards.html"

    @pytest.fixture
    def rows(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
        return scrape_jobs.parse_karriere_at(self.FIXTURE.read_text(encoding="utf-8"), "karriere_at_cto")

    def test_parse_karriere_at_prefers_posting_link_over_location_link(self, rows):
        ai = [r for r in rows if r["title"] == "AI Adoption Manager (m/w/d)"]
        assert ai
        assert {r["application_url"] for r in ai} == {"https://www.karriere.at/jobs/10040815"}
        assert all(r["source_url"] == r["application_url"] for r in ai)

    def test_parse_karriere_at_skips_card_without_posting_link(self, rows):
        assert not [r for r in rows if r["title"].startswith("Geschäftsführer")]
        assert all(re.search(r"/jobs/\d+$", r["application_url"]) for r in rows)

    def test_parse_karriere_at_distinct_postings_have_distinct_links(self, rows):
        assert {r["application_url"] for r in rows} == {
            "https://www.karriere.at/jobs/7919825",
            "https://www.karriere.at/jobs/10040815",
        }
        titles_by_link: dict[str, set[str]] = {}
        for r in rows:
            titles_by_link.setdefault(r["application_url"], set()).add(r["title"])
        assert all(len(titles) == 1 for titles in titles_by_link.values())

    def test_parse_karriere_at_keeps_active_card_fields(self, rows):
        cto = [r for r in rows if r["application_url"] == "https://www.karriere.at/jobs/7919825"]
        assert cto
        assert {r["title"] for r in cto} == {"CTO - Chief Technology Officer (w/m/d) / Maschinenbau"}
        assert {r["company"] for r in cto} == {"HILL International GmbH"}
        assert {r["source_name"] for r in cto} == {"karriere_at_cto"}


class TestParseKarriereAtHrefEdgeCases:
    @staticmethod
    def _parse(monkeypatch, card_html: str, seen: list | None = None) -> list[dict]:
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_language", lambda url: None)
        if seen is not None:
            real = scrape_jobs._market_lang_hint
            monkeypatch.setattr(scrape_jobs, "_market_lang_hint",
                                lambda url, *a, **k: seen.append(url) or real(url, *a, **k))
        return scrape_jobs.parse_karriere_at(f'<div class="m-jobsListItem">{card_html}</div>', "karriere_at_cto")

    @pytest.mark.parametrize("href", [
        "/jobs/123",
        "  /jobs/123\n",
        "https://www.karriere.at/jobs/123",
        "HTTPS://WWW.KARRIERE.AT/jobs/123",
        "http://karriere.at/jobs/123",
        "/jobs/123?utm=x#apply",
        "/jobs/123/x)](https://evil.example)",
    ])
    def test_posting_href_is_rebuilt_canonical(self, monkeypatch, href):
        rows = self._parse(monkeypatch, f'<h2>CTO</h2><a href="{href}">x</a>')
        assert [r["application_url"] for r in rows] == ["https://www.karriere.at/jobs/123"]
        assert rows[0]["source_url"] == "https://www.karriere.at/jobs/123"

    @pytest.mark.parametrize("href", [
        "https://evil.example/jobs/123",
        "https://karriere.at.evil.com/jobs/123",
        "/jobs/123abc",
        "/jobs/wien",
        "",
    ])
    def test_non_posting_href_yields_no_row(self, monkeypatch, href):
        assert self._parse(monkeypatch, f'<h2>CTO</h2><a href="{href}">x</a>') == []

    def test_card_without_title_or_links_yields_no_row(self, monkeypatch):
        assert self._parse(monkeypatch, '<a href="/jobs/123">x</a>') == []
        assert self._parse(monkeypatch, "<h2>CTO</h2>") == []

    def test_language_hint_gets_posting_url(self, monkeypatch):
        seen: list[str] = []
        self._parse(monkeypatch, '<h2>CTO</h2><a href="/jobs/wien">Wien</a><a href="/jobs/123">x</a>', seen)
        assert seen == ["https://www.karriere.at/jobs/123"]


class TestScrapeLookupOutage:
    @staticmethod
    def _boom(*_a, **_k):
        raise scrape_jobs.GeocodeUnavailable("nominatim down")

    def test_scrape_exits_3_on_location_outage(self, monkeypatch, capsys):
        monkeypatch.setattr(scrape_jobs, "main", self._boom)
        with pytest.raises(SystemExit) as exc:
            scrape_jobs._cli()
        assert exc.value.code == 3
        assert "GEOCODE_UNAVAILABLE: nominatim down" in capsys.readouterr().err

    def test_other_errors_are_not_mapped_to_exit_3(self, monkeypatch):
        def fail():
            raise RuntimeError("other")

        monkeypatch.setattr(scrape_jobs, "main", fail)
        with pytest.raises(RuntimeError):
            scrape_jobs._cli()

    def test_location_outage_not_swallowed_by_enrichment(self, monkeypatch):
        monkeypatch.setattr(scrape_jobs, "normalize_location", self._boom)
        with pytest.raises(scrape_jobs.GeocodeUnavailable):
            scrape_jobs._normalize_locations([{"location": "Wien"}])
        monkeypatch.setattr(scrape_jobs, "_fetch_job_page_location", self._boom)
        row = {"location": "Österreich", "application_url": "https://example.test/jobs/1"}
        with pytest.raises(scrape_jobs.GeocodeUnavailable):
            scrape_jobs._enrich_locations([row])

    def test_scrape_exit_code_matches_rank(self):
        import rank_jobs

        assert scrape_jobs.EXIT_GEOCODE_UNAVAILABLE == rank_jobs.EXIT_GEOCODE_UNAVAILABLE

    def test_location_cache_saved_when_outage_aborts_normalisation(self, monkeypatch, tmp_path):
        saved = []
        monkeypatch.setattr(scrape_jobs, "SOURCES", [])
        monkeypatch.setattr(scrape_jobs, "RAW_OUT_PATH", str(tmp_path / "jobs_raw.json"))
        monkeypatch.setattr(scrape_jobs, "_enrich_locations", lambda *a, **k: None)
        monkeypatch.setattr(scrape_jobs, "load_location_cache", lambda: None)
        monkeypatch.setattr(scrape_jobs, "save_location_cache", lambda: saved.append(1))

        def boom(_jobs):
            raise scrape_jobs.GeocodeUnavailable("down")

        monkeypatch.setattr(scrape_jobs, "_normalize_locations", boom)
        with pytest.raises(scrape_jobs.GeocodeUnavailable):
            scrape_jobs.main()
        assert saved == [1]
        assert not (tmp_path / "jobs_raw.json").exists()
