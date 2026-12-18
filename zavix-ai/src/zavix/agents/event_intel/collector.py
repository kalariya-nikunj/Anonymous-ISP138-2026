"""Run collections: from offline fixtures (default) or, optionally, from live feeds."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from zavix.core.hashing import sha256_bytes
from zavix.core.timeutil import parse_utc_iso

from .fetch import FetchError, Fetcher, fetch_feed
from .parser import parse_rss
from .sources import Registry
from .store import RunReport, record_run, sync_sources

DEFAULT_FIXTURES = Path(__file__).resolve().parents[4] / "fixtures" / "event_intel" / "manifest.json"


class FixtureBatch(BaseModel):
    source: str
    observed_at: str  # ISO time with offset
    file: str | None = None  # None or a missing file = source unavailable at that time
    note: str = ""


class FixtureManifest(BaseModel):
    fixture: bool
    description: str
    batches: list[FixtureBatch]


def load_manifest(path: Path) -> FixtureManifest:
    manifest = FixtureManifest(**json.loads(path.read_text(encoding="utf-8")))
    if not manifest.fixture:
        raise ValueError("manifest must declare \"fixture\": true - fixtures are never real data")
    return manifest


def collect_fixtures(
    conn: sqlite3.Connection,
    registry: Registry,
    manifest_path: Path = DEFAULT_FIXTURES,
    *,
    until: datetime | None = None,
) -> list[RunReport]:
    """Import fixture batches in time order. `until` lets a demo replay the night step by step."""
    sync_sources(conn, registry)
    manifest = load_manifest(manifest_path)
    batches = sorted(manifest.batches, key=lambda b: parse_utc_iso(b.observed_at))
    reports = []
    for b in batches:
        observed = parse_utc_iso(b.observed_at)
        if until is not None and observed > until:
            continue
        source = registry.get(b.source)
        path = (manifest_path.parent / b.file) if b.file else None
        if path is None or not path.is_file():
            reports.append(record_run(
                conn, source_id=source.id, mode="FIXTURE", observed_at=observed,
                origin=b.file or "(none)", payload_hash=None, parsed=None,
                fetch_error="source unavailable (simulated by fixture)",
            ))
            continue
        data = path.read_bytes()
        parsed = parse_rss(data, source.id, source.naive_time_zone, observed)
        reports.append(record_run(
            conn, source_id=source.id, mode="FIXTURE", observed_at=observed, origin=b.file,
            payload_hash=sha256_bytes(data), parsed=parsed,
        ))
    return reports


def collect_live(
    conn: sqlite3.Connection,
    registry: Registry,
    *,
    now: datetime,
    fetcher: Fetcher = fetch_feed,
    only: list[str] | None = None,
) -> tuple[list[RunReport], list[str]]:
    """Read enabled sources once. Failures are stored as 'unavailable'; stored data stays usable
    (that is the offline fallback). Returns (reports, skipped-source messages)."""
    sync_sources(conn, registry)
    reports, skipped = [], []
    for source in registry.sources.values():
        if only and source.id not in only:
            continue
        if not source.live_enabled:
            skipped.append(f"{source.id}: live retrieval off - {source.live_note}")
            continue
        try:
            data = fetcher(source.url)
        except FetchError as exc:
            reports.append(record_run(
                conn, source_id=source.id, mode="LIVE", observed_at=now, origin=source.url,
                payload_hash=None, parsed=None, fetch_error=str(exc),
            ))
            continue
        parsed = parse_rss(data, source.id, source.naive_time_zone, now)
        reports.append(record_run(
            conn, source_id=source.id, mode="LIVE", observed_at=now, origin=source.url,
            payload_hash=sha256_bytes(data), parsed=parsed,
        ))
    return reports, skipped
