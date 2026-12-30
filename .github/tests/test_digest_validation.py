import json

import create_issue
import digest_validation as validation
import pytest

URL = "https://www.jobs.ch/en/vacancies/detail/123/"


@pytest.fixture(autouse=True)
def offline_score(monkeypatch):
    monkeypatch.setattr(validation, "score_job", lambda job: 5.0)
    for name in ("load_location_cache", "save_location_cache", "_load_geocode_cache", "_save_geocode_cache"):
        monkeypatch.setattr(create_issue, name, lambda: None)
    monkeypatch.delenv("OWN_AD_CACHE_DIR", raising=False)


def row():
    return dict(title="Head of Software Engineering", company="Acme", application_url=URL,
                location="—, —, Schweiz", place="—", region="—", country="Schweiz")


def page(extra=""):
    return ('<script type="application/ld+json">{"@type":"JobPosting",'
            f'"url":"{URL}","title":"Head of Software Engineering"{extra}}}</script>')


def test_final_metadata_recovers_bern(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page(
        ',"jobLocation":{"address":{"addressRegion":"Bern","addressCountry":"CH"}}')))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    jobs = validation.validate_digest([row(), row()])
    assert len(jobs) == 1
    assert jobs[0]["location"] == "Bern, Bern, Schweiz"
    assert seen == ["Bern, CH"]


def test_expired_200_never_publishes(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page(',"validThrough":"2000-01-01"')))
    assert validation.validate_digest([row()]) == []


@pytest.mark.parametrize("structured_url", [
    "https://www.linkedin.com/jobs/view/123",
    "https://at.linkedin.com/jobs/view/123?trk=guest",
    "https://de.linkedin.com/jobs/view/software-engineering-123?trk=guest",
    "https://www.linkedin.com/jobs/view/456",
])
def test_linkedin_expiry_applies_only_to_matching_posting_id(monkeypatch, structured_url):
    url = "https://at.linkedin.com/jobs/view/123"
    html = page(',"validThrough":"2000-01-01"').replace(URL, structured_url)
    html += f'<link rel="canonical" href="{url}"><div class="top-card-layout"></div>'
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    jobs = validation.validate_digest([{**row(), "application_url": url}])
    assert len(jobs) == int(structured_url.endswith("/456"))


def test_ambiguous_linkedin_metadata_cannot_bypass_expiry(monkeypatch):
    url = "https://at.linkedin.com/jobs/view/123"
    html = page().replace(URL, url)
    html += page(',"validThrough":"2000-01-01"').replace(URL, "https://www.linkedin.com/jobs/view/123")
    html += f'<link rel="canonical" href="{url}"><div class="top-card-layout"></div>'
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    with pytest.raises(RuntimeError, match="Ambiguous LinkedIn"):
        validation.validate_digest([{**row(), "application_url": url}])


def test_blocked_page_not_certified_as_no_location(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (429, ""))
    with pytest.raises(RuntimeError, match="Cannot verify"):
        validation.validate_digest([row()])


def test_no_location_metadata_does_not_invent_coordinates(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (200, page()))
    job = row()
    job["coords"] = (46.8, 8.2)
    assert validation.validate_digest([job])[0]["coords"] is None


@pytest.mark.parametrize("status", [404, 410])
def test_removed_posting_is_dropped_not_blocked(monkeypatch, status):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (status, ""))
    assert validation.validate_digest([row()]) == []


def test_country_only_clears_unverified_upstream_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressCountry":"CH"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Schweiz", coords=None, display="—, —, Schweiz"))
    job = {**row(), "place": "Bern", "region": "Bern", "display": "Bern, Bern, Schweiz",
           "location": "Bern, Bern, Schweiz", "coords": (46.9, 7.4)}
    result = validation.validate_digest([job])[0]
    assert result["location"] == result["display"] == "—, —, Schweiz"
    assert result["place"] == result["region"] == "—"
    assert result["country"] == "Schweiz"
    assert result["coords"] is None


