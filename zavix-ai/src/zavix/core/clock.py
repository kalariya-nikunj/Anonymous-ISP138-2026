"""Clocks. Logic never calls datetime.now() directly; it asks a clock.

SystemClock  - the real time (used for live collection only)
FixedClock   - one frozen time (tests)
ReplayClock  - steps through a past period; can never go backwards or past its end,
               so a replay cannot peek at the future
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol

from .timeutil import UTC


class Clock(Protocol):
    mode: str

    def now(self) -> datetime: ...


class SystemClock:
    mode = "LIVE"

    def now(self) -> datetime:
        return datetime.now(UTC)


class FixedClock:
    mode = "FIXTURE"

    def __init__(self, at: datetime):
        _require_aware(at)
        self._at = at

    def now(self) -> datetime:
        return self._at


class ReplayClock:
    mode = "REPLAY"

    def __init__(self, start: datetime, end: datetime):
        _require_aware(start)
        _require_aware(end)
        if end < start:
            raise ValueError("replay end is before its start")
        self._now, self.start, self.end = start, start, end

    def now(self) -> datetime:
        return self._now

    @property
    def finished(self) -> bool:
        return self._now >= self.end

    def advance(self, step: timedelta) -> datetime:
        if step <= timedelta(0):
            raise ValueError("a replay can only move forward")
        return self.advance_to(min(self._now + step, self.end))

    def advance_to(self, when: datetime) -> datetime:
        _require_aware(when)
        if when < self._now:
            raise ValueError("a replay cannot go back in time")
        if when > self.end:
            raise ValueError("a replay cannot go past its end")
        self._now = when
        return self._now


def _require_aware(dt: datetime) -> None:
    if dt.tzinfo is None:
        raise ValueError("times must include a time zone")
