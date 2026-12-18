"""Command line for Agent 05.

  .\\.venv\\Scripts\\zavix-fundamentals demo
  .\\.venv\\Scripts\\zavix-fundamentals report fixtures\\company_fund\\fundamentals.json --as-of 2026-12-05T07:00+05:30
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio

from zavix.agents.portfolio_risk.inputs import PriceFile, load_prices

from .company import analyse_company
from .fund import analyse_fund, fund_overlap
from .models import ROOT, FundamentalsFile, load_file, load_thresholds
from .report import Fundamentals, render_markdown, to_agent_result

FIXTURE = ROOT / "fixtures" / "company_fund" / "fundamentals.json"
SAMPLE_PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
REPORTS = ROOT / "data" / "reports"
DEMO_AS_OF = datetime(2026, 12, 18, 7, 0, tzinfo=IST)


def direct_holdings(db: Path, book: str) -> dict[str, str]:
    """ISIN -> name for everything held directly in one book."""
    rows = connect_portfolio(db).execute(
        "SELECT DISTINCT i.isin, i.name FROM lots l JOIN instruments i ON i.instrument_id = l.instrument_id "
        "WHERE l.book_id = ?", (book,)).fetchall()
    return {r["isin"]: r["name"] for r in rows}


def build(data: FundamentalsFile, as_of: datetime, prices: PriceFile | None = None,
          direct: dict[str, str] | None = None) -> Fundamentals:
    t = load_thresholds()
    known_prices = prices.known_at(as_of.astimezone(IST).date()) if prices else {}
    companies = []
    for c in data.companies:
        p = known_prices.get(c.instrument_id)
        note = f"dated {p.as_of} ({prices.mode})" if p else ""
        companies.append(analyse_company(data, c, as_of, t, p.price if p else None, note))
    fund_ids = list(dict.fromkeys(f.fund_id for f in data.factsheets))
    funds = [analyse_fund(data, fid, as_of, t, direct) for fid in fund_ids]
    overlaps = [(a.factsheet.fund_name if a.factsheet else a.fund_id,
                 b.factsheet.fund_name if b.factsheet else b.fund_id, fund_overlap(a, b))
                for a, b in combinations(funds, 2)]
    return Fundamentals(as_of, data.mode, companies, funds, overlaps)


def cmd_report(a) -> int:
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    direct = direct_holdings(a.portfolio_db, a.book) if a.portfolio_db else None
    r = build(load_file(a.file), as_of, load_prices(a.prices) if a.prices else None, direct)
    text = to_agent_result(r).model_dump_json(indent=2) if a.format == "json" else render_markdown(r)
    sys.stdout.write(text + "\n")
    return 0


def cmd_demo(a) -> int:
    if not portfolio_cli.DEFAULT_DB.exists():
        portfolio_cli.main(["load-sample"])
    r = build(load_file(FIXTURE), DEMO_AS_OF, load_prices(SAMPLE_PRICES),
              direct_holdings(portfolio_cli.DEFAULT_DB, "MANUAL-1"))
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "fundamentals_demo.md"
    out.write_text(render_markdown(r), encoding="utf-8")
    sys.stdout.write(render_markdown(r) + f"\nSaved: {out}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-fundamentals", description="Agent 05 - Company & Fund analyst")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("report", help="analyse a fundamentals file")
    c.add_argument("file", type=Path)
    c.add_argument("--as-of", default=None)
    c.add_argument("--prices", type=Path, default=None, help="price file for P/E (SYNTHETIC or MANUAL)")
    c.add_argument("--portfolio-db", type=Path, default=None, help="to find overlap with your direct holdings")
    c.add_argument("--book", default="MANUAL-1")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.set_defaults(func=cmd_report)
    sub.add_parser("demo", help="demo on the SYNTHETIC fixtures").set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