@pytest.mark.parametrize("url", ["http://www.jobs.ch/job", "https://127.0.0.1/job",
                                "https://169.254.169.254/job", "https://jobs.ch.evil.test/job",
                                "https://user:secret@www.jobs.ch/job"])
def test_final_fetch_rejects_unsafe_url(url):
    with pytest.raises(RuntimeError, match="approved HTTPS"):
        validation.fetch_own_page(url)


def test_unrelated_nonlinkedin_card_is_not_own_evidence(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, '<div class="top-card-layout"><h1>Job</h1></div>'))
    with pytest.raises(RuntimeError, match="identity"):
        validation.validate_digest([row()])


def test_issue_main_formats_only_verified_rows(monkeypatch):
    original = [row(), {**row(), "title": "Expired"}]
    verified = [{**row(), "location": "Bern, Bern, Schweiz", "source_name": "jobs_ch"}]
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": original, "date": "2026-12-23"})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs, unverified=None: verified)
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    rendered = []
    monkeypatch.setattr(create_issue, "format_body", lambda data: rendered.extend(data["jobs"]) or "verified")
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: True)
    with pytest.raises(SystemExit) as exc:
        create_issue.main()
    assert exc.value.code == 0
    assert rendered == verified


def test_final_threshold_failure_cannot_publish(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "10")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row()]})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs, unverified=None: [])
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: pytest.fail("must not publish"))
    with pytest.raises(RuntimeError, match="thresholds"):
        create_issue.main()


@pytest.mark.parametrize("second_source", ["below_cutoff", "filtered_out", "rendered"])
def test_final_thresholds_apply_to_rendered_rows(monkeypatch, second_source):
    rows = [
        {**row(), "application_url": f"https://www.karriere.at/jobs/{i}",
         "source_name": "karriere_vienna", "score": 4.5}
        for i in range(1, 16)
    ]
    other_url = "https://www.jobs.ch/en/search/" if second_source == "filtered_out" else URL
    rows.append({**row(), "application_url": other_url, "source_name": "jobs_ch",
                 "score": 4.0 if second_source == "below_cutoff" else 5.0})
    for key, value in {
        "DIGEST_VERIFY_OWN_ADS": "true",
        "TEST_MIN_RANKED": "15",
        "TEST_MIN_RANKED_SOURCES": "2",
        "TEST_MIN_NON_KARRIERE_RANKED_SOURCES": "1",
        "TEST_MIN_NON_KARRIERE_RANKED_JOBS": "1",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": rows})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs, unverified=None: jobs)
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    published = []
    monkeypatch.setattr(create_issue, "create_issue", lambda title, body, labels: published.append(body) or True)
    if second_source == "rendered":
        with pytest.raises(SystemExit) as exc:
            create_issue.main()
        assert exc.value.code == 0
        top_rows = [line for line in published[0].splitlines() if line.startswith(
            tuple(f"| {i} |" for i in range(1, 16)))]
        assert len(top_rows) == 15
        assert URL in top_rows[0]
    else:
        with pytest.raises(RuntimeError, match="thresholds"):
            create_issue.main()
        assert not published


@pytest.mark.parametrize("extra", [',"validThrough":"bad"', ',"validThrough":42',
                                 ',"validThrough":0', ',"validThrough":""', ',"validThrough":null'])
def test_malformed_own_expiry_cannot_be_certified(monkeypatch, extra):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(extra)))
    with pytest.raises(RuntimeError, match="Unparseable"):
        validation.validate_digest([row()])


def test_no_own_location_clears_stale_populated_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page()))
    job = {**row(), "place": "Bern", "region": "Bern", "coords": (46.9, 7.4)}
    result = validation.validate_digest([job])[0]
    assert result["place"] == result["region"] == "—"
    assert result["coords"] is None


