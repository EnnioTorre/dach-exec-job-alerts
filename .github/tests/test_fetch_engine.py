import fetch_engine as fe
import pytest


class FakeTime:
    now = 0.0

    def __init__(self):
        self.sleeps = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def engine(self, **kwargs):
        return fe.FetchEngine(clock=lambda: self.now, sleep=self.sleep, **kwargs)


def test_interleaving_domain_cooldown_and_registry_order():
    t, calls = FakeTime(), []
    def fetch():
        calls.append(("li", t.now))
        return fe.Result(fe.TRANSIENT if len(calls) == 1 else fe.DONE, "page", "HTTP 429")
    def other():
        calls.append(("xing", t.now))
        return fe.Result(fe.DONE)
    reports = t.engine().run([fe.Unit("li1", "li", fetch), fe.Unit("li2", "li", fetch),
                             fe.Unit("xing", "xing", other)])
    assert calls == [("li", 0), ("xing", 0), ("li", 30), ("li", 30)]
    assert [r.name for r in reports] == ["li1", "li2", "xing"]
    assert reports[0].attempts == 2 and reports[0].value == "page"
    assert all(r.status == fe.DONE for r in reports)


@pytest.mark.parametrize("raises", [False, True])
def test_five_attempts_report_failures_without_empty_jobs(raises):
    t = FakeTime()
    def fetch():
        if raises:
            raise OSError("unavailable")
        return fe.Result(fe.TRANSIENT, reason="HTTP 429")
    reports = t.engine().run([fe.Unit("bad", "li", fetch),
                             fe.Unit("ok", "other", lambda: fe.Result(fe.DONE, "page"))])
    assert reports[0].attempts == 5 and reports[0].status == fe.FAILED
    assert reports[0].value is None and reports[1].value == "page"
    assert ("OSError: unavailable" if raises else "HTTP 429") in fe.format_failures(reports)
    assert t.sleeps == [30, 60, 120, 180]


@pytest.mark.parametrize("status", [fe.PERMANENT, fe.FAILED, "invalid"])
def test_terminal_or_invalid_results_are_not_retried(status):
    t = FakeTime()
    unit = fe.Unit("p", "d", lambda: fe.Result(status, {"title": "unverified job"}, "HTTP 404"))
    if status == "invalid":
        with pytest.raises(ValueError, match="Invalid fetch result"):
            t.engine().run([unit])
    else:
        (report,) = t.engine().run([unit])
        assert report.status == status and report.attempts == 1 and t.sleeps == []
        assert report.value is None and report.reason == "HTTP 404"


def test_budget_stops_wait_at_deadline_and_fails_pending_units():
    t = FakeTime()
    unit = fe.Unit("li", "li", lambda: fe.Result(fe.TRANSIENT, reason="HTTP 429"))
    reports = t.engine(budget_s=20).run([unit, fe.Unit("pending", "li", unit.step)])
    assert t.now == 20 and [r.attempts for r in reports] == [1, 0]
    assert all(r.status == fe.FAILED and "time budget of 20s exhausted" in r.reason for r in reports)
    assert "HTTP 429" in reports[0].reason and "not started" in reports[1].reason


@pytest.mark.parametrize("kwargs", [{"max_attempts": 0}, {"max_attempts": 6},
                                    {"backoff": ()}, {"budget_s": float("nan")}])
def test_invalid_configuration_is_explicit(kwargs):
    with pytest.raises(ValueError):
        FakeTime().engine(**kwargs)


def test_exhaustion_still_cools_other_units_on_same_domain():
    t = FakeTime()
    units = [fe.Unit("bad", "li", lambda: fe.Result(fe.TRANSIENT, reason="429")),
             fe.Unit("next", "li", lambda: fe.Result(fe.DONE, t.now))]
    reports = t.engine(max_attempts=1).run(units)
    assert reports[1].value == 30 and reports[0].attempts == 1
