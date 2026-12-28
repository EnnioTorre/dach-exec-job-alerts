import pytest
from job_identity import deduplicate_jobs, posting_identity


def test_journi_duplicates_keep_verified_metadata():
    url = "https://at.linkedin.com/jobs/view/cto-at-journi-4501388190"
    poor = dict(application_url=url, title="CTO bei Journi | LinkedIn", company="")
    rich = dict(application_url=url, title="CTO", company="Journi", place="Wien", body_text="Software")
    assert deduplicate_jobs([poor, rich]) == [rich]
    assert deduplicate_jobs([rich, poor]) == [rich]


def test_same_title_different_posting_ids_survive():
    jobs = [dict(title="CTO", company="Acme", application_url=f"https://linkedin.com/jobs/view/{i}")
            for i in (123, 456)]
    assert len(deduplicate_jobs(jobs)) == 2


@pytest.mark.parametrize("url", [
    "https://www.linkedin.com/jobs/view/4501388190/",
    "https://de.linkedin.com/jobs/view/cto-at-journi-4501388190?trk=x",
    "https://in.linkedin.com/jobs/view/cto-at-journi-4501388190",
    "https://uk.linkedin.com/jobs/view/4501388190",
])
def test_linkedin_identity_ignores_locale_slug_tracking(url):
    assert posting_identity(dict(application_url=url)) == "linkedin:4501388190"


def test_other_provider_semantic_queries_are_distinct():
    assert posting_identity(dict(application_url="https://example.test/job?id=1")) != posting_identity(
        dict(application_url="https://example.test/job?id=2"))
    assert posting_identity(dict(application_url="https://linkedin.com.evil.test/jobs/view/123")) != "linkedin:123"


@pytest.mark.parametrize("reverse", [False, True])
def test_closed_evidence_survives_richer_search_duplicate(reverse):
    active = dict(title="CTO", company="Acme", place="Wien",
                  application_url="https://at.linkedin.com/jobs/view/123")
    closed = dict(title="CTO search", availability="closed",
                  application_url="https://www.linkedin.com/jobs/view/123")
    rows = [active, closed]
    assert deduplicate_jobs(rows[::-1] if reverse else rows) == [closed]


def test_identity_rejects_credentials_without_revealing_them():
    with pytest.raises(ValueError, match="must not contain credentials") as error:
        posting_identity(dict(application_url="https://user:secret@www.jobs.ch/job"))
    assert "secret" not in str(error.value)


def test_unrecognized_linkedin_host_is_not_trusted_as_provider_identity():
    assert posting_identity(dict(application_url="https://untrusted.linkedin.com/jobs/view/123")) != "linkedin:123"
