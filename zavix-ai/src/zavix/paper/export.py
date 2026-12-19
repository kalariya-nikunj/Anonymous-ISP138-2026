"""CSV exports (open in Excel) of a practice book and of the real-holdings record. Written only to data\\exports\\.

Amounts are written in rupees with two decimals (exact, from paise) plus the raw paise, so nothing is rounded twice.
"""

from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from . import engine as E

ROOT = Path(__file__).resolve().parents[3]
EXPORTS = ROOT / "data" / "exports"


def rupees(paise: int | None) -> str:
    return "" if paise is None else str((Decimal(paise) / 100).quantize(Decimal("0.01")))


def _write(path: Path, header: list[str], rows: list[list]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel shows ₹ and Indian names correctly
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return path


def export_book(conn, book: str, market: E.Market, out_dir: Path | None = None) -> list[Path]:
    s = E.settings(conn, book)
    out = (out_dir or EXPORTS) / f"{book}-{datetime.now():%Y%m%d-%H%M%S}"
    files = []
    day = s["sim_date"]
    pos = []
    for iid, (free, res) in sorted(E.positions(conn, book).items()):
        bar = market.last_bar(iid, day) if day else None
        lots = conn.execute("SELECT COALESCE(SUM(cost_paise),0) FROM paper_lots WHERE book_id=? AND epoch=? AND "
                            "instrument_id=? AND qty_open>0", (book, s["epoch"], iid)).fetchone()[0]
        value = bar.close * (free + res) if bar else None
        pos.append([iid, free + res, res, rupees(bar.close) if bar else "", bar.date if bar else "", rupees(value),
                    rupees(lots), rupees(value - lots) if value is not None else "", market.mode])
    files.append(_write(out / "positions.csv", ["instrument", "units", "set_aside_for_sells", "last_close_rupees",
                                                "price_date", "value_rupees", "cost_incl_fees_rupees",
                                                "unrealised_pnl_rupees", "price_mode"], pos))
    orders = [[o["order_id"], o["placed_sim_date"], o["instrument_id"], o["side"], o["type"], o["validity"], o["qty"],
               rupees(o["limit_paise"]), rupees(o["trigger_paise"]), o["trail_pct"] or "", o["status"], o["filled_qty"],
               o["reason"]]
              for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? ORDER BY order_id", (book, s["epoch"]))]
    files.append(_write(out / "orders.csv", ["order_id", "placed_on", "instrument", "side", "type", "validity", "qty",
                                             "limit_rupees", "trigger_rupees", "trail_pct", "status", "filled_qty",
                                             "reason"], orders))
    fills = [[f["fill_id"], f["order_id"], f["sim_date"], f["qty"], rupees(f["price_paise"]), rupees(f["fees_paise"]),
              rupees(f["qty"] * f["price_paise"]), f["note"]]
             for f in conn.execute("SELECT f.* FROM fills f JOIN orders o ON o.order_id=f.order_id WHERE o.book_id=? "
                                   "AND o.epoch=? ORDER BY f.fill_id", (book, s["epoch"]))]
    files.append(_write(out / "fills.csv", ["fill_id", "order_id", "date", "qty", "price_rupees", "fees_rupees",
                                            "value_rupees", "note"], fills))
    free, res = E.cash(conn, book)
    files.append(_write(out / "summary.csv", ["field", "value"], [
        ["book", book], ["kind", E.book_kind(conn, book)], ["replay_date", day or ""], ["free_cash_rupees", rupees(free)],
        ["set_aside_rupees", rupees(res)], ["book_value_rupees", rupees(E.equity(conn, book, market, day)) if day else ""],
        ["price_mode", market.mode], ["reconciled", "yes" if not E.reconcile(conn, book) else "NO"],
        ["note", "VIRTUAL money. Fills are modelled from daily bars, not real executions."]]))
    return files


def export_holdings(conn, out_dir: Path | None = None) -> Path:
    rows = [[r["book_id"], r["lot_id"], r["instrument_id"], r["name"], r["isin"], r["sector"] or "unknown",
             r["acquired_on"] or "", r["quantity"], rupees(r["cost_paise"]), rupees(r["fees_paise"]),
             "yes" if r["basis_complete"] else "no", r["source"]]
            for r in conn.execute("""SELECT l.*, i.name, i.isin, i.sector FROM lots l JOIN instruments i
                                     ON i.instrument_id=l.instrument_id ORDER BY l.book_id, l.acquired_on""")]
    return _write((out_dir or EXPORTS) / f"holdings-{datetime.now():%Y%m%d-%H%M%S}.csv",
                  ["book", "lot", "instrument", "name", "isin", "sector", "bought_on", "quantity", "cost_rupees",
                   "fees_rupees", "cost_complete", "source"], rows)
