"""Own-posting availability evidence; unknown is never classified as expired."""

from datetime import UTC, date, datetime


def expired(job: dict, now: datetime | None = None) -> bool:
    if job.get("availability") in {"expired", "closed"}:
        return True
    value = job.get("valid_through") or job.get("validThrough")
    if not value:
        return False
    now = now or datetime.now(UTC)
    try:
        if len(value) == 10:
            return date.fromisoformat(value) < now.date()
        end = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if end.tzinfo is None:
            end = end.replace(tzinfo=UTC)
        return end < now
    except (ValueError, TypeError):
        print(f"Unparseable own-posting expiry: {value!r}")
        return False