def test_explicit_unresolved_city_cannot_reuse_old_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressLocality":"Zurich","addressCountry":"CH"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Schweiz", coords=None, display="—, —, Schweiz"))
    with pytest.raises(RuntimeError, match="could not be resolved"):
        validation.validate_digest([{**row(), "place": "Bern", "display": "Bern, Bern, Schweiz"}])


def test_labeled_body_workplace_is_own_evidence(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"description":"Standort: Bern"')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place=raw, region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    assert validation.validate_digest([row()])[0]["place"] == "Bern"


@pytest.mark.parametrize(("description", "workplace"), [
    ("<p>This role is based in Bern, Switzerland.</p>", "Bern, Switzerland"),
    ("<p>Join our team. The position is based in St. Pölten, Austria. Apply now.</p>", "St. Pölten, Austria"),
    ("<p>You will be based in Wien, Austria.</p>", "Wien, Austria"),
    ("<p>Der Arbeitsort ist Bern, Schweiz.</p>", "Bern, Schweiz"),
    ("<p>Our headquarters is based in Bern. The role serves clients in Zurich.</p>", None),
    ("<p>Our office is based in Bern. This role is not based in Zurich.</p>", None),
    ("<p>A different role is based in Bern. Visit the client office in Zurich.</p>", None),
])
def test_body_workplace_requires_explicit_own_role_statement(monkeypatch, description, workplace):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (
        200, page(',"description":' + json.dumps(description))))
    seen = []

    def normalize(raw):
        seen.append(raw)
        place, country_name = raw.split(", ")
        country = {"Switzerland": "Schweiz", "Austria": "Österreich", "Schweiz": "Schweiz"}[country_name]
        return dict(place=place, region="Region", country=country, coords=None,
                    display=f"{place}, Region, {country}")

    monkeypatch.setattr(validation, "normalize_location", normalize)
    result = validation.validate_digest([row()])[0]
    assert seen == ([workplace] if workplace else [])
    assert result["place"] == (workplace.split(", ")[0] if workplace else "—")


def test_unresolved_body_workplace_cannot_publish_as_unknown(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"description":"This job is located in Exampleville, Switzerland."')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Schweiz", coords=None, display="—, —, Schweiz"))
    with pytest.raises(RuntimeError, match="could not be resolved"):
        validation.validate_digest([row()])


@pytest.mark.parametrize("label", ["European Union", "Europäische Union", "EU"])
def test_eu_wide_label_does_not_establish_a_dach_workplace(monkeypatch, label):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (
        200, page(',"description":' + json.dumps(f"Location: {label}"))))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: pytest.fail(f"Geocoded {raw}"))
    assert validation.validate_digest([{**row(), "place": "Bern"}]) == []


def test_eu_wide_label_does_not_hide_verified_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressLocality":"Bern","addressCountry":"CH"}},'
        '"description":"Location: European Union"')))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    assert validation.validate_digest([row()])[0]["place"] == "Bern"
    assert seen == ["Bern, CH"]


def test_country_metadata_cannot_hide_labeled_body_city(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressCountry":"CH"}},"description":"Standort: Bern"')))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    assert validation.validate_digest([row()])[0]["place"] == "Bern"
    assert seen == ["Bern"]


def test_country_linkedin_header_cannot_hide_structured_city(monkeypatch):
    url = "https://at.linkedin.com/jobs/view/123"
    html = page(',"jobLocation":{"address":{"addressLocality":"Bern","addressCountry":"CH"}}').replace(
        URL, "https://www.linkedin.com/jobs/view/123?trk=guest")
    html += (f'<link rel="canonical" href="{url}"><div class="top-card-layout__card">'
             '<span class="topcard__flavor--bullet">Switzerland</span></div>')
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    assert validation.validate_digest([{**row(), "application_url": url}])[0]["place"] == "Bern"
    assert seen == ["Bern, CH"]


def test_country_only_own_evidence_is_legitimate_unknown(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressCountry":"CH"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Schweiz", coords=None, display="—, —, Schweiz"))
    assert validation.validate_digest([row()])[0]["coords"] is None


