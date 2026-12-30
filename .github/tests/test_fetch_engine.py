import fetch_engine as fe


class FakeTime:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


def engine(t, **kw):
    return fe.FetchEngine(clock=t.clock, sleep=t.sleep, **kw)


def scripted(results, log=None, name=""):
    seq = iter(results)

    def step():
        if log is not None:
            log.append(name)
        return next(seq)

    return step


def test_other_domain_runs_during_cooldown_without_blocking():
    t = FakeTime()
    log = []
    units = [
        fe.Unit("li", "linkedin", scripted(
            [fe.Result(fe.TRANSIENT, reason="HTTP 429"), fe.Result(fe.DONE, "ok")], log, "li")),
        fe.Unit("xing", "xing", scripted([fe.Result(fe.DONE, "x")], log, "xing")),
    ]
    reports = engine(t).run(units)
    assert log == ["li", "xing", "li"]
    assert t.sleeps == [30]
    assert [r.status for r in reports] == [fe.DONE, fe.DONE]
    assert reports[0].attempts == 2


def test_source_fails_after_five_attempts_with_last_reason():
    t = FakeTime()
    calls = []
    unit = fe.Unit("li", "linkedin", scripted(
        [fe.Result(fe.TRANSIENT, reason=f"HTTP 429 #{n}") for n in range(9)], calls, "li"))
    (rep,) = engine(t).run([unit])
    assert len(calls) == 5
    assert rep.status == fe.FAILED and rep.attempts == 5
    assert rep.reason == "HTTP 429 #4"
    assert t.sleeps == [30, 60, 120, 180]
    assert "li (linkedin): failed after 5 attempt(s): HTTP 429 #4" in fe.format_failures([rep])


def test_permanent_result_is_not_retried():
    t = FakeTime()
    (rep,) = engine(t).run([fe.Unit("p", "d", scripted([fe.Result(fe.PERMANENT, reason="HTTP 404")]))])
    assert rep.status == fe.PERMANENT and rep.attempts == 1 and t.sleeps == []


def test_reports_keep_input_order():
    t = FakeTime()
    units = [
        fe.Unit("a", "d1", scripted([fe.Result(fe.TRANSIENT, reason="r"), fe.Result(fe.DONE, 1)])),
        fe.Unit("b", "d2", scripted([fe.Result(fe.DONE, 2)])),
    ]
    assert [r.name for r in engine(t).run(units)] == ["a", "b"]


def test_domain_cooldown_delays_same_domain_units():
    t = FakeTime()
    log = []
    units = [
        fe.Unit("li1", "linkedin", scripted(
            [fe.Result(fe.TRANSIENT, reason="429"), fe.Result(fe.DONE)], log, "li1")),
        fe.Unit("li2", "linkedin", scripted([fe.Result(fe.DONE)], log, "li2")),
    ]
    engine(t).run(units)
    assert log == ["li1", "li1", "li2"]


def test_time_budget_fails_open_units_with_message():
    t = FakeTime()
    unit = fe.Unit("li", "linkedin", scripted([fe.Result(fe.TRANSIENT, reason="HTTP 429")] * 5))
    (rep,) = engine(t, budget_s=20).run([unit])
    assert rep.status == fe.FAILED
    assert "time budget of 20s exhausted" in rep.reason and "HTTP 429" in rep.reason
