"""Build the IST morning digest.

Time-travel rule: a digest "as of T" may only use what the collector had
*observed* by T. Publication dates are shown but never used to decide what we
knew, because a feed can back-date an item or reveal it late.
"""

from __future__ import annotations

import difflib
import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from zavix.core.contracts import AgentResult, AgentStatus, DataMode
from zavix.core.timeutil import IST, fmt_ist, parse_utc_iso, to_utc_iso

from . import AGENT_NAME, AGENT_VERSION
from .sources import Registry

STALE_AFTER = timedelta(hours=24)

# Plain keyword tags: a reading aid, clearly labelled, not analysis.
DRIVER_KEYWORDS = {
    "policy rate": ("federal funds rate", "repo rate", "policy rate", "target range", "monetary policy"),
    "inflation": ("inflation", "price stability", "cpi"),
    "liquidity": ("liquidity", "balance sheet", "open market", "crr", "slr"),
    "currency/FX": ("exchange rate", "foreign exchange", "forex", "rupee", "dollar"),
    "bank regulation": ("capital requirement", "supervision", "regulation", "directions", "circular", "penalty"),
}

FLAG_TEXT = {
    "timezone_assumed_ist": "publisher gave no time zone; IST assumed",
    "timezone_assumed_utc": "publisher gave no time zone; UTC assumed",
    "invalid_timestamp": "publication time unreadable",
    "missing_timestamp": "no publication time given",
    "timezone_missing": "publication time had no time zone",
    "future_timestamp": "publication time was later than when we saw it - ignored",
    "time_of_day_unknown": "publisher gave only a date, no time of day",
}


@dataclass
class DigestEntry:
    event_id: int
    version_no: int
    title: str
    link: str
    source_id: str
    publisher: str
    published_at: str | None
    published_raw: str | None
    first_observed_at: str
    version_observed_at: str
    flags: list[str]
    sightings: int
    sighting_sources: list[str]
    is_fixture: bool
    tags: list[str]
    confirmed_official: bool = True  # False when only media/aggregator sources carried it
    previous: dict | None = None  # previous version, when revised
    change_notes: list[str] = field(default_factory=list)

    @property
    def evidence_id(self) -> str:
        return f"EV-{self.event_id:06d}/v{self.version_no}"


@dataclass
class SourceStatus:
    source_id: str
    name: str
    last_attempt_at: str | None
    last_attempt_status: str | None
    last_success_at: str | None
    live_enabled: bool
    live_note: str
    problems: list[str]


@dataclass
class Digest:
    as_of: datetime
    window_start: datetime
    modes: list[str]
    new: list[DigestEntry]
    revised: list[DigestEntry]
    backlog: list[DigestEntry]  # first seen in the window but published before it (e.g. first-ever fetch)
    sources: list[SourceStatus]
    rejected: list[dict]
    not_covered: list[str]

    @property
    def gaps(self) -> list[str]:
        out = [f"{s.source_id}: {p}" for s in self.sources for p in s.problems]
        out += [f"{r['source_id']}: item rejected ({r['reason']}) - {r['excerpt'] or 'no text'}" for r in self.rejected]
        for e in self.new + self.revised + self.backlog:
            for f in e.flags:
                out.append(f"{e.evidence_id}: {FLAG_TEXT.get(f, f)}")
        counts: dict[str, int] = {}
        for line in out:  # the same bad item seen in several readings is one gap, with a count
            counts[line] = counts.get(line, 0) + 1
        return [line if n == 1 else f"{line} (seen {n}×)" for line, n in counts.items()]


def tags_for(text: str) -> list[str]:
    low = text.lower()
    return [tag for tag, words in DRIVER_KEYWORDS.items() if any(w in low for w in words)]


