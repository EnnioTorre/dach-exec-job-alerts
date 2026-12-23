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
])
def test_linkedin_identity_ignores_locale_slug_tracking(url):
    assert posting_identity(dict(application_url=url)) == "linkedin:4501388190"


def test_other_provider_semantic_queries_are_distinct():
    assert posting_identity(dict(application_url="https://example.test/job?id=1")) != posting_identity(
        dict(application_url="https://example.test/job?id=2"))
    assert posting_identity(dict(application_url="https://linkedin.com.evil.test/jobs/view/123")) != "linkedin:123"
