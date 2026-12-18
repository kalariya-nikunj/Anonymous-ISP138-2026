"""End-of-day prices from Tej HQ.

  .\\.venv\\Scripts\\zavix-prices sync --symbols RELIANCE TCS INFY
  .\\.venv\\Scripts\\zavix-prices sync --portfolio-db data\\portfolio.db     (your holdings + watchlist)
  .\\.venv\\Scripts\\zavix-prices status --symbols RELIANCE TCS INFY
  .\\.venv\\Scripts\\zavix-prices export --symbols RELIANCE TCS INFY

Prices are END OF DAY (Tej HQ refreshes at 18:30 IST, retry 21:30). Stored in data\\market.db; exports go to
data\\market\\ for zavix-risk, zavix-technical, zavix-paper, zavix-brief and zavix-web.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from zavix.core.timeutil import IST
from zavix.portfolio.store import connect as connect_portfolio

from . import store
from .tejhq import Client

ROOT = Path(__file__).resolve().parents[3]
MARKET_DB = ROOT / "data" / "market.db"
EXPORT_DIR = ROOT / "data" / "market"


def symbols_from_portfolio(db: Path, on: date) -> dict[str, tuple[str, str, str]]:
    """instrument_id -> (NSE, current symbol, name) for everything held or watched, using dated listings."""
    conn = connect_portfolio(db)
    ids = {r[0] for r in conn.execute("SELECT DISTINCT instrument_id FROM lots")}
    ids |= {r[0] for r in conn.execute("SELECT instrument_id FROM watchlist_items")}
    out = {}
    for iid in sorted(ids):
        row = conn.execute("""SELECT l.symbol, i.name FROM listings l JOIN instruments i ON i.instrument_id=l.instrument_id
                              WHERE l.instrument_id=? AND l.exchange='NSE' AND l.effective_from<=?
                              AND (l.effective_to IS NULL OR l.effective_to>?)""",
                           (iid, on.isoformat(), on.isoformat())).fetchone()
        if row:
            out[iid] = ("NSE", row["symbol"], row["name"])
    return out


def resolve(a, today: date) -> dict[str, tuple[str, str, str]]:
    if a.symbols:
        return {f"NSE:{s.upper()}": ("NSE", s.upper(), s.upper()) for s in a.symbols}
    if a.portfolio_db:
        found = symbols_from_portfolio(a.portfolio_db, today)
        if not found:
            raise SystemExit("No NSE-listed holdings or watchlist items in that portfolio database.")
        return found
    raise SystemExit("Give --symbols or --portfolio-db.")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="zavix-prices", description="End-of-day prices from Tej HQ (not live)")
    p.add_argument("cmd", choices=["sync", "status", "export"])
    p.add_argument("--symbols", nargs="+", help="NSE symbols, e.g. RELIANCE TCS")
    p.add_argument("--portfolio-db", type=Path, help="use the NSE symbols of your holdings and watchlist")
    p.add_argument("--db", type=Path, default=MARKET_DB)
    p.add_argument("--out", type=Path, default=EXPORT_DIR)
    a = p.parse_args(argv)
    today = datetime.now(IST).date()
    wanted = resolve(a, today)
    conn = store.connect(a.db)
    pairs = [(ex, sym) for ex, sym, _ in wanted.values()]

    if a.cmd == "sync":
        client = Client()
        print(f"Fetching end-of-day prices from Tej HQ for {len(pairs)} symbol(s) (about 2 seconds between calls)...")
        failed = 0
        for r in store.sync(conn, client, pairs, today):
            if r.status == "ok":
                print(f"  {r.symbol:<14} ok      +{r.new_days} new day(s), {r.revised_days} corrected · latest {r.last_date}")
            else:
                failed += 1
                print(f"  {r.symbol:<14} FAILED  {r.message} · kept stored data up to {r.last_date or 'none'}")
        print(f"{client.calls} request(s) used (keyless limit: 500 a day).")
        if failed:
            print("Some symbols failed. Stored prices are still used and will show as STALE when too old; "
                  "you can also give prices by hand in a MANUAL price file.")
        return 1 if failed == len(pairs) else 0
    if a.cmd == "status":
        for s in store.status(conn, pairs, today):
            flag = "STALE" if s["stale"] else "ok"
            print(f"  {s['symbol']:<14} latest {s['last_date']:<10} {flag:<5} last sync {s['last_sync']} ({s['last_status']})"
                  + (f" - {s['message']}" if s["message"] else ""))
        return 0
    res = store.export(conn, wanted, a.out)
    print(f"Exported END OF DAY data for {res.instruments} instrument(s): {res.bars} daily bars, {res.actions} split/bonus "
          f"record(s).\n  prices: {res.prices_file}\n  bars:   {res.bars_file}")
    for m in res.missing:
        print(f"  no stored prices for {m} - run sync first")
    for u in res.unreadable_actions:
        print(f"  ⚠ corporate action not applied (record unclear, check it): {u}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