def describe_change(old: str, new: str, label: str) -> list[str]:
    """Word-level difference, short enough to read. Deterministic, no AI."""
    if old == new:
        return []
    a, b = old.split(), new.split()
    notes = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        was, now = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if op == "replace":
            notes.append(f'{label}: "{was}" → "{now}"')
        elif op == "delete":
            notes.append(f'{label}: removed "{was}"')
        else:
            notes.append(f'{label}: added "{now}"')
    return notes[:6]


def build_digest(conn: sqlite3.Connection, registry: Registry, as_of: datetime,
                 lookback: timedelta = timedelta(hours=24)) -> Digest:
    t_end, t_start = to_utc_iso(as_of), to_utc_iso(as_of - lookback)
    publishers = {s.id: s.publisher for s in registry.sources.values()}
    official = {s.id for s in registry.sources.values() if s.kind == "official"}

    # Latest version of each event *as known at as_of*.
    rows = conn.execute(
        """
        SELECT e.event_id, e.first_source_id, e.first_observed_at, e.is_fixture,
               v.version_id, v.version_no, v.title, v.summary, v.link, v.published_at, v.published_raw,
               v.flags, v.observed_at AS v_observed
        FROM events e
        JOIN event_versions v ON v.event_id = e.event_id
        WHERE e.first_observed_at <= :end
          AND v.version_no = (SELECT MAX(version_no) FROM event_versions
                              WHERE event_id = e.event_id AND observed_at <= :end)
          AND (e.first_observed_at > :start OR v.observed_at > :start)
        ORDER BY COALESCE(v.published_at, v.observed_at), e.event_id
        """,
        {"start": t_start, "end": t_end},
    ).fetchall()

    new, revised, backlog = [], [], []
    for r in rows:
        sight = conn.execute(
            "SELECT COUNT(*) n, GROUP_CONCAT(DISTINCT source_id) s FROM observations WHERE event_id=? AND observed_at<=?",
            (r["event_id"], t_end),
        ).fetchone()
        entry = DigestEntry(
            event_id=r["event_id"], version_no=r["version_no"], title=r["title"], link=r["link"],
            source_id=r["first_source_id"], publisher=publishers.get(r["first_source_id"], r["first_source_id"]),
            published_at=r["published_at"], published_raw=r["published_raw"],
            first_observed_at=r["first_observed_at"], version_observed_at=r["v_observed"],
            flags=json.loads(r["flags"]), sightings=sight["n"], sighting_sources=sorted((sight["s"] or "").split(",")),
            is_fixture=bool(r["is_fixture"]), tags=tags_for(f"{r['title']} {r['summary']}"),
        )
        entry.confirmed_official = any(s in official for s in entry.sighting_sources)
        if r["version_no"] > 1:
            prev = conn.execute(
                "SELECT version_no, title, summary, observed_at FROM event_versions WHERE event_id=? AND version_no=?",
                (r["event_id"], r["version_no"] - 1),
            ).fetchone()
            entry.previous = dict(prev)
            entry.change_notes = describe_change(prev["title"], r["title"], "title") + describe_change(
                prev["summary"], r["summary"], "text")
        is_new = r["first_observed_at"] > t_start
        latest_possible = entry.published_at
        if latest_possible and "time_of_day_unknown" in entry.flags:  # could have been any time that day
            latest_possible = to_utc_iso(parse_utc_iso(latest_possible) + timedelta(days=1))
        if is_new and entry.version_no == 1 and latest_possible and latest_possible <= t_start:
            backlog.append(entry)  # old release we simply had not seen before - not overnight news
        else:
            (new if is_new else revised).append(entry)

    sources = [_source_status(conn, s, t_end, as_of) for s in registry.sources.values()]
    rejected = [dict(x) for x in conn.execute(
        "SELECT source_id, reason, excerpt, observed_at FROM rejected_items WHERE observed_at > ? AND observed_at <= ? "
        "ORDER BY observed_at", (t_start, t_end))]
    modes = sorted({m["mode"] for m in conn.execute(
        "SELECT DISTINCT mode FROM collection_runs WHERE observed_at > ? AND observed_at <= ?", (t_start, t_end))})
    return Digest(as_of=as_of, window_start=as_of - lookback, modes=modes, new=new, revised=revised,
                  backlog=sorted(backlog, key=lambda e: e.published_at, reverse=True), sources=sources, rejected=rejected, not_covered=registry.not_covered)


