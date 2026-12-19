"""Command line for the morning briefing.

  .\\.venv\\Scripts\\zavix-brief demo
  .\\.venv\\Scripts\\zavix-brief run --as-of 2026-12-18T19:00+05:30
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso

from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.digest import default_as_of
from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect as connect_events
from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.ipo import cli as ipo_cli
from zavix.agents.technical import cli as technical_cli
from zavix.agents.portfolio_risk import cli as risk_cli
from zavix.portfolio import cli as portfolio_cli

from .pipeline import BriefingInputs, run
from .render import render

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "data" / "reports"
LIVE_EVENTS_DB = ROOT / "data" / "event_intel.db"
DEMO_EVENTS_DB = ROOT / "data" / "demo" / "event_intel_brief.db"
DEMO_AS_OF = datetime(2026, 12, 18, 7, 0, tzinfo=IST)


def write(b, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "briefing_" + b.inputs.as_of.astimezone(IST).strftime("%Y-%m-%d_%H%M_IST")
    md = out_dir / f"{stem}.md"
    md.write_text(render(b), encoding="utf-8")
    (out_dir / f"{stem}.run.json").write_text(json.dumps(b.run_record, indent=2), encoding="utf-8")
    return md


def cmd_run(a) -> int:
    as_of = parse_utc_iso(a.as_of) if a.as_of else default_as_of(datetime.now(IST))
    b = run(BriefingInputs(as_of=as_of, events_db=a.events_db, signal_files=a.signals or [],
                           portfolio_db=a.portfolio_db, book=a.book, prices=a.prices, profile=a.profile,
                           lookback_hours=a.hours, fundamentals=a.fundamentals, bars=a.bars, ipos=a.ipos))
    md = write(b, a.out_dir)
    print(f"Briefing: {md}\nRun record: {md.with_suffix('').with_suffix('.run.json')}")
    return 0


def build_demo_briefing(profile: str = "balanced"):
    """The fixture-night briefing with the synthetic portfolio (demo databases only, nothing real touched).

    The events file is reused, not deleted: fixture imports are repeat-safe, and on Windows a file that the running
    website still has open cannot be deleted."""
    DEMO_EVENTS_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = connect_events(DEMO_EVENTS_DB)
    try:
        collect_fixtures(conn, load_registry())
    finally:
        conn.close()
    if not portfolio_cli.DEFAULT_DB.exists():
        portfolio_cli.main(["load-sample"])
    return run(BriefingInputs(as_of=DEMO_AS_OF, events_db=DEMO_EVENTS_DB,
                              signal_files=[impact_cli.FIXTURES / "crude_shock.json"],
                              portfolio_db=portfolio_cli.DEFAULT_DB, book="MANUAL-1", prices=risk_cli.SAMPLE_PRICES,
                              profile=profile, fundamentals=fundamentals_cli.FIXTURE, bars=technical_cli.FIXTURE,
                              ipos=ipo_cli.FIXTURE))


def cmd_demo(a) -> int:
    b = build_demo_briefing(a.profile)
    md = write(b, a.out_dir)
    sys.stdout.write(render(b) + f"\nSaved: {md}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-brief", description="Integrated morning briefing (Agents 01-04)")
    p.add_argument("--out-dir", type=Path, default=REPORTS)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("run", help="briefing from your own data")
    c.add_argument("--as-of", default=None, help="ISO time with offset; default 07:00 IST today")
    c.add_argument("--events-db", type=Path, default=LIVE_EVENTS_DB)
    c.add_argument("--signals", type=Path, action="append", help="Agent 02 signal file (repeatable)")
    c.add_argument("--portfolio-db", type=Path, default=None)
    c.add_argument("--book", default=None)
    c.add_argument("--prices", type=Path, default=None)
    c.add_argument("--profile", default="balanced")
    c.add_argument("--hours", type=int, default=24)
    c.add_argument("--fundamentals", type=Path, default=None, help="Agent 05 data file (results, factsheets)")
    c.add_argument("--bars", type=Path, default=None, help="Agent 06 daily bars file")
    c.add_argument("--ipos", type=Path, default=None, help="Agent 07 IPO file")
    c.set_defaults(func=cmd_run)
    c = sub.add_parser("demo", help="full briefing on fixture data and the synthetic portfolio")
    c.add_argument("--profile", default="balanced")
    c.set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
