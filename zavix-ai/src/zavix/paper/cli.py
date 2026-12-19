"""Command line for paper trading (virtual money only).

  .\\.venv\\Scripts\\zavix-paper demo
  .\\.venv\\Scripts\\zavix-paper setup PAPER-1 --start 2026-09-28
  .\\.venv\\Scripts\\zavix-paper order PAPER-1 buy ZX-UPSTREAM 100 --key my-first-order
  .\\.venv\\Scripts\\zavix-paper step PAPER-1 --until 2026-10-05
  .\\.venv\\Scripts\\zavix-paper status PAPER-1
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from zavix.core.money import format_inr
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect, import_file

from zavix.agents.technical import cli as technical_cli
from zavix.agents.technical.models import load_file as load_bars

from . import engine as E
from .rules import load_config, to_paise

ROOT = Path(__file__).resolve().parents[3]
DEMO_DB = ROOT / "data" / "demo" / "paper_demo.db"
BACKUPS = ROOT / "data" / "backups"


def open_db(path: Path):
    conn = connect(path)
    E.init(conn)
    return conn


def status_text(conn, book: str, market: E.Market) -> str:
    s = E.settings(conn, book)
    day = s["sim_date"] or "-"
    free, res = E.cash(conn, book)
    L = [f"[{E.book_kind(conn, book).upper()}] {book} · replay date {day} · mode {s['mode']} · kill switch "
         f"{'ON' if s['kill_switch'] else 'off'} · VIRTUAL MONEY ONLY",
         f"  cash {format_inr(free)} free + {format_inr(res)} set aside for orders"]
    for iid, (f, r) in sorted(E.positions(conn, book).items()):
        bar = market.last_bar(iid, day) if s["sim_date"] else None
        val = f" ≈ {format_inr(bar.close * (f + r))} at ₹{bar.close / 100:,.2f} ({bar.date} close, {market.mode})" if bar else ""
        L.append(f"  {iid}: {f + r} units ({r} set aside for sell orders){val}")
    if s["sim_date"]:
        L.append(f"  book value {format_inr(E.equity(conn, book, market, day))} (modelled; prices are {market.mode})")
    for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? ORDER BY order_id DESC LIMIT 8",
                          (book, s["epoch"])):
        L.append(f"  order {o['order_id']}: {o['side']} {o['qty']} {o['instrument_id']} {o['type']} -> {o['status']}"
                 f" ({o['filled_qty']} filled){' - ' + o['reason'] if o['reason'] else ''}")
    problems = E.reconcile(conn, book)
    L.append("  reconcile: " + ("OK" if not problems else "PROBLEMS: " + "; ".join(problems)))
    return "\n".join(L)


def _market(a) -> E.Market:
    return E.market_from(load_bars(a.bars))


def run_demo(db: Path, out=print) -> list[str]:
    """One fictional autumn on the synthetic data, exercising every rule. Returns the problems found (should be none)."""
    db.parent.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    conn = open_db(db)
    import_file(conn, portfolio_cli.load_file(portfolio_cli.SAMPLE), origin="demo")
    cfg, market = load_config(), E.market_from(load_bars(technical_cli.FIXTURE))
    B = "PAPER-1"
    E.ensure_paper_book(conn, B, cfg, "2026-09-28")
    out("== Setup: PAPER-1 with ₹10,00,000 virtual cash, replay date 2026-09-28 (synthetic bars)")

    def try_(label, fn):
        try:
            r = fn()
            out(f"   {label}: OK" + (f" (order {r['order_id']}, {r['status']})" if r is not None and "order_id" in r.keys() else ""))
            return r
        except E.PaperError as e:
            out(f"   {label}: REFUSED - {e}")

    R = E.OrderRequest
    out("\n== Orders")
    first = try_("market buy 100 ZX-UPSTREAM", lambda: E.place(conn, B, R("k1", "ZX-UPSTREAM", "buy", "market", 100, validity="gtc"), market, cfg))
    again = E.place(conn, B, R("k1", "ZX-UPSTREAM", "buy", "market", 100, validity="gtc"), market, cfg)
    out(f"   same request sent twice: returns order {again['order_id']} again (no duplicate)")
    try_("buy 200 ZX-SPLITCO before its 1:5 split", lambda: E.place(conn, B, R("k2", "ZX-SPLITCO", "buy", "market", 200, validity="gtc"), market, cfg))
    try_("buy 400 ZX-TROUBLED", lambda: E.place(conn, B, R("k3", "ZX-TROUBLED", "buy", "market", 400, validity="gtc"), market, cfg))
    try_("order on the MANUAL book", lambda: E.place(conn, "MANUAL-1", R("x", "ZX-PAINTS", "buy", "market", 1), market, cfg))
    try_("buy ₹3 lakh of ZX-PAINTS (over the 20% size limit)", lambda: E.place(conn, B, R("k4", "ZX-PAINTS", "buy", "market", 130), market, cfg))
    try_("limit price off the ₹0.05 tick", lambda: E.place(conn, B, R("k5", "ZX-PAINTS", "buy", "limit", 1, limit_paise=230001), market, cfg))
    try_("automatic mode", lambda: E.set_mode(conn, B, "automatic"))

    out("\n== Replay to 2026-10-02")
    for line in E.step(conn, B, "2026-10-02", market, cfg):
        out("   " + line)
    t = market.last_bar("ZX-TROUBLED", "2026-10-02").close
    out("\n== Protective orders")
    try_(f"stop-loss sell 400 ZX-TROUBLED, trigger ₹{t * 0.9 / 100:,.2f}",
         lambda: E.place(conn, B, R("k6", "ZX-TROUBLED", "sell", "stop", 400, trigger_paise=(int(t * 0.9) // 5) * 5, validity="gtc"), market, cfg))
    try_("sell 60 ZX-UPSTREAM", lambda: E.place(conn, B, R("k7", "ZX-UPSTREAM", "sell", "limit", 60, limit_paise=99995, validity="gtc"), market, cfg))
    try_("sell another 60 ZX-UPSTREAM (only 40 left unreserved)", lambda: E.place(conn, B, R("k8", "ZX-UPSTREAM", "sell", "market", 60), market, cfg))

    out("\n== Approval mode (human intervention)")
    E.set_mode(conn, B, "approval")
    w = try_("buy 10 ZX-PAINTS in approval mode", lambda: E.place(conn, B, R("k9", "ZX-PAINTS", "buy", "market", 10), market, cfg))
    try_("you approve it", lambda: E.approve(conn, B, w["order_id"], market, cfg))
    E.set_mode(conn, B, "manual")

    out("\n== Replay to 2026-12-17 (split on 15 Oct, crash on 20 Nov)")
    for line in E.step(conn, B, "2026-12-17", market, cfg):
        if any(k in line for k in ("FILLED", "TRIGGERED", "split", "locked", "cancelled")):
            out("   " + line)

    out("\n== Kill switch")
    n = E.kill_switch(conn, B, True)
    out(f"   ON: {n} open order(s) cancelled")
    try_("new order with the kill switch on", lambda: E.place(conn, B, R("k10", "ZX-PAINTS", "buy", "market", 1), market, cfg))
    E.kill_switch(conn, B, False)

    out("\n== Status\n" + status_text(conn, B, market))

    out("\n== Clone of the manual book (copied once at original cost)")
    manual_lots = conn.execute("SELECT COUNT(*) FROM lots WHERE book_id='MANUAL-1'").fetchone()[0]
    E.clone_manual_book(conn, "MANUAL-1", "CLONE-1", "Practice copy of my holdings", 0, cfg, "2026-12-17", market)
    out("   " + E.settings(conn, "CLONE-1")["snapshot_note"])
    out("\n== Reset PAPER-1 only")
    E.reset_book(conn, B, cfg)
    out(status_text(conn, B, market).splitlines()[1])
    unchanged = conn.execute("SELECT COUNT(*) FROM lots WHERE book_id='MANUAL-1'").fetchone()[0] == manual_lots
    out(f"   manual book untouched: {unchanged}; clone untouched: {bool(E.positions(conn, 'CLONE-1'))}")

    out("\n== Backup, restore and reconcile")
    copy = E.backup(conn, db.with_name("paper_demo_backup.db"))
    restored = db.with_name("paper_demo_restored.db")
    if restored.exists():
        restored.unlink()
    E.restore(copy, restored)
    rconn = open_db(restored)
    problems = []
    for book in ("PAPER-1", "CLONE-1"):
        for c, where in ((conn, "live"), (rconn, "restored")):
            p = E.reconcile(c, book)
            problems += [f"{where} {book}: {x}" for x in p]
    rconn.close()
    out("   reconcile live + restored copies: " + ("OK" if not problems else "; ".join(problems)))
    return problems


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-paper", description="Paper trading with VIRTUAL money only")
    p.add_argument("--db", type=Path, default=portfolio_cli.DEFAULT_DB)
    p.add_argument("--bars", type=Path, default=technical_cli.FIXTURE)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="replay a fictional autumn on a separate demo database")
    c = sub.add_parser("setup", help="prepare a paper book"); c.add_argument("book"); c.add_argument("--start", required=True)
    c = sub.add_parser("create", help="new paper book"); c.add_argument("book"); c.add_argument("name")
    c.add_argument("--cash", required=True, help="virtual rupees"); c.add_argument("--start", required=True)
    c = sub.add_parser("clone", help="practice copy of a manual book"); c.add_argument("parent"); c.add_argument("book")
    c.add_argument("--date", required=True); c.add_argument("--cash", default="0")
    c = sub.add_parser("order", help="place an order"); c.add_argument("book"); c.add_argument("side")
    c.add_argument("instrument"); c.add_argument("qty", type=int)
    c.add_argument("--type", default="market", choices=["market", "limit", "stop", "stop_limit", "trailing"])
    c.add_argument("--limit"); c.add_argument("--trigger"); c.add_argument("--trail-pct")
    c.add_argument("--validity", default="day", choices=["day", "gtc"]); c.add_argument("--key", required=True,
                                                                                      help="unique request key (repeats are ignored)")
    for name in ("approve", "cancel"):
        c = sub.add_parser(name); c.add_argument("book"); c.add_argument("order_id", type=int)
    c = sub.add_parser("step", help="replay trading days"); c.add_argument("book"); c.add_argument("--until", required=True)
    c = sub.add_parser("status"); c.add_argument("book")
    c = sub.add_parser("mode"); c.add_argument("book"); c.add_argument("mode")
    c = sub.add_parser("kill"); c.add_argument("book"); c.add_argument("state", choices=["on", "off"])
    c = sub.add_parser("reset", help="restart ONE paper book"); c.add_argument("book")
    c.add_argument("--yes", action="store_true")
    c = sub.add_parser("reconcile"); c.add_argument("book")
    sub.add_parser("backup")
    c = sub.add_parser("export", help="CSV files (open in Excel) of a practice book, or --holdings for real holdings")
    c.add_argument("book", nargs="?")
    c.add_argument("--holdings", action="store_true")
    c = sub.add_parser("restore"); c.add_argument("file", type=Path); c.add_argument("--overwrite", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = build_parser().parse_args(argv)
    if a.cmd == "demo":
        return 1 if run_demo(DEMO_DB) else 0
    if a.cmd == "restore":
        E.restore(a.file, a.db, a.overwrite)
        print(f"Restored {a.file} -> {a.db}")
        return 0
    conn, cfg = open_db(a.db), load_config()
    try:
        if a.cmd == "backup":
            from datetime import datetime
            dest = BACKUPS / f"{a.db.stem}-{datetime.now():%Y%m%d-%H%M%S}.db"
            print(f"Backup written: {E.backup(conn, dest)} (not encrypted - keep it on this computer)")
        elif a.cmd == "export":
            from .export import export_book, export_holdings
            if a.holdings:
                print(f"Written: {export_holdings(conn)}")
            elif a.book:
                for f in export_book(conn, a.book, _market(a)):
                    print(f"Written: {f}")
            else:
                print("Give a practice book, e.g. PAPER-1, or --holdings"); return 1
        elif a.cmd == "setup":
            E.ensure_paper_book(conn, a.book, cfg, a.start); print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "create":
            E.create_paper_book(conn, a.book, a.name, to_paise(Decimal(a.cash)), cfg, a.start); print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "clone":
            E.clone_manual_book(conn, a.parent, a.book, f"Practice copy of {a.parent}", to_paise(Decimal(a.cash)), cfg, a.date, _market(a))
            print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "order":
            req = E.OrderRequest(a.key, a.instrument, a.side, a.type, a.qty,
                                 to_paise(Decimal(a.limit)) if a.limit else None,
                                 to_paise(Decimal(a.trigger)) if a.trigger else None,
                                 Decimal(a.trail_pct) if a.trail_pct else None, a.validity)
            o = E.place(conn, a.book, req, _market(a), cfg)
            print(f"Order {o['order_id']}: {o['status']}")
        elif a.cmd == "approve":
            print(f"Order {E.approve(conn, a.book, a.order_id, _market(a), cfg)['order_id']} approved")
        elif a.cmd == "cancel":
            E.cancel(conn, a.book, a.order_id); print("Cancelled")
        elif a.cmd == "step":
            for line in E.step(conn, a.book, a.until, _market(a), cfg):
                print(line)
            print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "status":
            print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "mode":
            E.set_mode(conn, a.book, a.mode); print(f"{a.book} mode: {a.mode}")
        elif a.cmd == "kill":
            print(f"Kill switch {a.state}: {E.kill_switch(conn, a.book, a.state == 'on')} order(s) cancelled")
        elif a.cmd == "reset":
            if not a.yes:
                print(f"This restarts {a.book} only (history kept). Run again with --yes to confirm."); return 1
            E.reset_book(conn, a.book, cfg); print(status_text(conn, a.book, _market(a)))
        elif a.cmd == "reconcile":
            p = E.reconcile(conn, a.book); print("OK" if not p else "\n".join(p)); return 1 if p else 0
    except E.PaperError as e:
        print(f"Refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