def test_arbeitnow_location_is_scoped_to_own_card_not_navigation(monkeypatch):
    url = "https://www.arbeitnow.com/jobs/companies/rubrik/gtm-tech-lead-ai-munich-256699"
    html = (f'<link rel="canonical" href="{url}"><nav><a href="/jobs/locations/aachen">Aachen</a></nav>'
            f'<li data-slug="own"><h1 itemprop="title"><a itemprop="url" href="{url}">Head of Software Engineering</a></h1>'
            '<p><span class="text-gray-600">Munich</span></p></li><div itemprop="description">Software</div>')
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    seen = []
    monkeypatch.setattr(validation, "normalize_location", lambda raw: seen.append(raw) or dict(
        place="München", region="Bayern", country="Deutschland", coords=(48.1, 11.6), display="München, Bayern, Deutschland"))
    assert validation.validate_digest([{**row(), "application_url": url}])[0]["place"] == "München"
    assert seen == ["Munich"]


def test_final_source_coverage_cannot_be_counted_from_missing_source(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row()]})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs, unverified=None: jobs)
    with pytest.raises(RuntimeError, match="thresholds"):
        create_issue.main()


def test_verified_fetch_never_follows_redirects(monkeypatch):
    calls = []
    monkeypatch.setattr(validation, "_polite_delay", lambda url: None)
    monkeypatch.setattr(validation.requests, "get", lambda *a, **k: calls.append(k) or type(
        "Response", (), {"status_code": 302, "text": ""})())
    assert validation.fetch_own_page(URL) == (302, "")
    assert calls[0]["allow_redirects"] is False
    assert calls[0]["verify"] is not False


def test_timeout_is_explicit_and_does_not_leak_query_credentials(monkeypatch):
    monkeypatch.setattr(validation, "_polite_delay", lambda url: None)
    def timeout(*args, **kwargs):
        raise validation.requests.Timeout("secret from query")
    monkeypatch.setattr(validation.requests, "get", timeout)
    with pytest.raises(RuntimeError, match="request failed") as error:
        validation.fetch_own_page(URL + "?token=secret")
    assert "secret" not in str(error.value)


def test_nonkarriere_threshold_applies_to_verified_rows(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [{**row(), "source_name": "karriere_vienna"}]})
    monkeypatch.setattr(create_issue, "validate_digest", lambda jobs, unverified=None: jobs)
    with pytest.raises(RuntimeError, match="thresholds"):
        create_issue.main()


@pytest.mark.parametrize("region,expected", [("—", 0), ("Südtirol", 1)])
def test_own_geography_change_reapplies_dach_south_tyrol_gate(monkeypatch, region, expected):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressCountry":"Italy"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region=region, country="Italien", coords=None, display=f"—, {region}, Italien"))
    jobs = validation.validate_digest([{**row(), "place": "Bern", "region": "Bern"}])
    assert len(jobs) == expected


@pytest.mark.parametrize("locale", ["it", "in", "uk"])
def test_south_tyrol_linkedin_host_has_same_canonical_identity(monkeypatch, locale):
    url = f"https://{locale}.linkedin.com/jobs/view/123"
    canonical = "https://www.linkedin.com/jobs/view/123"
    html = page(',"jobLocation":{"address":{"addressRegion":"Südtirol","addressCountry":"Italy"}}')
    html = html.replace(f'"url":"{URL}",', "")
    html += f'<link rel="canonical" href="{canonical}"><div class="top-card-layout"><h1>Head of Software Engineering</h1></div>'
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="Südtirol", country="Italien", coords=None, display="—, Südtirol, Italien"))
    job = {**row(), "application_url": url}
    assert validation.posting_identity(job) == "linkedin:123"
    assert validation.validate_digest([job])[0]["region"] == "Südtirol"


