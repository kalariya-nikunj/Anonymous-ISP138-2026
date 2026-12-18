"""Command line for Agent 01.

Examples (PowerShell, from the project folder):
  .\\.venv\\Scripts\\zavix-events demo
  .\\.venv\\Scripts\\zavix-events collect-fixtures
  .\\.venv\\Scripts\\zavix-events digest --as-of 2026-12-18T07:00+05:30
  .\\.venv\\Scripts\\zavix-events sources
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

from zavix.core.timeutil import IST, UTC, fmt_ist, parse_utc_iso

from .collector import DEFAULT_FIXTURES, collect_fixtures, collect_live
from .digest import build_digest, default_as_of, digest_filename, render_markdown, to_agent_result
from .sources import load_registry
from .store import connect

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DB = ROOT / "data" / "event_intel.db"
DEMO_DB = ROOT / "data" / "demo" / "event_intel_demo.db"
REPORTS = ROOT / "data" / "reports"


def _time(text: str) -> datetime:
    try:
        return parse_utc_iso(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not an ISO time with an offset, e.g. 2026-12-18T07:00+05:30") from exc


def _print_reports(reports, *, hide_skipped: bool = False) -> None:
    skipped = sum(r.status == "already_imported" for r in reports)
    if hide_skipped and skipped:
        print(f"  ({skipped} batch(es) from earlier steps skipped: already imported)")
    for r in reports:
        if hide_skipped and r.status == "already_imported":
            continue
        print("  " + r.line())
        for n in r.notes:
            print("      note: " + n)


def cmd_collect_fixtures(a) -> int:
    conn = connect(a.db)
    reports = collect_fixtures(conn, load_registry(a.config), a.fixtures, until=a.until)
    print(f"Imported FIXTURE batches into {a.db}:")
    _print_reports(reports)
    return 0


def cmd_collect_live(a) -> int:
    conn = connect(a.db)
    reports, skipped = collect_live(conn, load_registry(a.config), now=datetime.now(UTC))
    for s in skipped:
        print("  skipped " + s)
    if not reports:
        print("No live source is enabled. Nothing was downloaded. (Edit config/sources.toml after approval.)")
    _print_reports(reports)
    return 0


def cmd_digest(a) -> int:
    conn = connect(a.db)
    registry = load_registry(a.config)
    as_of = a.as_of or default_as_of(datetime.now(UTC))
    d = build_digest(conn, registry, as_of, timedelta(hours=a.hours))
    text = to_agent_result(d).model_dump_json(indent=2) if a.format == "json" else render_markdown(d)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Digest written to {a.out}")
    else:
        sys.stdout.write(text + "\n")
    return 0


def cmd_sources(a) -> int:
    conn = connect(a.db)
    registry = load_registry(a.config)
    for s in registry.sources.values():
        row = conn.execute(
            "SELECT observed_at, status, mode FROM collection_runs WHERE source_id=? ORDER BY observed_at DESC LIMIT 1",
            (s.id,)).fetchone()
        last = f"{fmt_ist(row['observed_at'])} {row['mode']} {row['status']}" if row else "never collected"
        print(f"- {s.id:<20} live={'on ' if s.live_enabled else 'off'}  last: {last}\n    {s.url}\n    {s.live_note}")
    return 0


def cmd_demo(a) -> int:
    """Replay the fixture night in three steps on a fresh demo database."""
    DEMO_DB.parent.mkdir(parents=True, exist_ok=True)
    if DEMO_DB.exists():
        DEMO_DB.unlink()  # demo database only; your real data/event_intel.db is never touched
    conn = connect(DEMO_DB)
    registry = load_registry(a.config)
    REPORTS.mkdir(parents=True, exist_ok=True)

    steps = [
        ("Step 1 - evening: Fed statement arrives 5 times via 2 feeds, RBI release, one bad item",
         datetime(2026, 12, 17, 21, 30, tzinfo=UTC)),
        ("Step 2 - overnight: the Fed issues a correction; a slow feed re-sends the old text; one feed breaks",
         datetime(2026, 12, 18, 1, 30, tzinfo=UTC)),
        ("Step 3 - after 07:00 IST: a new release arrives (must NOT appear in the 07:00 digest)",
         datetime(2026, 12, 18, 4, 0, tzinfo=UTC)),
    ]
    for title, until in steps:
        print(f"\n=== {title} ===")
        _print_reports(collect_fixtures(conn, registry, a.fixtures, until=until), hide_skipped=True)

    print("\n=== Step 4 - repeat import of everything (should change nothing) ===")
    again = collect_fixtures(conn, registry, a.fixtures)
    print(f"  {sum(r.status == 'already_imported' for r in again)} of {len(again)} batches skipped as already imported")

    for label, as_of in (("historical digest as of 18 Dec 2026, 04:30 IST (before the correction)",
                          datetime(2026, 12, 18, 4, 30, tzinfo=IST)),
                         ("morning digest as of 18 Dec 2026, 07:00 IST", datetime(2026, 12, 18, 7, 0, tzinfo=IST))):
        d = build_digest(conn, registry, as_of)
        path = REPORTS / digest_filename(as_of)
        path.write_text(render_markdown(d), encoding="utf-8")
        (path.with_suffix(".json")).write_text(to_agent_result(d).model_dump_json(indent=2), encoding="utf-8")
        print(f"\n=== {label} ===\n  saved: {path}\n         {path.with_suffix('.json')}")
    print("\n" + render_markdown(d))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-events", description="Agent 01 - Global Event Intelligence")
    p.add_argument("--db", type=Path, default=DEFAULT_DB, help=f"SQLite file (default {DEFAULT_DB})")
    p.add_argument("--config", type=Path, default=None, help="sources.toml (default config/sources.toml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect-fixtures", help="import offline FIXTURE batches")
    c.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    c.add_argument("--until", type=_time, default=None, help="only batches observed up to this time")
    c.set_defaults(func=cmd_collect_fixtures)

    c = sub.add_parser("collect-live", help="read ENABLED official feeds once (all are off by default)")
    c.set_defaults(func=cmd_collect_live)

    c = sub.add_parser("digest", help="write the morning digest")
    c.add_argument("--as-of", type=_time, default=None, help="default: 07:00 IST today")
    c.add_argument("--hours", type=int, default=24, help="look-back window in hours")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_digest)

    c = sub.add_parser("sources", help="list sources and their last collection")
    c.set_defaults(func=cmd_sources)

    c = sub.add_parser("demo", help="replay the fixture night on a fresh demo database")
    c.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    c.set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
