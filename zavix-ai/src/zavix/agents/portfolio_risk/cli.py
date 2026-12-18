"""Command line for Agent 03.

  .\\.venv\\Scripts\\zavix-risk demo
  .\\.venv\\Scripts\\zavix-risk report --book MANUAL-1 --prices fixtures\\portfolio\\sample_prices.json
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect

from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.india_impact.analyse import analyse as analyse_impact
from zavix.agents.india_impact.models import load_map

from .analyse import analyse
from .inputs import ROOT, load_prices, load_profiles
from .report import render_markdown, to_agent_result

REPORTS = ROOT / "data" / "reports"
SAMPLE_PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
DEMO_AS_OF = datetime(2026, 12, 18, 7, 0, tzinfo=IST)


def _assumptions(text: str) -> list[Decimal]:
    try:
        values = [Decimal(x) for x in text.split(",") if x.strip()]
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("use comma-separated percentages, e.g. -15,0,15") from exc
    if any(v <= -100 for v in values):
        raise argparse.ArgumentTypeError("a price cannot fall by 100% or more in this model")
    return values


def build_report(db: Path, book: str, prices: Path, profile: str, as_of: datetime,
                 impact_scenario: Path | None, assumptions: list[Decimal] | None):
    profiles = load_profiles()
    if profile not in profiles:
        raise SystemExit(f"unknown profile {profile!r}; choose from {', '.join(profiles)}")
    impact = None
    if impact_scenario:
        impact = analyse_impact(impact_cli.load_scenario(impact_scenario), load_map(), as_of)
    return analyse(connect(db), book, load_prices(prices), profiles[profile], as_of, impact, assumptions)


def cmd_report(a) -> int:
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    r = build_report(a.db, a.book, a.prices, a.profile, as_of, a.impact, a.assume)
    text = to_agent_result(r).model_dump_json(indent=2) if a.format == "json" else render_markdown(r)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Written to {a.out} (private - keep it under data\\)")
    else:
        sys.stdout.write(text + "\n")
    return 0


def cmd_demo(a) -> int:
    db = portfolio_cli.DEFAULT_DB
    if not db.exists():
        portfolio_cli.main(["load-sample"])
    REPORTS.mkdir(parents=True, exist_ok=True)
    r = build_report(db, "MANUAL-1", SAMPLE_PRICES, a.profile, DEMO_AS_OF,
                     impact_cli.FIXTURES / "crude_shock.json", [Decimal(-15), Decimal(0), Decimal(15)])
    out = REPORTS / "risk_demo.md"
    out.write_text(render_markdown(r), encoding="utf-8")
    sys.stdout.write(render_markdown(r) + f"\nSaved: {out}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-risk", description="Agent 03 - Portfolio & Risk analyst (local only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("report", help="analyse one book")
    c.add_argument("--db", type=Path, default=portfolio_cli.DEFAULT_DB)
    c.add_argument("--book", required=True)
    c.add_argument("--prices", type=Path, required=True, help="price file (mode SYNTHETIC or MANUAL)")
    c.add_argument("--profile", default="balanced")
    c.add_argument("--as-of", default=None, help="ISO time with offset; default now")
    c.add_argument("--impact", type=Path, default=None, help="optional Agent 02 scenario file to match")
    c.add_argument("--assume", type=_assumptions, default=None, help="what-if price changes, e.g. -15,0,15")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_report)
    c = sub.add_parser("demo", help="full demo on the SYNTHETIC sample")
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
