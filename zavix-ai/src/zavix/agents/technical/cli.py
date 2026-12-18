"""Command line for Agent 06.

  .\\.venv\\Scripts\\zavix-technical demo
  .\\.venv\\Scripts\\zavix-technical report fixtures\\technical\\bars.json --as-of 2026-12-18T12:00+05:30
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso

from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.company_fund.company import analyse_company
from zavix.agents.company_fund.models import load_file as load_fundamentals
from zavix.agents.company_fund.models import load_thresholds

from .analyse import analyse_instrument, compare
from .models import ROOT, BarsFile, load_file, load_settings
from .report import render_markdown, to_agent_result

FIXTURE = ROOT / "fixtures" / "technical" / "bars.json"
REPORTS = ROOT / "data" / "reports"
DEMO_AS_OF = datetime(2026, 12, 18, 12, 0, tzinfo=IST)  # midday: today's bar is still incomplete


def build(data: BarsFile, as_of: datetime, fundamentals: Path | None = None):
    s = load_settings()
    views = [analyse_instrument(data, i, as_of, s) for i in data.instruments]
    if fundamentals:
        f, t = load_fundamentals(fundamentals), load_thresholds()
        companies = {c.instrument_id: c for c in f.companies}
        for v in views:
            c = companies.get(v.instrument.instrument_id)
            compare(v, analyse_company(f, c, as_of, t) if c else None, t)
    return views


def cmd_report(a) -> int:
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    data = load_file(a.file)
    views = build(data, as_of, a.fundamentals)
    text = (to_agent_result(views, as_of, data.mode).model_dump_json(indent=2) if a.format == "json"
            else render_markdown(views, as_of, data.mode))
    sys.stdout.write(text + "\n")
    return 0


def cmd_demo(a) -> int:
    data = load_file(FIXTURE)
    views = build(data, DEMO_AS_OF, fundamentals_cli.FIXTURE)
    md = render_markdown(views, DEMO_AS_OF, data.mode)
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "technical_demo.md"
    out.write_text(md, encoding="utf-8")
    sys.stdout.write(md + f"\nSaved: {out}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-technical", description="Agent 06 - Technical analyst")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("report", help="analyse a bars file")
    c.add_argument("file", type=Path)
    c.add_argument("--as-of", default=None)
    c.add_argument("--fundamentals", type=Path, default=None, help="Agent 05 file to compare with")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.set_defaults(func=cmd_report)
    sub.add_parser("demo", help="demo on SYNTHETIC bars").set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