@pytest.mark.parametrize("fails", [False, True])
def test_publication_reuses_and_persists_caches_even_on_failure(monkeypatch, fails):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [{**row(), "source_name": "jobs_ch"}]})
    calls = []
    for name in ("load_location_cache", "_load_geocode_cache", "save_location_cache", "_save_geocode_cache"):
        monkeypatch.setattr(create_issue, name, lambda name=name: calls.append(name))
    def verify(jobs, unverified=None):
        calls.append("verify")
        if fails:
            raise RuntimeError("Own-ad blocked")
        return jobs
    monkeypatch.setattr(create_issue, "validate_digest", verify)
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    monkeypatch.setattr(create_issue, "format_body", lambda data: "verified")
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: True)
    with pytest.raises(RuntimeError if fails else SystemExit):
        create_issue.main()
    assert calls == ["load_location_cache", "_load_geocode_cache", "verify",
                     "save_location_cache", "_save_geocode_cache"]


def test_fresh_scraped_guest_page_avoids_final_network(monkeypatch, tmp_path):
    monkeypatch.setenv("OWN_AD_CACHE_DIR", str(tmp_path))
    validation.save_own_page("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/123", "own")
    monkeypatch.setattr(validation.requests, "get", lambda *a, **k: pytest.fail("must reuse fresh own evidence"))
    assert validation.fetch_own_page("https://at.linkedin.com/jobs/view/123") == (200, "own")


@pytest.mark.parametrize("final_status", [200, 429])
def test_rate_limited_guest_fetch_has_only_one_bounded_retry(monkeypatch, final_status):
    calls, waits = [], []
    monkeypatch.setattr(validation, "_polite_delay", lambda url: None)
    monkeypatch.setattr(validation.time, "sleep", waits.append)
    def get(url, **kwargs):
        calls.append(url)
        return type("Response", (), {"status_code": 429 if len(calls) == 1 else final_status,
                                     "text": "own" if len(calls) == 2 and final_status == 200 else "",
                                     "headers": {"Retry-After": "120"}})()
    monkeypatch.setattr(validation.requests, "get", get)
    assert validation.fetch_own_page("https://at.linkedin.com/jobs/view/123")[0] == final_status
    assert calls == ["https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/123"] * 2
    assert waits == [60]


@pytest.mark.parametrize("link_id", ["123", "456"])
def test_guest_own_title_link_proves_identity_without_canonical(monkeypatch, link_id):
    url = "https://at.linkedin.com/jobs/view/123"
    html = ('<section class="top-card-layout__card"><a class="topcard__link" '
            f'href="https://www.linkedin.com/jobs/view/{link_id}?trk=title">'
            '<h2>Head of Software Engineering</h2></a>'
            '<span class="topcard__flavor--bullet">Bern, Switzerland</span></section>')
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="Bern", region="Bern", country="Schweiz", coords=(46.9, 7.4), display="Bern, Bern, Schweiz"))
    if link_id == "123":
        assert validation.validate_digest([{**row(), "application_url": url}])[0]["place"] == "Bern"
    else:
        with pytest.raises(RuntimeError, match="identity"):
            validation.validate_digest([{**row(), "application_url": url}])


def test_issue_cannot_resurrect_closed_duplicate_before_verification(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "false")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row(), {**row(), "availability": "closed"}]})
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    titles = []
    monkeypatch.setattr(create_issue, "create_issue", lambda title, *a: titles.append(title) or True)
    with pytest.raises(SystemExit):
        create_issue.main()
    assert "No Listings Retrieved" in titles[0]


