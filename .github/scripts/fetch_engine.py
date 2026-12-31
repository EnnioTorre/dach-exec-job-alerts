"""Single-threaded fetch engine: bounded attempts, per-domain cool-downs, interleaving.

A unit is a callable returning a Result. Transient results (429, 5xx, timeout, empty page)
are retried after a growing back-off; while a domain cools down, units of other domains run.
Nothing is skipped silently: every unit ends DONE, PERMANENT or FAILED with a report.
"""

import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

DONE = "done"
TRANSIENT = "transient"
PERMANENT = "permanent"
FAILED = "failed"

DEFAULT_BACKOFF = (30, 60, 120, 180)


@dataclass
class Result:
    status: str
    value: Any = None
    reason: str = ""


@dataclass
class Unit:
    name: str
    domain: str
    step: Callable[[], Result]


@dataclass
class Report:
    name: str
    domain: str
    status: str = "pending"
    attempts: int = 0
    reason: str = ""
    value: Any = None


class FetchEngine:
    def __init__(self, *, max_attempts=5, backoff=DEFAULT_BACKOFF, budget_s=None,
                 clock=time.monotonic, sleep=time.sleep):
        if (type(max_attempts) is not int or not 1 <= max_attempts <= 5 or not backoff
                or any(not math.isfinite(d) or d <= 0 for d in backoff)
                or budget_s is not None and (not math.isfinite(budget_s) or budget_s <= 0)):
            raise ValueError("Expected 1-5 attempts and positive finite backoff/budget")
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.budget_s = budget_s
        self.clock = clock
        self.sleep = sleep

    def _delay(self, attempts):
        return self.backoff[min(attempts, len(self.backoff)) - 1]

    def run(self, units):
        """Run all units; returns reports in the order the units were given."""
        reports = [Report(u.name, u.domain) for u in units]
        ready_at = [0.0] * len(units)
        domain_ready = {}
        open_idx = list(range(len(units)))
        start = self.clock()
        while open_idx:
            now = self.clock()
            if self.budget_s is not None and now - start >= self.budget_s:
                for i in open_idx:
                    reports[i].status = FAILED
                    reports[i].reason = (
                        f"time budget of {self.budget_s}s exhausted; "
                        f"last: {reports[i].reason or 'not started'}"
                    )
                break
            due = [i for i in open_idx
                   if max(ready_at[i], domain_ready.get(units[i].domain, 0.0)) <= now]
            if not due:
                wake = min(max(ready_at[i], domain_ready.get(units[i].domain, 0.0))
                           for i in open_idx)
                if self.budget_s is not None:
                    wake = min(wake, start + self.budget_s)
                self.sleep(max(wake - now, 0.0))
                continue
            i = due[0]
            rep = reports[i]
            rep.attempts += 1
            try:
                res = units[i].step()
            except (OSError, RuntimeError) as exc:
                res = Result(TRANSIENT, reason=f"{type(exc).__name__}: {exc}")
            if res.status not in (DONE, TRANSIENT, PERMANENT, FAILED):
                raise ValueError(f"Invalid fetch result status for {rep.name}: {res.status!r}")
            if res.status == TRANSIENT:
                rep.reason = res.reason
                ready_at[i] = self.clock() + self._delay(rep.attempts)
                domain_ready[units[i].domain] = ready_at[i]
                if rep.attempts >= self.max_attempts:
                    rep.status = FAILED
                    open_idx.remove(i)
            else:
                rep.status = res.status
                rep.value, rep.reason = res.value if res.status == DONE else None, res.reason
                open_idx.remove(i)
        return reports


def format_failures(reports):
    """One clear line per failed unit, for logs, the job summary and failure issues."""
    return "\n".join(
        f"- {r.name} ({r.domain}): {r.status} after {r.attempts} attempt(s): {r.reason}"
        for r in reports if r.status == FAILED
    )
