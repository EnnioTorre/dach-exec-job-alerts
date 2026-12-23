from datetime import datetime, timezone

import pytest
from job_expiry import expired


@pytest.mark.parametrize("value,expected", [
    ("2026-12-22", True), ("2026-12-23", False), ("2026-12-24", False),
    ("2026-12-23T00:00:00Z", True), ("2026-12-23T15:00:00+02:00", False),
    ("", False), ("bad", False),
])
def test_expiry_clock(value, expected):
    assert expired(dict(valid_through=value), datetime(2026, 12, 23, 10, tzinfo=timezone.utc)) == expected


def test_closed_posting_excluded_without_date():
    assert expired(dict(availability="closed"))
    assert not expired(dict(availability="unverified"))