def test_rank_cannot_resurrect_closed_duplicate(monkeypatch, tmp_path):
    import json

    import rank_jobs
    source, output = tmp_path / "input.json", tmp_path / "output.json"
    source.write_text(json.dumps({"jobs": [row(), {**row(), "availability": "closed"}]}))
    monkeypatch.setattr(rank_jobs, "_input_path", lambda: str(source))
    monkeypatch.setattr(rank_jobs, "_OUTPUT_PATH", str(output))
    for name in ("load_location_cache", "save_location_cache", "_load_geocode_cache", "_save_geocode_cache"):
        monkeypatch.setattr(rank_jobs, name, lambda: None)
    rank_jobs.main()
    assert json.loads(output.read_text())["jobs"] == []


def test_unresolved_header_cannot_hide_resolvable_structured_city(monkeypatch):
    url = "https://at.linkedin.com/jobs/view/123"
    html = page(',"jobLocation":{"address":{"addressLocality":"Linz","addressCountry":"AT"}}').replace(URL, url)
    html += (f'<link rel="canonical" href="{url}"><div class="top-card-layout__card">'
             '<span class="topcard__flavor--bullet">Linz-Wels-Steyr Area</span></div>')
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    def normalize(raw):
        if raw == "Linz, AT":
            return dict(place="Linz", region="Oberösterreich", country="Österreich",
                        coords=(48.3, 14.3), display="Linz, Oberösterreich, Österreich")
        return dict(place="—", region="—", country="—", coords=None, display="—, —, —")
    monkeypatch.setattr(validation, "normalize_location", normalize)
    assert validation.validate_digest([{**row(), "application_url": url}])[0]["place"] == "Linz"


def test_verified_foreign_city_is_excluded_not_unresolved_dach_error(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressLocality":"London","addressCountry":"UK"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="Vereinigtes Königreich", coords=None,
        display="—, —, Vereinigtes Königreich"))
    assert validation.validate_digest([row()]) == []


@pytest.mark.parametrize("identifier,canonical", [("7914935", "7914935"), ("123", "7914935"),
                                               ("7914935", "123")])
def test_karriere_own_identifier_requires_matching_canonical(monkeypatch, identifier, canonical):
    url = "https://www.karriere.at/jobs/7914935"
    html = (f'<link rel="canonical" href="https://www.karriere.at/jobs/{canonical}">'
            '<script type="application/ld+json">{"@type":"JobPosting","title":"Head of Software Engineering",'
            f'"identifier":{{"name":"karriere.at","value":"{identifier}"}}}}</script>')
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, html))
    if identifier == canonical == "7914935":
        assert len(validation.validate_digest([{**row(), "application_url": url}])) == 1
    else:
        with pytest.raises(RuntimeError, match="identity"):
            validation.validate_digest([{**row(), "application_url": url}])


def test_throttled_row_is_left_out_and_recorded_when_collecting(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (429, ""))
    unverified = []
    assert validation.validate_digest([row()], unverified) == []
    assert unverified == [{"title": "Head of Software Engineering", "company": "Acme", "url": URL,
                           "reason": "Cannot verify final own-ad evidence (HTTP 429)"}]


def test_request_failure_is_recorded_when_collecting(monkeypatch):
    def boom(url):
        raise validation.EvidenceUnavailable("Cannot verify final own-ad evidence on x: request failed")

    monkeypatch.setattr(validation, "fetch_own_page", boom)
    unverified = []
    assert validation.validate_digest([row()], unverified) == []
    assert "request failed" in unverified[0]["reason"]


def test_client_error_is_recorded_not_published_when_collecting(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a, **k: (403, ""))
    unverified = []
    assert validation.validate_digest([row()], unverified) == []
    assert "HTTP 403" in unverified[0]["reason"]