def _source_status(conn, s, t_end: str, as_of: datetime) -> SourceStatus:
    last = conn.execute(
        "SELECT observed_at, status, error FROM collection_runs WHERE source_id=? AND observed_at<=? "
        "ORDER BY observed_at DESC, run_id DESC LIMIT 1", (s.id, t_end)).fetchone()
    ok = conn.execute(
        "SELECT MAX(observed_at) FROM collection_runs WHERE source_id=? AND status='ok' AND observed_at<=?",
        (s.id, t_end)).fetchone()[0]
    problems = []
    if last is None:
        problems.append("never collected - no information from this source")
    else:
        if last["status"] != "ok":
            problems.append(f"last attempt {fmt_ist(last['observed_at'])} failed: {last['status']} ({last['error']})")
        if ok is None:
            problems.append("no successful collection yet")
        elif as_of - parse_utc_iso(ok) > STALE_AFTER:
            problems.append(f"STALE: last successful collection {fmt_ist(ok)}")
    return SourceStatus(s.id, s.name, last["observed_at"] if last else None, last["status"] if last else None,
                        ok, s.live_enabled, s.live_note, problems)


# ---------------------------------------------------------------- rendering

def render_markdown(d: Digest) -> str:
    fixture = "FIXTURE" in d.modes
    mode = ", ".join(d.modes) if d.modes else "NO DATA"
    L = [
        "# Zavix AI · Global Event Intelligence · Morning digest",
        "",
        f"**As of:** {fmt_ist(d.as_of)}  ·  **Window:** {fmt_ist(d.window_start)} → {fmt_ist(d.as_of)}  ·  **Data mode:** {mode}",
        "",
    ]
    if fixture:
        L += ["> **FIXTURE DATA - synthetic test items, not real releases.** Links use the reserved `fixture.invalid` host.", ""]
    L += ["> Facts as published, with links. This digest makes **no investment predictions or recommendations**. "
          "Tags are automatic keyword matches, not analysis. Verify at the source.", ""]

    L += [f"## 1. New releases ({len(d.new)})", ""]
    if not d.new:
        L += ["_Nothing new observed in this window._", ""]
    for e in d.new:
        L += _entry_md(e)

    L += [f"## 2. Corrections and revisions to earlier releases ({len(d.revised)})", ""]
    if not d.revised:
        L += ["_No earlier release was revised in this window._", ""]
    for e in d.revised:
        L += _entry_md(e)

    if d.backlog:
        L += [f"## 2b. Older releases seen for the first time ({len(d.backlog)})", "",
              "_Published before this window; first collected now (for example on the first-ever fetch). Listed for completeness, not as overnight news._", ""]
        L += [f"- {fmt_ist(e.published_at)[:11]} · [{e.title}]({e.link}) · {e.evidence_id}" for e in d.backlog]
        L.append("")

    L += ["## 3. Coverage and gaps", "", "| Source | Last attempt | Last success | Live retrieval |", "|---|---|---|---|"]
    for s in d.sources:
        live = "on" if s.live_enabled else f"off - {s.live_note}"
        att = f"{fmt_ist(s.last_attempt_at)} ({s.last_attempt_status})" if s.last_attempt_at else "never"
        L.append(f"| {s.name} | {att} | {fmt_ist(s.last_success_at) if s.last_success_at else 'never'} | {live} |")
    L.append("")
    gaps = d.gaps
    L += [f"**Known gaps and data problems ({len(gaps)}):**", ""]
    L += [f"- {g}" for g in gaps] or ["- none detected"]
    L += ["", "**Not monitored yet (no information about these is included):**", ""]
    L += [f"- {x}" for x in d.not_covered]
    L += ["", f"_Generated by Agent {AGENT_NAME} v{AGENT_VERSION}. Only data observed by {fmt_ist(d.as_of)} was used._", ""]
    return "\n".join(L)


