"""Command line for the portfolio records.

  .\\.venv\\Scripts\\zavix-portfolio load-sample
  .\\.venv\\Scripts\\zavix-portfolio show
  .\\.venv\\Scripts\\zavix-portfolio resolve NSE ZEXCOLOR --on 2024-12-31
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from zavix.core.money import format_inr

from .models import PortfolioFile
from .store import connect, holdings, import_file, resolve_symbol, watchlist_items

ROOT = Path(__file__).resolve().parents[3]
# Sample data gets its own file so it can never mix with real manual records (data/portfolio.db, later).
DEFAULT_DB = ROOT / "data" / "demo" / "portfolio_sample.db"
REAL_DB = ROOT / "data" / "portfolio.db"
SAMPLE = ROOT / "fixtures" / "portfolio" / "sample_portfolio.json"


def load_file(path: Path) -> PortfolioFile:
    return PortfolioFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def cmd_load_sample(a) -> int:
    if a.db.exists():
        print(f"{a.db} already exists. Nothing changed. (Delete it yourself first if you want a fresh sample.)")
        return 1
    counts = import_file(connect(a.db), load_file(a.file), origin=str(a.file))
    print(f"Loaded SYNTHETIC sample into {a.db}: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    return 0


def cmd_show(a) -> int:
    conn = connect(a.db)
    for b in conn.execute("SELECT * FROM books ORDER BY kind, book_id"):
        cash = f" · virtual cash {format_inr(b['virtual_cash_paise'])}" if b["virtual_cash_paise"] is not None else ""
        print(f"\n[{b['kind'].upper()}] {b['name']} ({b['book_id']}){cash}")
        hs = holdings(conn, b["book_id"])
        if not hs:
            print("    no positions")
        for h in hs:
            avg = format_inr(h.average_cost_paise) if h.average_cost_paise is not None else "INCOMPLETE"
            print(f"    {h.name:<52} qty {str(h.quantity):>9}  cost {format_inr(h.cost_paise + h.fees_paise):>14}"
                  f"  avg {avg:>11}  lots {h.lots}  sector {h.sector or 'UNKNOWN'}")
    for w in conn.execute("SELECT * FROM watchlists"):
        print(f"\n[WATCHLIST] {w['name']} - tracked only, no quantity, no weight in any P&L")
        for r in watchlist_items(conn, w["watchlist_id"]):
            print(f"    {r['name']}")
    print("\nMarket value: unavailable - no permitted price source yet (nothing is shown as live).")
    return 0


def cmd_import(a) -> int:
    """Import YOUR real records from a MANUAL file. Shows a preview; writes only with --yes."""
    data = load_file(a.file)
    if data.mode != "MANUAL":
        print(f"Refused: {a.file} is {data.mode}. Only MANUAL files go into your real records.")
        return 1
    print(f"Preview of {a.file} -> {a.db}")
    for i in data.instruments:
        print(f"  instrument {i.instrument_id}: {i.name} [{i.isin}] sector {i.sector or 'UNKNOWN'}")
    for b in data.books:
        print(f"  book {b.book_id}: {b.name} ({b.kind})")
    for lot in data.lots:
        print(f"  lot {lot.lot_id}: {lot.quantity} x {lot.instrument_id} into {lot.book_id}, "
              f"cost {format_inr(lot.cost_paise)} + fees {format_inr(lot.fees_paise)}, "
              f"bought {lot.acquired_on or 'date unknown'}{'' if lot.basis_complete else ' (INCOMPLETE basis)'}")
    for w in data.watchlists:
        print(f"  watchlist {w.watchlist_id}: {w.name} ({len(w.instrument_ids)} items)")
    if not a.yes:
        print("\nNothing written. Check the preview, then run the same command with --yes.")
        return 0
    try:
        counts = import_file(connect(a.db), data, origin=str(a.file))
    except sqlite3.IntegrityError as exc:
        print(f"Refused, nothing written: {exc}")
        return 1
    print("Imported: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    return 0


def cmd_resolve(a) -> int:
    iid = resolve_symbol(connect(a.db), a.exchange, a.symbol, a.on)
    print(f"{a.exchange}:{a.symbol.upper()} on {a.on}: {iid or 'no instrument had this symbol on that date'}")
    return 0 if iid else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-portfolio", description="Portfolio records (private, local)")
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("load-sample", help="load the SYNTHETIC sample into a new database")
    c.add_argument("--file", type=Path, default=SAMPLE)
    c.set_defaults(func=cmd_load_sample)
    sub.add_parser("show", help="books, holdings and watchlists").set_defaults(func=cmd_show)
    c = sub.add_parser("import", help="import YOUR records from a MANUAL file (preview first)")
    c.add_argument("file", type=Path)
    c.add_argument("--yes", action="store_true", help="actually write after checking the preview")
    c.set_defaults(func=cmd_import)
    c = sub.add_parser("resolve", help="which instrument had a symbol on a date")
    c.add_argument("exchange", choices=("NSE", "BSE"))
    c.add_argument("symbol")
    c.add_argument("--on", type=date.fromisoformat, default=date.today())
    c.set_defaults(func=cmd_resolve)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.cmd == "import" and args.db == DEFAULT_DB:
        args.db = REAL_DB  # real records never go into the demo database
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
