"""Time helpers.

Rule: store every time as UTC, show it in IST. IST is a fixed UTC+05:30 offset
(India has no daylight saving), so we do not need a time-zone database.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

UTC = timezone.utc
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def to_utc_iso(dt: datetime) -> str:
    """Turn an aware datetime into a sortable UTC string like 2026-12-18T01:30:00Z."""
    if dt.tzinfo is None:
        raise ValueError("naive datetime: time zone unknown")
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_iso(text: str) -> datetime:
    """Read a stored UTC string (or any ISO-8601 time with an offset) back into a datetime."""
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"time has no offset: {text!r}")
    return dt.astimezone(UTC)


def fmt_ist(value: str | datetime | None) -> str:
    """Format a time for people: '18 Dec 2026, 07:00 IST'."""
    if value is None:
        return "unknown"
    dt = parse_utc_iso(value) if isinstance(value, str) else value
    return dt.astimezone(IST).strftime("%d %b %Y, %H:%M IST")
