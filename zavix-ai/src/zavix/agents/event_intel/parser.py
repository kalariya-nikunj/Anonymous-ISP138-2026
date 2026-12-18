"""Safe RSS 2.0 parsing.

defusedxml blocks the classic XML attacks (entity expansion, external
entities). Every item is validated; bad items are rejected with a reason
instead of crashing the whole feed.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import defusedxml.ElementTree as SafeET
from defusedxml import DefusedXmlException
from pydantic import BaseModel, Field
from xml.etree.ElementTree import ParseError

from zavix.core.timeutil import IST, UTC, to_utc_iso

MAX_ITEMS = 200
MAX_EXCERPT = 600  # store short excerpts only, never whole documents
FUTURE_TOLERANCE = timedelta(minutes=10)
_TRACKING_PARAMS = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid")
_TAG = re.compile(r"<[^>]+>")


class FeedItem(BaseModel):
    source_id: str
    title: str
    link: str
    canonical_url: str
    guid: str | None = None
    summary: str = ""
    category: str | None = None
    published_at: str | None = None  # UTC, None when missing/invalid
    published_raw: str | None = None
    flags: list[str] = Field(default_factory=list)

    @property
    def event_key(self) -> str:
        return self.canonical_url


class RejectedItem(BaseModel):
    source_id: str
    reason: str
    excerpt: str


class ParsedFeed(BaseModel):
    items: list[FeedItem] = Field(default_factory=list)
    rejected: list[RejectedItem] = Field(default_factory=list)
    error: str | None = None  # set when the whole document could not be read


def canonical_url(link: str) -> str:
    """Make different spellings of the same link identical.

    Lower-cases scheme and host, drops #fragments and tracking parameters,
    sorts the remaining query. Path case is kept (servers may care).
    """
    parts = urlsplit(link.strip())
    host = (parts.hostname or "").lower()
    if parts.port and not (
        (parts.scheme == "https" and parts.port == 443) or (parts.scheme == "http" and parts.port == 80)
    ):
        host = f"{host}:{parts.port}"
    query = sorted(
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith(_TRACKING_PARAMS)
    )
    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return urlunsplit((parts.scheme.lower(), host, path, urlencode(query), ""))


def clean_text(raw: str | None, limit: int = MAX_EXCERPT) -> str:
    """Strip HTML tags and entities, collapse spaces, cut to a short excerpt."""
    text = html.unescape(_TAG.sub(" ", raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def parse_pubdate(raw: str | None, naive_zone: str, observed_at: datetime) -> tuple[str | None, list[str]]:
    """Return (UTC time or None, flags). Never guesses silently: every assumption is flagged."""
    if not raw or not raw.strip():
        return None, ["missing_timestamp"]
    flags: list[str] = []
    try:
        dt = parsedate_to_datetime(raw.strip())
    except (TypeError, ValueError, IndexError):
        dt = _parse_date_only(raw.strip())
        if dt is None:
            return None, ["invalid_timestamp"]
        flags.append("time_of_day_unknown")  # e.g. SEBI: "17 Dec, 2026 +0530" -> stored as start of that day
    if dt.tzinfo is None:
        if naive_zone == "IST":
            dt = dt.replace(tzinfo=IST)
            flags.append("timezone_assumed_ist")
        elif naive_zone == "UTC":
            dt = dt.replace(tzinfo=UTC)
            flags.append("timezone_assumed_utc")
        else:
            return None, ["invalid_timestamp", "timezone_missing"]
    if dt > observed_at + FUTURE_TOLERANCE:
        # A release cannot be published after we saw it. Keep the raw text, drop the value.
        return None, flags + ["future_timestamp"]
    return to_utc_iso(dt), flags


_DATE_ONLY_FORMATS = ("%d %b, %Y %z", "%d %b %Y %z", "%d %b, %Y", "%d %b %Y")


def _parse_date_only(raw: str) -> datetime | None:
    """Dates without a time of day. Returns midnight at the start of that day (zone kept if given)."""
    for fmt in _DATE_ONLY_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def _child_text(el, tag: str) -> str | None:
    child = el.find(tag)
    return child.text if child is not None and child.text is not None else None


def parse_rss(data: bytes, source_id: str, naive_zone: str, observed_at: datetime) -> ParsedFeed:
    try:
        root = SafeET.fromstring(data)
    except (ParseError, DefusedXmlException, ValueError) as exc:
        return ParsedFeed(error=f"unreadable XML: {type(exc).__name__}: {exc}"[:300])
    if root.tag != "rss" or root.find("channel") is None:
        return ParsedFeed(error=f"unsupported feed format (root element <{root.tag}>)")

    result = ParsedFeed()
    for n, el in enumerate(root.find("channel").iter("item")):
        if n >= MAX_ITEMS:
            result.rejected.append(RejectedItem(source_id=source_id, reason="too_many_items", excerpt=""))
            break
        title = clean_text(_child_text(el, "title"), 300)
        link = (_child_text(el, "link") or "").strip()
        excerpt = (title or link or clean_text(_child_text(el, "description"), 120))[:120]
        if not title:
            result.rejected.append(RejectedItem(source_id=source_id, reason="missing_title", excerpt=excerpt))
            continue
        if not link:
            result.rejected.append(RejectedItem(source_id=source_id, reason="missing_link", excerpt=excerpt))
            continue
        scheme = urlsplit(link).scheme.lower()
        if scheme not in ("http", "https") or not urlsplit(link).hostname:
            result.rejected.append(RejectedItem(source_id=source_id, reason="unsafe_or_invalid_link", excerpt=excerpt))
            continue
        published_raw = _child_text(el, "pubDate")
        published_at, flags = parse_pubdate(published_raw, naive_zone, observed_at)
        result.items.append(
            FeedItem(
                source_id=source_id,
                title=title,
                link=link,
                canonical_url=canonical_url(link),
                guid=(_child_text(el, "guid") or "").strip() or None,
                summary=clean_text(_child_text(el, "description")),
                category=clean_text(_child_text(el, "category"), 80) or None,
                published_at=published_at,
                published_raw=(published_raw or "").strip()[:80] or None,
                flags=flags,
            )
        )
    return result
