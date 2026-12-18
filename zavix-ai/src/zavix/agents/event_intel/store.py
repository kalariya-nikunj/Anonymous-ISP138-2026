"""SQLite storage for Agent 01.

Vocabulary:
  run          one attempt to read one source at one time (ok / unavailable / parse_error)
  event        one real-world release, identified by its canonical link
  version      one distinct text of that release; a correction adds version 2
  observation  every time we saw the release, including repeats (nothing is thrown away)
  rejected     items we could not accept, with the reason
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from zavix.core.hashing import sha256_text
from zavix.core.timeutil import to_utc_iso

from .parser import FeedItem, ParsedFeed
from .sources import Registry

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    source_id   TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    publisher   TEXT NOT NULL,
    region      TEXT NOT NULL,
    url         TEXT NOT NULL,
    live_enabled INTEGER NOT NULL,
    live_note   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS collection_runs (
    run_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id    TEXT NOT NULL REFERENCES sources(source_id),
    mode         TEXT NOT NULL CHECK (mode IN ('FIXTURE', 'LIVE')),
    observed_at  TEXT NOT NULL,              -- UTC; when the feed was read
    status       TEXT NOT NULL CHECK (status IN ('ok', 'unavailable', 'parse_error')),
    payload_hash TEXT,                        -- sha256 of the raw bytes (NULL if nothing received)
    origin       TEXT NOT NULL,               -- fixture file name or URL
    items_seen   INTEGER NOT NULL DEFAULT 0,
    items_new    INTEGER NOT NULL DEFAULT 0,
    items_revised INTEGER NOT NULL DEFAULT 0,
    items_repeat INTEGER NOT NULL DEFAULT 0,
    items_rejected INTEGER NOT NULL DEFAULT 0,
    error        TEXT,
    UNIQUE (source_id, mode, observed_at, payload_hash)
);
CREATE TABLE IF NOT EXISTS events (
    event_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    event_key     TEXT NOT NULL UNIQUE,       -- canonical URL
    first_source_id TEXT NOT NULL,
    first_observed_at TEXT NOT NULL,
    is_fixture    INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS event_versions (
    version_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id      INTEGER NOT NULL REFERENCES events(event_id),
    version_no    INTEGER NOT NULL,
    title         TEXT NOT NULL,
    summary       TEXT NOT NULL,
    link          TEXT NOT NULL,
    category      TEXT,
    published_at  TEXT,
    published_raw TEXT,
    flags         TEXT NOT NULL,              -- JSON list
    content_hash  TEXT NOT NULL,
    observed_at   TEXT NOT NULL,              -- first time this version was seen
    run_id        INTEGER NOT NULL REFERENCES collection_runs(run_id),
    superseded_by INTEGER REFERENCES event_versions(version_id),
    UNIQUE (event_id, version_no)
);
CREATE TABLE IF NOT EXISTS observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id      INTEGER NOT NULL REFERENCES events(event_id),
    version_id    INTEGER NOT NULL REFERENCES event_versions(version_id),
    run_id        INTEGER NOT NULL REFERENCES collection_runs(run_id),
    source_id     TEXT NOT NULL,
    observed_at   TEXT NOT NULL,
    raw_link      TEXT NOT NULL,
    outcome       TEXT NOT NULL CHECK (outcome IN ('new', 'revised', 'repeat', 'older_version'))
);
CREATE TABLE IF NOT EXISTS rejected_items (
    rejected_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        INTEGER NOT NULL REFERENCES collection_runs(run_id),
    source_id     TEXT NOT NULL,
    observed_at   TEXT NOT NULL,
    reason        TEXT NOT NULL,
    excerpt       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_versions_observed ON event_versions(observed_at);
CREATE INDEX IF NOT EXISTS idx_obs_event ON observations(event_id, observed_at);
CREATE INDEX IF NOT EXISTS idx_runs_source ON collection_runs(source_id, observed_at);
"""


@dataclass
class RunReport:
    source_id: str
    observed_at: str
    status: str  # ok / unavailable / parse_error / already_imported / out_of_order
    origin: str
    new: int = 0
    revised: int = 0
    repeat: int = 0
    rejected: int = 0
    error: str | None = None
    notes: list[str] = field(default_factory=list)

    def line(self) -> str:
        base = f"{self.observed_at}  {self.source_id:<20} {self.status:<16}"
        if self.status == "ok":
            base += f" new={self.new} revised={self.revised} repeat={self.repeat} rejected={self.rejected}"
        if self.error:
            base += f"  ({self.error})"
        return base


def connect(db_path: Path | str) -> sqlite3.Connection:
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def sync_sources(conn: sqlite3.Connection, registry: Registry) -> None:
    with conn:
        for s in registry.sources.values():
            conn.execute(
                """INSERT INTO sources VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(source_id) DO UPDATE SET name=excluded.name, publisher=excluded.publisher,
                   region=excluded.region, url=excluded.url, live_enabled=excluded.live_enabled,
                   live_note=excluded.live_note""",
                (s.id, s.name, s.publisher, s.region, s.url, int(s.live_enabled), s.live_note),
            )


def content_hash(item: FeedItem) -> str:
    """What counts as 'the same text'. Title and body only: a re-sent copy with a new link
    spelling or a tracking tag is a repeat, but any wording change is a revision."""
    return sha256_text(item.title, item.summary)


