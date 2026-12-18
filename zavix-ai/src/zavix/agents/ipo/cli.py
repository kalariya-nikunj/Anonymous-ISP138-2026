"""Command line for Agent 07.

  .\\.venv\\Scripts\\zavix-ipo demo
  .\\.venv\\Scripts\\zavix-ipo report fixtures\\ipo\\ipos.json --as-of 2026-12-05T12:00+05:30 --assume -10,0,10
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso

from .analyse import analyse_all
from .models import ROOT, load_file, load_settings
from .report import render_markdown, to_agent_result

FIXTURE = ROOT / "fixtures" / "ipo" / "ipos.json"
REPORTS = ROOT / "data" / "reports"
DEMO_AS_OF = datetime(2026, 12, 18, 12, 0, tzinfo=IST)


def _assumptions(text: str) -> list[Decimal]:
    try:
        values = [Decimal(x) for x in text.split(",") if x.strip()]
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("use comma-separated percentages, e.g. -10,0,10") from exc
    if any(v <= -100 for v in values):
        raise argparse.ArgumentTypeError("a listing price cannot fall by 100% or more")
    return values


def cmd_report(a) -> int:
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    data = load_file(a.file)
    views = analyse_all(data, as_of, load_settings(), a.assume)
    text = (to_agent_result(views, as_of, data.mode).model_dump_json(indent=2) if a.format == "json"
            else render_markdown(views, as_of, data.mode))
    sys.stdout.write(text + "\n")
    return 0


def cmd_demo(a) -> int:
    data = load_file(FIXTURE)
    views = analyse_all(data, DEMO_AS_OF, load_settings(), [Decimal(-10), Decimal(0), Decimal(10)])
    md = render_markdown(views, DEMO_AS_OF, data.mode)
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "ipo_demo.md"
    out.write_text(md, encoding="utf-8")
    sys.stdout.write(md + f"\nSaved: {out}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-ipo", description="Agent 07 - IPO analyst")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("report", help="analyse an IPO file")
    c.add_argument("file", type=Path)
    c.add_argument("--as-of", default=None)
    c.add_argument("--assume", type=_assumptions, default=None, help="your what-if listing moves, e.g. -10,0,10")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.set_defaults(func=cmd_report)
    sub.add_parser("demo", help="demo on SYNTHETIC IPOs").set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