def test_warning_lists_unverified_postings_and_rest_is_published(monkeypatch):
    kept = {**row(), "title": "Kept CTO", "source_name": "jobs_ch", "score": 4.0}
    lost = {"title": "Lost | CTO", "company": "Beta", "url": "https://x.example/1",
            "reason": "Cannot verify final own-ad evidence (HTTP 429)"}

    def fake_validate(jobs, unverified=None):
        unverified.append(lost)
        return [kept]

    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "1")
    monkeypatch.setenv("TEST_MIN_RANKED_SOURCES", "1")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row()], "date": "2026-12-30"})
    monkeypatch.setattr(create_issue, "validate_digest", fake_validate)
    monkeypatch.setattr(create_issue, "ensure_label", lambda *a: True)
    published = []
    monkeypatch.setattr(create_issue, "create_issue", lambda title, body, labels: published.append(body) or True)
    with pytest.raises(SystemExit) as exc:
        create_issue.main()
    assert exc.value.code == 0
    body = published[0]
    assert "Temporary workaround — warning: 1 shortlisted posting(s) could not be verified" in body
    assert "Lost \\| CTO" in body and "HTTP 429" in body
    assert "Kept CTO" in body


def test_threshold_failure_mentions_unverified_count(monkeypatch):
    monkeypatch.setenv("DIGEST_VERIFY_OWN_ADS", "true")
    monkeypatch.setenv("TEST_MIN_RANKED", "10")
    monkeypatch.setattr(create_issue, "load_data", lambda: {"jobs": [row()]})

    def fake_validate(jobs, unverified=None):
        unverified.append({"title": "t", "url": "u", "reason": "r"})
        return []

    monkeypatch.setattr(create_issue, "validate_digest", fake_validate)
    monkeypatch.setattr(create_issue, "create_issue", lambda *a: pytest.fail("must not publish"))
    with pytest.raises(RuntimeError, match="1 posting.*could not be verified"):
        create_issue.main()


def test_warning_neutralises_markdown_in_scraped_values():
    lines = create_issue._unverified_lines([{
        "title": "Evil\n# Heading](http://x) [t", "company": "A*B", "url": "https://x.example/a b)",
        "reason": "r"}])
    text = "\n".join(lines)
    assert "\n# Heading" not in text
    assert all(line.startswith(">") or not line for line in lines)
    assert "\\]\\(http://x\\)" in text
    assert "(https://x.example/a%20b%29)" in text


def _unresolved_setup(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page(
        ',"jobLocation":{"address":{"addressLocality":"Trentino-Alto Adige","addressCountry":"IT"}}')))
    monkeypatch.setattr(validation, "normalize_location", lambda raw: dict(
        place="—", region="—", country="—", coords=None, display="—, —, —"))


def test_unresolved_location_is_recorded_and_other_rows_survive(monkeypatch):
    _unresolved_setup(monkeypatch)
    unverified = []
    assert validation.validate_digest([{**row(), "place": "Bozen", "display": "Bozen"}], unverified) == []
    assert len(unverified) == 1 and "could not be resolved" in unverified[0]["reason"]
    assert unverified[0]["url"] == URL


def test_unresolved_location_still_aborts_without_collector(monkeypatch):
    _unresolved_setup(monkeypatch)
    with pytest.raises(RuntimeError, match="could not be resolved"):
        validation.validate_digest([row()])


def test_geocoder_outage_is_never_downgraded_to_a_warning(monkeypatch):
    monkeypatch.setattr(validation, "fetch_own_page", lambda *a: (200, page()))

    def outage(job):
        raise validation.GeocodeUnavailable("nominatim down")

    monkeypatch.setattr(validation, "score_job", outage)
    with pytest.raises(validation.GeocodeUnavailable):
        validation.validate_digest([row()], [])


def test_one_unverifiable_row_does_not_block_the_next(monkeypatch):
    pages = {URL: (429, ""), URL + "ok": (200, page())}
    monkeypatch.setattr(validation, "fetch_own_page", lambda u: pages[u])
    ok = {**row(), "application_url": URL + "ok", "title": "Other CTO"}
    ok_page = page().replace(URL, URL + "ok")
    pages[URL + "ok"] = (200, ok_page)
    unverified = []
    out = validation.validate_digest([row(), ok], unverified)
    assert [j["title"] for j in out] == ["Other CTO"] and len(unverified) == 1