def _entry_md(e: DigestEntry) -> list[str]:
    if not e.published_at:
        pub = f"unknown (raw: {e.published_raw or 'none'})"
    elif "time_of_day_unknown" in e.flags:
        pub = f"{e.published_raw} (date only)"  # never show an invented 00:00 time
    else:
        pub = fmt_ist(e.published_at)
    out = [f"### {e.title}"]
    if not e.confirmed_official:
        out.append("- **MEDIA REPORT - unconfirmed.** No official source has published this yet; "
                   "check the official release or exchange filing before relying on it.")
    out += [
        f"- **Source:** {e.publisher} · [{e.link}]({e.link})",
        f"- **Published:** {pub} · **First seen by us:** {fmt_ist(e.first_observed_at)}",
        f"- **Evidence ID:** {e.evidence_id} · seen {e.sightings}× via {', '.join(e.sighting_sources)} "
        f"(repeats merged into one event)",
    ]
    if e.tags:
        out.append(f"- **Keyword tags:** {', '.join(e.tags)}")
    if e.previous:
        out.append(f"- **Revised:** version {e.version_no} seen {fmt_ist(e.version_observed_at)} replaces version "
                   f"{e.previous['version_no']} seen {fmt_ist(e.previous['observed_at'])}")
        out += [f"  - {n}" for n in e.change_notes] or ["  - wording changed (no word-level detail)"]
    for f in e.flags:
        out.append(f"- ⚠ {FLAG_TEXT.get(f, f)}")
    return out + [""]


def to_agent_result(d: Digest) -> AgentResult:
    entries = d.new + d.revised
    facts = [
        f"{e.publisher} {'published' if e.confirmed_official else 'reported (unconfirmed media report)'} \"{e.title}\""
        + (f" at {fmt_ist(e.published_at)}" if e.published_at else " (publication time unknown)")
        + (f"; revised to version {e.version_no}" if e.version_no > 1 else "")
        for e in entries
    ]
    has_data = bool(d.modes)
    status = AgentStatus.NO_DATA if not has_data else (AgentStatus.PARTIAL if d.gaps else AgentStatus.OK)
    n_new, n_rev = len(d.new), len(d.revised)
    return AgentResult(
        agent=AGENT_NAME, agent_version=AGENT_VERSION, as_of_utc=to_utc_iso(d.as_of),
        data_modes=[DataMode(m) for m in d.modes],
        summary=f"{n_new} new release(s) and {n_rev} revision(s) observed between "
                f"{fmt_ist(d.window_start)} and {fmt_ist(d.as_of)}; {len(d.backlog)} older release(s) "
                f"collected for the first time; {len(d.gaps)} known gap(s).",
        facts=facts, evidence_ids=[e.evidence_id for e in entries],
        missing_information=d.gaps + [f"not monitored: {x}" for x in d.not_covered],
        valid_until_utc=to_utc_iso(d.as_of + timedelta(hours=24)), status=status,
    )


def default_as_of(now: datetime) -> datetime:
    """07:00 IST on the current IST day (the blueprint's overnight summary time)."""
    local = now.astimezone(IST)
    seven = local.replace(hour=7, minute=0, second=0, microsecond=0)
    return seven if local >= seven else seven - timedelta(days=1)


_SAFE = re.compile(r"[^0-9A-Za-z_-]+")


def digest_filename(as_of: datetime) -> str:
    return _SAFE.sub("-", as_of.astimezone(IST).strftime("digest_%Y-%m-%d_%H%M_IST")) + ".md"
