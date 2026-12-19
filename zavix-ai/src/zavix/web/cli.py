"""Start the local website.

  .\\.venv\\Scripts\\zavix-web --demo        (synthetic sample data; practice trading on synthetic bars)
  .\\.venv\\Scripts\\zavix-web               (your real records: data\\portfolio.db + Tej HQ end-of-day prices)
  .\\.venv\\Scripts\\zavix-web --read-only   (no changes possible from the website)

Then open http://127.0.0.1:8765 in your browser. Stop with Ctrl+C.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso
from zavix.agents.technical import cli as technical_cli
from zavix.briefing import cli as briefing_cli
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.prices import cli as prices_cli

from .actions import Workspace
from .server import HOST, Api, make_server
from .viewmodel import load_web_config


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-web", description="Local website (this computer only)")
    p.add_argument("--demo", action="store_true", help="synthetic sample data")
    p.add_argument("--lab-dir", type=Path, default=None, help="with --demo: keep the synthetic dataset in this folder (default data/lab)")
    p.add_argument("--read-only", action="store_true", help="turn off every change from the website")
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--as-of", default=None)
    p.add_argument("--events-db", type=Path, default=briefing_cli.LIVE_EVENTS_DB)
    p.add_argument("--signals", type=Path, action="append")
    p.add_argument("--portfolio-db", type=Path, default=portfolio_cli.REAL_DB)
    p.add_argument("--prices", type=Path, default=prices_cli.EXPORT_DIR / "prices_eod.json")
    p.add_argument("--bars", type=Path, default=prices_cli.EXPORT_DIR / "bars_eod.json")
    p.add_argument("--fundamentals", type=Path, default=None)
    p.add_argument("--ipos", type=Path, default=None)
    return p


def _manual_book(db: Path) -> str | None:
    if not db.exists():
        return None
    conn = connect_portfolio(db)
    try:
        row = conn.execute("SELECT book_id FROM books WHERE kind='manual' ORDER BY book_id").fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def real_briefing(a):
    """Your own data. The portfolio part is included once you have holdings and a price file."""
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    book = _manual_book(a.portfolio_db)
    with_portfolio = book is not None and a.prices.exists()
    return run(BriefingInputs(as_of=as_of, events_db=a.events_db, signal_files=a.signals or [],
                              portfolio_db=a.portfolio_db if with_portfolio else None,
                              book=book if with_portfolio else None, prices=a.prices if with_portfolio else None,
                              fundamentals=a.fundamentals, bars=a.bars if a.bars.exists() else None, ipos=a.ipos))


def sync_prices(db: Path) -> list[str]:
    """Fetch Tej HQ end-of-day prices for everything held or watched, then write the shared price files."""
    from zavix.prices import store
    from zavix.prices.tejhq import Client

    today = datetime.now(IST).date()
    wanted = prices_cli.symbols_from_portfolio(db, today)
    if not wanted:
        return ["No NSE-listed holdings or watchlist items yet - add some first."]
    conn = store.connect(prices_cli.MARKET_DB)
    try:
        lines = [f"{r.symbol}: {'ok, latest ' + str(r.last_date) if r.status == 'ok' else 'FAILED - ' + r.message}"
                 for r in store.sync(conn, Client(), [(ex, s) for ex, s, _ in wanted.values()], today)]
        res = store.export(conn, wanted, prices_cli.EXPORT_DIR)
        lines.append(f"Exported {res.instruments} instrument(s), {res.bars} daily bars (END OF DAY).")
        lines += [f"Corporate action not applied (unclear record, check it): {u}" for u in res.unreadable_actions]
        return lines
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = build_parser().parse_args(argv)
    config = load_web_config()
    port = a.port or int(config.get("port", 8765))
    print("Preparing the briefing (all agents, reviewed)...")
    lab = None
    if a.demo:  # the synthetic 50-stock market, editable in the data lab
        from zavix.lab import Lab
        lab = Lab(a.lab_dir) if a.lab_dir else Lab()
        rebuild = lab.briefing
        db, bars = lab.portfolio_db(), lab.path("bars")
    else:
        rebuild = lambda: real_briefing(a)  # noqa: E731
        db, bars = a.portfolio_db, a.bars
    b = rebuild()
    api = Api(b, config, paper_db=db, rebuild=rebuild)
    api.lab = lab
    if not a.read_only:
        api.attach(Workspace(db, bars, demo=a.demo, refresh=api.refresh, sync_prices=None if a.demo else sync_prices))
    server = make_server(api, port)
    mode = "read-only" if a.read_only else "practice trading on (virtual money only)"
    print(f"Zavix AI is running at http://{HOST}:{server.server_address[1]}  ({mode}; this computer only; Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