def record_run(
    conn: sqlite3.Connection,
    *,
    source_id: str,
    mode: str,
    observed_at: datetime,
    origin: str,
    payload_hash: str | None,
    parsed: ParsedFeed | None,
    fetch_error: str | None = None,
) -> RunReport:
    """Store one collection attempt. Safe to call twice with the same input (idempotent)."""
    obs = to_utc_iso(observed_at)
    report = RunReport(source_id=source_id, observed_at=obs, status="ok", origin=origin)

    dup = conn.execute(  # "IS" also matches NULL = NULL (failed runs have no payload)
        "SELECT run_id FROM collection_runs WHERE source_id=? AND mode=? AND observed_at=? AND payload_hash IS ?",
        (source_id, mode, obs, payload_hash),
    ).fetchone()
    if dup:
        report.status = "already_imported"
        return report

    latest = conn.execute(
        "SELECT MAX(observed_at) FROM collection_runs WHERE source_id=?", (source_id,)
    ).fetchone()[0]
    if latest is not None and obs < latest:
        # Importing older data after newer data could make an old text look like a correction.
        report.status = "out_of_order"
        report.error = f"latest stored run for this source is {latest}"
        return report

    if fetch_error is not None:
        status, error = "unavailable", fetch_error
    elif parsed is None or parsed.error:
        status, error = "parse_error", (parsed.error if parsed else "no data")
    else:
        status, error = "ok", None
    report.status, report.error = status, error

    with conn:  # one transaction: all of the run or none of it
        cur = conn.execute(
            """INSERT INTO collection_runs (source_id, mode, observed_at, status, payload_hash, origin, error)
               VALUES (?,?,?,?,?,?,?)""",
            (source_id, mode, obs, status, payload_hash, origin, error),
        )
        run_id = cur.lastrowid
        if status == "ok" and parsed is not None:
            for item in parsed.items:
                outcome = _ingest_item(conn, item, run_id, obs, is_fixture=(mode == "FIXTURE"))
                if outcome == "new":
                    report.new += 1
                elif outcome == "revised":
                    report.revised += 1
                else:
                    report.repeat += 1
                if outcome == "older_version":
                    report.notes.append(f"older text re-sent, correction kept: {item.title[:60]}")
            for rej in parsed.rejected:
                conn.execute(
                    "INSERT INTO rejected_items (run_id, source_id, observed_at, reason, excerpt) VALUES (?,?,?,?,?)",
                    (run_id, source_id, obs, rej.reason, rej.excerpt),
                )
            report.rejected = len(parsed.rejected)
        conn.execute(
            """UPDATE collection_runs SET items_seen=?, items_new=?, items_revised=?, items_repeat=?, items_rejected=?
               WHERE run_id=?""",
            (report.new + report.revised + report.repeat, report.new, report.revised, report.repeat,
             report.rejected, run_id),
        )
    return report


def _ingest_item(conn: sqlite3.Connection, item: FeedItem, run_id: int, obs: str, *, is_fixture: bool) -> str:
    h = content_hash(item)
    ev = conn.execute("SELECT event_id FROM events WHERE event_key=?", (item.event_key,)).fetchone()
    if ev is None:
        event_id = conn.execute(
            "INSERT INTO events (event_key, first_source_id, first_observed_at, is_fixture) VALUES (?,?,?,?)",
            (item.event_key, item.source_id, obs, int(is_fixture)),
        ).lastrowid
        version_id = _insert_version(conn, event_id, 1, item, h, obs, run_id)
        outcome = "new"
    else:
        event_id = ev["event_id"]
        current = conn.execute(
            "SELECT version_id, version_no, content_hash FROM event_versions WHERE event_id=? "
            "ORDER BY version_no DESC LIMIT 1",
            (event_id,),
        ).fetchone()
        older = conn.execute(
            "SELECT version_id FROM event_versions WHERE event_id=? AND content_hash=? AND version_id<>?",
            (event_id, h, current["version_id"]),
        ).fetchone()
        if current["content_hash"] == h:
            version_id, outcome = current["version_id"], "repeat"
        elif older is not None:
            # A slower feed re-sent the pre-correction text. Log it, but never undo the correction.
            version_id, outcome = older["version_id"], "older_version"
        else:
            version_id = _insert_version(conn, event_id, current["version_no"] + 1, item, h, obs, run_id)
            conn.execute("UPDATE event_versions SET superseded_by=? WHERE version_id=?",
                         (version_id, current["version_id"]))
            outcome = "revised"
    conn.execute(
        """INSERT INTO observations (event_id, version_id, run_id, source_id, observed_at, raw_link, outcome)
           VALUES (?,?,?,?,?,?,?)""",
        (event_id, version_id, run_id, item.source_id, obs, item.link, outcome),
    )
    return outcome


def _insert_version(conn, event_id, version_no, item: FeedItem, h: str, obs: str, run_id: int) -> int:
    return conn.execute(
        """INSERT INTO event_versions (event_id, version_no, title, summary, link, category, published_at,
           published_raw, flags, content_hash, observed_at, run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (event_id, version_no, item.title, item.summary, item.canonical_url, item.category, item.published_at,
         item.published_raw, json.dumps(item.flags), h, obs, run_id),
    ).lastrowid
