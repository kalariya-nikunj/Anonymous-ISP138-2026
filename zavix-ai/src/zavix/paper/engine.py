"""Paper-trading engine on top of the portfolio database.

Ledger: every movement is a journal entry whose postings sum to zero for each asset ("INR" in paise, or an
instrument id in units). Book accounts: cash, cash_reserved, pos:<id>, pos_reserved:<id>. Counterparties:
capital (virtual deposits / clone openings), market (the other side of fills), fees, corporate_action.
Balances are always computed from postings, so they can be reconciled at any time.
"""

from __future__ import annotations

import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from zavix.agents.technical.models import BarsFile
from zavix.core.money import format_inr

from . import rules
from .rules import Bar, OrderView

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_settings (
    book_id TEXT PRIMARY KEY REFERENCES books(book_id),
    mode TEXT NOT NULL CHECK (mode IN ('manual', 'approval')),
    kill_switch INTEGER NOT NULL DEFAULT 0,
    epoch INTEGER NOT NULL DEFAULT 1,
    sim_date TEXT,
    max_order_pct TEXT NOT NULL,
    max_position_pct TEXT NOT NULL,
    snapshot_note TEXT
);
CREATE TABLE IF NOT EXISTS journal (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL REFERENCES books(book_id),
    epoch INTEGER NOT NULL,
    sim_date TEXT,
    kind TEXT NOT NULL,
    memo TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    posting_id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER NOT NULL REFERENCES journal(entry_id),
    account TEXT NOT NULL,
    asset TEXT NOT NULL,
    amount INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL REFERENCES books(book_id),
    epoch INTEGER NOT NULL,
    request_key TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    type TEXT NOT NULL CHECK (type IN ('market', 'limit', 'stop', 'stop_limit', 'trailing')),
    validity TEXT NOT NULL CHECK (validity IN ('day', 'gtc')),
    qty INTEGER NOT NULL CHECK (qty > 0),
    limit_paise INTEGER,
    trigger_paise INTEGER,
    trail_pct TEXT,
    trail_ref INTEGER,
    triggered INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    filled_qty INTEGER NOT NULL DEFAULT 0,
    reserved_cash INTEGER NOT NULL DEFAULT 0,
    reserved_qty INTEGER NOT NULL DEFAULT 0,
    placed_sim_date TEXT,
    reason TEXT NOT NULL DEFAULT '',
    UNIQUE (book_id, epoch, request_key)
);
CREATE TRIGGER IF NOT EXISTS orders_never_on_manual_books
BEFORE INSERT ON orders
WHEN (SELECT kind FROM books WHERE book_id = NEW.book_id) NOT IN ('paper', 'clone')
BEGIN
    SELECT RAISE(ABORT, 'paper orders can only target paper or clone books, never a manual (real) book');
END;
CREATE TABLE IF NOT EXISTS fills (
    fill_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    sim_date TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price_paise INTEGER NOT NULL,
    fees_paise INTEGER NOT NULL,
    note TEXT NOT NULL,
    entry_id INTEGER NOT NULL REFERENCES journal(entry_id)
);
CREATE TABLE IF NOT EXISTS paper_lots (
    lot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL REFERENCES books(book_id),
    epoch INTEGER NOT NULL,
    instrument_id TEXT NOT NULL,
    qty_open INTEGER NOT NULL CHECK (qty_open >= 0),
    cost_paise INTEGER NOT NULL,          -- cost of the units still open, incl. buy fees
    acquired TEXT,
    source TEXT NOT NULL,
    basis_complete INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS paper_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL,
    sim_date TEXT,
    kind TEXT NOT NULL,
    message TEXT NOT NULL
);
"""

OPEN_STATES = ("open", "triggered", "partially_filled")


class PaperError(ValueError):
    """An order or action was refused; the message says why in plain words."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


# ---------------------------------------------------------------- market data (daily bars)

@dataclass
class Market:
    bars: dict[str, dict[str, Bar]]  # instrument -> date -> bar
    sessions: list[str]
    actions: list  # CorporateAction
    mode: str

    def last_bar(self, iid: str, on_or_before: str) -> Bar | None:
        days = [d for d in self.bars.get(iid, {}) if d <= on_or_before]
        return self.bars[iid][max(days)] if days else None


def market_from(data: BarsFile) -> Market:
    bands = {i.instrument_id: i.price_band_pct for i in data.instruments}
    by: dict[str, dict[str, Bar]] = {}
    latest: dict[tuple[str, str], tuple] = {}
    for b in data.bars:
        if not b.complete or b.shape_problem():
            continue
        key = (b.instrument_id, b.session_date.isoformat())
        if key not in latest or b.received_at > latest[key][0]:
            latest[key] = (b.received_at, b)
    for (iid, d), (_, b) in sorted(latest.items()):
        by.setdefault(iid, {})[d] = Bar(d, rules.to_paise(b.open), rules.to_paise(b.high), rules.to_paise(b.low),
                                        rules.to_paise(b.close), b.volume, band_pct=bands.get(iid))
    for iid, days in by.items():
        prev = None
        for d in sorted(days):
            days[d].prev_close = prev
            prev = days[d].close
    sessions = sorted({d for days in by.values() for d in days})
    return Market(by, sessions, list(data.actions), data.mode)


# ---------------------------------------------------------------- ledger

def post(conn, book: str, kind: str, memo: str, lines: list[tuple[str, str, int]], sim_date: str | None) -> int:
    """Write one balanced journal entry. Refuses anything that does not sum to zero per asset."""
    totals: dict[str, int] = {}
    for _, asset, amount in lines:
        totals[asset] = totals.get(asset, 0) + amount
    if any(totals.values()):
        raise PaperError(f"unbalanced journal entry refused: {totals}")
    epoch = settings(conn, book)["epoch"]
    eid = conn.execute("INSERT INTO journal (book_id, epoch, sim_date, kind, memo, created_at) VALUES (?,?,?,?,?,?)",
                       (book, epoch, sim_date, kind, memo, _now())).lastrowid
    conn.executemany("INSERT INTO postings (entry_id, account, asset, amount) VALUES (?,?,?,?)",
                     [(eid, a, s, amt) for a, s, amt in lines if amt])
    return eid


def balances(conn, book: str) -> dict[tuple[str, str], int]:
    epoch = settings(conn, book)["epoch"]
    rows = conn.execute("""SELECT p.account, p.asset, SUM(p.amount) FROM postings p JOIN journal j
                           ON j.entry_id = p.entry_id WHERE j.book_id=? AND j.epoch=? GROUP BY p.account, p.asset""",
                        (book, epoch)).fetchall()
    return {(r[0], r[1]): r[2] for r in rows}


def cash(conn, book: str) -> tuple[int, int]:
    b = balances(conn, book)
    return b.get(("cash", "INR"), 0), b.get(("cash_reserved", "INR"), 0)


def positions(conn, book: str) -> dict[str, tuple[int, int]]:
    """instrument -> (free units, reserved units)"""
    out: dict[str, list[int]] = {}
    for (acct, asset), amt in balances(conn, book).items():
        if acct.startswith("pos:"):
            out.setdefault(asset, [0, 0])[0] += amt
        elif acct.startswith("pos_reserved:"):
            out.setdefault(asset, [0, 0])[1] += amt
    return {k: (v[0], v[1]) for k, v in out.items() if v[0] or v[1]}


def event(conn, book: str, sim_date: str | None, kind: str, message: str) -> None:
    conn.execute("INSERT INTO paper_events (book_id, sim_date, kind, message) VALUES (?,?,?,?)",
                 (book, sim_date, kind, message))


# ---------------------------------------------------------------- books

def settings(conn, book: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM paper_settings WHERE book_id=?", (book,)).fetchone()
    if row is None:
        raise PaperError(f"{book} is not set up for paper trading")
    return row


def book_kind(conn, book: str) -> str:
    row = conn.execute("SELECT kind FROM books WHERE book_id=?", (book,)).fetchone()
    if row is None:
        raise PaperError(f"no book {book!r}")
    return row["kind"]


def ensure_paper_book(conn, book: str, cfg: dict, start_date: str | None = None) -> None:
    """Set up an existing paper book (e.g. the sample PAPER-1): settings plus the opening virtual deposit."""
    kind = book_kind(conn, book)
    if kind == "manual":
        raise PaperError("a manual book records real holdings; it cannot be used for paper trading")
    if conn.execute("SELECT 1 FROM paper_settings WHERE book_id=?", (book,)).fetchone():
        return
    sim = cfg["simulation"]
    with conn:
        conn.execute("INSERT INTO paper_settings (book_id, mode, sim_date, max_order_pct, max_position_pct) "
                     "VALUES (?,?,?,?,?)", (book, "manual", start_date, sim["default_max_order_pct"],
                                            sim["default_max_position_pct"]))
        if kind == "paper":
            deposit = conn.execute("SELECT virtual_cash_paise FROM books WHERE book_id=?", (book,)).fetchone()[0] or 0
            post(conn, book, "deposit", "opening virtual cash", [("cash", "INR", deposit), ("capital", "INR", -deposit)],
                 start_date)
            event(conn, book, start_date, "opened", f"virtual deposit {deposit} paise")


def create_paper_book(conn, book: str, name: str, cash_paise: int, cfg: dict, start_date: str | None) -> None:
    if cash_paise < 0:
        raise PaperError("virtual cash cannot be negative")
    with conn:
        conn.execute("INSERT INTO books VALUES (?,?,?,?,?)", (book, name, "paper", cash_paise, None))
    ensure_paper_book(conn, book, cfg, start_date)


def clone_manual_book(conn, parent: str, book: str, name: str, cash_paise: int, cfg: dict, snapshot_date: str,
                      market: Market) -> None:
    """Copy a manual book's lots ONCE, at their original basis, into an isolated practice book.
    Performance is measured from the snapshot valuation; the manual book is never touched again."""
    if book_kind(conn, parent) != "manual":
        raise PaperError("clones are made from a manual book")
    lots = conn.execute("SELECT * FROM lots WHERE book_id=?", (parent,)).fetchall()
    with conn:
        conn.execute("INSERT INTO books VALUES (?,?,?,?,?)", (book, name, "clone", None, parent))
        sim = cfg["simulation"]
        conn.execute("INSERT INTO paper_settings (book_id, mode, sim_date, max_order_pct, max_position_pct) "
                     "VALUES (?,?,?,?,?)", (book, "manual", snapshot_date, sim["default_max_order_pct"],
                                            sim["default_max_position_pct"]))
        lines, value, unpriced, skipped = [], 0, [], []
        for lot in lots:
            qty = Decimal(lot["quantity"])
            if qty != qty.to_integral_value():
                skipped.append(lot["instrument_id"])
                continue
            q = int(qty)
            lines += [(f"pos:{lot['instrument_id']}", lot["instrument_id"], q), ("capital", lot["instrument_id"], -q)]
            conn.execute("INSERT INTO paper_lots (book_id, epoch, instrument_id, qty_open, cost_paise, acquired, "
                         "source, basis_complete) VALUES (?,?,?,?,?,?,?,?)",
                         (book, 1, lot["instrument_id"], q, lot["cost_paise"] + lot["fees_paise"], lot["acquired_on"],
                          f"clone of {parent} lot {lot['lot_id']}", lot["basis_complete"]))
            bar = market.last_bar(lot["instrument_id"], snapshot_date)
            if bar:
                value += bar.close * q
            else:
                unpriced.append(lot["instrument_id"])
        if cash_paise:
            lines += [("cash", "INR", cash_paise), ("capital", "INR", -cash_paise)]
        post(conn, book, "clone_open", f"snapshot of {parent} on {snapshot_date}", lines, snapshot_date)
        note = f"snapshot of {parent} on {snapshot_date}: positions worth {format_inr(value)} at that day's closes"
        if unpriced:
            note += "; copied but not valued (no price data): " + ", ".join(unpriced)
        if skipped:
            note += "; not copied (fractional fund units can't be traded here): " + ", ".join(skipped)
        conn.execute("UPDATE paper_settings SET snapshot_note=? WHERE book_id=?", (note, book))
        event(conn, book, snapshot_date, "cloned", note)


def reset_book(conn, book: str, cfg: dict) -> None:
    """Start a paper book again. Only this book is affected; history is kept under the old epoch."""
    if book_kind(conn, book) != "paper":
        raise PaperError("only paper books can be reset (make a new clone instead of resetting one)")
    s = settings(conn, book)
    with conn:
        for o in conn.execute("SELECT order_id FROM orders WHERE book_id=? AND epoch=? AND status IN "
                              "('open','triggered','partially_filled','pending_approval')", (book, s["epoch"])):
            conn.execute("UPDATE orders SET status='cancelled', reason='book reset' WHERE order_id=?", (o[0],))
        conn.execute("UPDATE paper_settings SET epoch=epoch+1, kill_switch=0 WHERE book_id=?", (book,))
        deposit = conn.execute("SELECT virtual_cash_paise FROM books WHERE book_id=?", (book,)).fetchone()[0] or 0
        post(conn, book, "deposit", "virtual cash after reset", [("cash", "INR", deposit), ("capital", "INR", -deposit)],
             s["sim_date"])
        event(conn, book, s["sim_date"], "reset", f"book reset; new epoch {s['epoch'] + 1}")


def set_mode(conn, book: str, mode: str) -> None:
    if mode == "automatic":
        raise PaperError("automatic mode is not available: it needs a tested rule, loss limits and explicit "
                         "activation per book (blueprint), none of which exist yet")
    if mode not in ("manual", "approval"):
        raise PaperError("mode must be manual or approval")
    with conn:
        conn.execute("UPDATE paper_settings SET mode=? WHERE book_id=?", (mode, book))


def kill_switch(conn, book: str, on: bool) -> int:
    """On: cancel every open or waiting order and refuse new ones. Returns how many orders were cancelled."""
    s = settings(conn, book)
    n = 0
    with conn:
        conn.execute("UPDATE paper_settings SET kill_switch=? WHERE book_id=?", (int(on), book))
        if on:
            for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? AND status IN "
                                  "('open','triggered','partially_filled','pending_approval')",
                                  (book, s["epoch"])).fetchall():
                _release(conn, o, s["sim_date"], "cancelled", "kill switch")
                n += 1
        event(conn, book, s["sim_date"], "kill_switch", f"{'ON' if on else 'off'}; {n} order(s) cancelled")
    return n


# ---------------------------------------------------------------- valuation and limits

def equity(conn, book: str, market: Market, day: str) -> int:
    c, r = cash(conn, book)
    total = c + r
    for iid, (free, res) in positions(conn, book).items():
        bar = market.last_bar(iid, day)
        if bar:
            total += bar.close * (free + res)
    return total


def _check_limits(conn, book: str, market: Market, day: str, iid: str, side: str, qty: int, price: int,
                  stage: str) -> None:
    if side == "sell":
        return  # limits cap ADDED exposure; selling only reduces it and must never be blocked by them
    s = settings(conn, book)
    eq = equity(conn, book, market, day)
    if eq <= 0:
        raise PaperError("the book has no value to trade with")
    value = qty * price
    if stage == "placement" and Decimal(value) * 100 > Decimal(eq) * Decimal(s["max_order_pct"]):
        raise PaperError(f"order value is over {s['max_order_pct']}% of the book's value (size limit)")
    if side == "buy":  # always true here; kept explicit for readers
        free, res = positions(conn, book).get(iid, (0, 0))
        after = (free + res + qty) * price
        if Decimal(after) * 100 > Decimal(eq) * Decimal(s["max_position_pct"]):
            raise PaperError(f"position would exceed {s['max_position_pct']}% of the book's value (size limit)")


# ---------------------------------------------------------------- orders

@dataclass
class OrderRequest:
    request_key: str
    instrument_id: str
    side: str
    type: str
    qty: int
    limit_paise: int | None = None
    trigger_paise: int | None = None
    trail_pct: Decimal | None = None
    validity: str = "day"


def place(conn, book: str, req: OrderRequest, market: Market, cfg: dict) -> sqlite3.Row:
    """Validate and accept an order. The same request_key again returns the first order (no duplicate)."""
    kind = book_kind(conn, book)
    if kind == "manual":
        raise PaperError("paper orders can never target a manual book: it records real holdings")
    s = settings(conn, book)
    dup = conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? AND request_key=?",
                       (book, s["epoch"], req.request_key)).fetchone()
    if dup:
        return dup
    day = s["sim_date"]
    if day is None:
        raise PaperError("set the book's replay date first (step or create with a start date)")
    if s["kill_switch"]:
        raise PaperError("kill switch is ON for this book: no new orders")
    if req.side not in ("buy", "sell"):
        raise PaperError("side must be buy or sell")
    if req.type not in ("market", "limit", "stop", "stop_limit", "trailing"):
        raise PaperError(f"unsupported order type {req.type!r}")
    if not isinstance(req.qty, int) or req.qty <= 0:
        raise PaperError("quantity must be a whole number above zero")
    for name, v in (("limit", req.limit_paise), ("trigger", req.trigger_paise)):
        if v is not None and (v <= 0 or not rules.on_tick(v)):
            raise PaperError(f"{name} price must be positive and on the ₹0.05 tick")
    if req.type in ("limit", "stop_limit") and req.limit_paise is None:
        raise PaperError("this order type needs a limit price")
    if req.type in ("stop", "stop_limit") and req.trigger_paise is None:
        raise PaperError("this order type needs a trigger price")
    if req.type == "trailing" and (req.trail_pct is None or req.side != "sell" or not 0 < req.trail_pct < 50):
        raise PaperError("trailing stops are sell orders with a trail between 0% and 50%")
    bar = market.last_bar(req.instrument_id, day)
    if bar is None:
        raise PaperError(f"no price history for {req.instrument_id}: unsupported instrument")
    later = [d for d in market.sessions if bar.date < d <= day]
    if len(later) >= int(cfg["simulation"]["stale_after_sessions"]):
        raise PaperError(f"last price for {req.instrument_id} is from {bar.date}: stale data, order refused")

    ref = req.limit_paise or req.trigger_paise or bar.close
    if req.side == "buy":
        buffer = Decimal(cfg["simulation"]["buy_reserve_buffer_pct"])
        if req.type in ("limit", "stop_limit"):
            unit = req.limit_paise
        else:
            unit = rules.tick_up(Decimal(max(ref, bar.close)) * (1 + buffer / 100))
        _check_limits(conn, book, market, day, req.instrument_id, "buy", req.qty, unit, "placement")
    else:
        _check_limits(conn, book, market, day, req.instrument_id, "sell", req.qty, bar.close, "placement")

    status = "pending_approval" if s["mode"] == "approval" else "open"
    with conn:
        oid = conn.execute(
            """INSERT INTO orders (book_id, epoch, request_key, instrument_id, side, type, validity, qty, limit_paise,
               trigger_paise, trail_pct, trail_ref, status, placed_sim_date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (book, s["epoch"], req.request_key, req.instrument_id, req.side, req.type, req.validity, req.qty,
             req.limit_paise, req.trigger_paise, str(req.trail_pct) if req.trail_pct is not None else None,
             bar.high if req.type == "trailing" else None, status, day)).lastrowid
        if status == "open":
            _reserve(conn, oid, market, cfg)
        event(conn, book, day, "placed", f"order {oid} {req.side} {req.qty} {req.instrument_id} {req.type} -> {status}")
    return conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone()


def _reserve(conn, oid: int, market: Market, cfg: dict) -> None:
    o = conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone()
    book, day = o["book_id"], settings(conn, o["book_id"])["sim_date"]
    if o["side"] == "buy":
        bar = market.last_bar(o["instrument_id"], day)
        buffer = Decimal(cfg["simulation"]["buy_reserve_buffer_pct"])
        if o["type"] == "limit":
            unit = o["limit_paise"]
        elif o["type"] == "stop_limit":
            unit = o["limit_paise"]
        else:
            unit = rules.tick_up(Decimal(max(bar.close, o["trigger_paise"] or 0)) * (1 + buffer / 100))
        value = unit * o["qty"]
        need = value + rules.fees("buy", value, cfg)["total"]
        free, _ = cash(conn, book)
        if need > free:
            conn.execute("UPDATE orders SET status='rejected', reason=? WHERE order_id=?",
                         (f"not enough free virtual cash: needs {need} paise reserved, {free} free", oid))
            raise PaperError(f"not enough free virtual cash (needs ₹{need / 100:,.2f} reserved, ₹{free / 100:,.2f} free)")
        post(conn, book, "reserve", f"order {oid}: cash set aside", [("cash", "INR", -need), ("cash_reserved", "INR", need)], day)
        conn.execute("UPDATE orders SET reserved_cash=? WHERE order_id=?", (need, oid))
    else:
        free, _ = positions(conn, book).get(o["instrument_id"], (0, 0))
        if o["qty"] > free:
            conn.execute("UPDATE orders SET status='rejected', reason=? WHERE order_id=?",
                         (f"only {free} free units (no short selling; other sell orders already reserve units)", oid))
            raise PaperError(f"only {free} unreserved units of {o['instrument_id']} to sell (no short selling)")
        iid = o["instrument_id"]
        post(conn, book, "reserve", f"order {oid}: units set aside",
             [(f"pos:{iid}", iid, -o["qty"]), (f"pos_reserved:{iid}", iid, o["qty"])], day)
        conn.execute("UPDATE orders SET reserved_qty=? WHERE order_id=?", (o["qty"], oid))


def approve(conn, book: str, order_id: int, market: Market, cfg: dict) -> sqlite3.Row:
    o = conn.execute("SELECT * FROM orders WHERE order_id=? AND book_id=?", (order_id, book)).fetchone()
    if o is None or o["status"] != "pending_approval":
        raise PaperError("only an order waiting for approval can be approved")
    if settings(conn, book)["kill_switch"]:
        raise PaperError("kill switch is ON for this book")
    with conn:
        conn.execute("UPDATE orders SET status='open' WHERE order_id=?", (order_id,))
        try:
            _reserve(conn, order_id, market, cfg)
        except PaperError:
            conn.commit()
            raise
        event(conn, book, settings(conn, book)["sim_date"], "approved", f"order {order_id} approved")
    return conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()


def cancel(conn, book: str, order_id: int) -> None:
    o = conn.execute("SELECT * FROM orders WHERE order_id=? AND book_id=?", (order_id, book)).fetchone()
    if o is None or o["status"] not in OPEN_STATES + ("pending_approval",):
        raise PaperError("only an open or waiting order can be cancelled")
    with conn:
        _release(conn, o, settings(conn, book)["sim_date"], "cancelled", "cancelled by you")


def _release(conn, o, day, status: str, reason: str) -> None:
    """Close an order and give back whatever it still had set aside."""
    iid = o["instrument_id"]
    lines = []
    if o["reserved_cash"]:
        lines += [("cash_reserved", "INR", -o["reserved_cash"]), ("cash", "INR", o["reserved_cash"])]
    if o["reserved_qty"]:
        lines += [(f"pos_reserved:{iid}", iid, -o["reserved_qty"]), (f"pos:{iid}", iid, o["reserved_qty"])]
    if lines:
        post(conn, o["book_id"], "release", f"order {o['order_id']}: {reason}", lines, day)
    conn.execute("UPDATE orders SET status=?, reason=?, reserved_cash=0, reserved_qty=0 WHERE order_id=?",
                 (status, reason, o["order_id"]))


# ---------------------------------------------------------------- the replay step

def step(conn, book: str, until: str, market: Market, cfg: dict) -> list[str]:
    """Process every trading session after the book's replay date up to `until`. Never goes backwards."""
    s = settings(conn, book)
    if s["sim_date"] and until < s["sim_date"]:
        raise PaperError(f"the replay clock cannot go back (book is at {s['sim_date']})")
    log = []
    days = [d for d in market.sessions if (s["sim_date"] is None or d > s["sim_date"]) and d <= until]
    for day in days:
        with conn:
            log += _corporate_actions(conn, book, day, market)
            pending = conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? AND status='pending_approval'",
                                   (book, settings(conn, book)["epoch"])).fetchall()
            for o in pending:  # an approval is only valid for the session it was asked about
                _release(conn, o, day, "expired", "not approved before the next session")
                log.append(f"{day} order {o['order_id']} expired unapproved")
            for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? AND status IN "
                                  "('open','triggered','partially_filled') ORDER BY order_id",
                                  (book, settings(conn, book)["epoch"])).fetchall():
                log += _match_one(conn, o, day, market, cfg)
            conn.execute("UPDATE paper_settings SET sim_date=? WHERE book_id=?", (day, book))
    return log


def _corporate_actions(conn, book: str, day: str, market: Market) -> list[str]:
    log = []
    for a in market.actions:
        if a.ex_date.isoformat() != day:
            continue
        iid = a.instrument_id
        free, res = positions(conn, book).get(iid, (0, 0))
        for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND instrument_id=? AND status IN "
                              "('open','triggered','partially_filled','pending_approval')", (book, iid)).fetchall():
            _release(conn, o, day, "cancelled", f"{a.kind} {a.shares_before}:{a.shares_after} on its ex-date")
            log.append(f"{day} order {o['order_id']} cancelled: {a.kind} ex-date")
        free, res = positions(conn, book).get(iid, (0, 0))
        if free:
            extra = free * a.shares_after // a.shares_before - free
            post(conn, book, "corporate_action", f"{a.kind} {a.shares_before}:{a.shares_after} on {iid}",
                 [(f"pos:{iid}", iid, extra), ("corporate_action", iid, -extra)], day)
            for lot in conn.execute("SELECT * FROM paper_lots WHERE book_id=? AND instrument_id=? AND qty_open>0",
                                    (book, iid)).fetchall():
                conn.execute("UPDATE paper_lots SET qty_open=? WHERE lot_id=?",
                             (lot["qty_open"] * a.shares_after // a.shares_before, lot["lot_id"]))
            event(conn, book, day, "corporate_action", f"{iid}: {free} -> {free + extra} units, same total cost")
            log.append(f"{day} {iid}: {a.kind} {a.shares_before}:{a.shares_after}, {free} -> {free + extra} units")
    return log


def _match_one(conn, o, day: str, market: Market, cfg: dict) -> list[str]:
    bar = market.bars.get(o["instrument_id"], {}).get(day)
    oid, book, iid = o["order_id"], o["book_id"], o["instrument_id"]
    log = []
    if o["placed_sim_date"] == day:
        return log  # orders placed after a session's close act from the next session
    if bar is not None:
        view = OrderView(o["side"], o["type"], o["qty"] - o["filled_qty"], o["limit_paise"], o["trigger_paise"],
                         Decimal(o["trail_pct"]) if o["trail_pct"] else None, o["trail_ref"], bool(o["triggered"]))
        sim = cfg["simulation"]
        out = rules.match(view, bar, int(sim["slippage_bps"]), Decimal(sim["participation_pct"]))
        if out.triggered_now:
            conn.execute("UPDATE orders SET triggered=1, status='triggered' WHERE order_id=?", (oid,))
            log.append(f"{day} order {oid} TRIGGERED")
        if out.trail_ref != o["trail_ref"]:
            conn.execute("UPDATE orders SET trail_ref=? WHERE order_id=?", (out.trail_ref, oid))
        if out.fill_qty:
            log.append(_fill(conn, o, day, out.fill_qty, out.price, out.note, market, cfg))
        elif out.note:
            event(conn, book, day, "no_fill", f"order {oid}: {out.note}")
            if "locked" in out.note or "touched" in out.note:
                log.append(f"{day} order {oid}: {out.note}")
    o = conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone()
    if o["status"] in OPEN_STATES and o["validity"] == "day" and not o["triggered"]:
        _release(conn, o, day, "expired", "day order ended")
        log.append(f"{day} order {oid} expired (day order)")
    return log


def _fill(conn, o, day, qty, price, note, market: Market, cfg: dict) -> str:
    oid, book, iid = o["order_id"], o["book_id"], o["instrument_id"]
    remaining = o["qty"] - o["filled_qty"]
    value = qty * price
    fee = rules.fees(o["side"], value, cfg)["total"]
    note = ("MODELLED from daily bars" + (f"; {note}" if note else ""))
    if o["side"] == "buy":
        release = o["reserved_cash"] if qty == remaining else o["reserved_cash"] * qty // remaining
        free, _ = cash(conn, book)
        if value + fee > free + release:  # recheck at fill: a gap up can make the buy unaffordable
            event(conn, book, day, "no_fill", f"order {oid}: not enough cash at fill price (gap up)")
            return f"{day} order {oid}: not filled - not enough virtual cash at the fill price"
        try:
            _check_limits(conn, book, market, day, iid, "buy", qty, price, "fill")
        except PaperError as e:
            event(conn, book, day, "no_fill", f"order {oid}: {e}")
            return f"{day} order {oid}: not filled - {e}"
        lines = [("cash_reserved", "INR", -release), ("cash", "INR", release - value - fee), ("market", "INR", value),
                 ("fees", "INR", fee), (f"pos:{iid}", iid, qty), ("market", iid, -qty)]
        eid = post(conn, book, "fill", f"order {oid}: bought {qty} {iid} at {price} paise", lines, day)
        conn.execute("INSERT INTO paper_lots (book_id, epoch, instrument_id, qty_open, cost_paise, acquired, source) "
                     "VALUES (?,?,?,?,?,?,?)", (book, o["epoch"], iid, qty, value + fee, day, f"order {oid}"))
        conn.execute("UPDATE orders SET reserved_cash=reserved_cash-? WHERE order_id=?", (release, oid))
    else:
        lines = [(f"pos_reserved:{iid}", iid, -qty), ("market", iid, qty), ("market", "INR", -value),
                 ("cash", "INR", value - fee), ("fees", "INR", fee)]
        eid = post(conn, book, "fill", f"order {oid}: sold {qty} {iid} at {price} paise", lines, day)
        _consume_lots_fifo(conn, book, iid, qty)
        conn.execute("UPDATE orders SET reserved_qty=reserved_qty-? WHERE order_id=?", (qty, oid))
    conn.execute("INSERT INTO fills (order_id, sim_date, qty, price_paise, fees_paise, note, entry_id) "
                 "VALUES (?,?,?,?,?,?,?)", (oid, day, qty, price, fee, note, eid))
    filled = o["filled_qty"] + qty
    status = "filled" if filled == o["qty"] else "partially_filled"
    conn.execute("UPDATE orders SET filled_qty=?, status=? WHERE order_id=?", (filled, status, oid))
    if status == "filled":
        left = conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone()
        if left["reserved_cash"]:
            _release(conn, left, day, "filled", "")
    event(conn, book, day, "fill", f"order {oid}: {o['side']} {qty} {iid} @ {price} paise, fees {fee}; {note}")
    return f"{day} order {oid} FILLED {qty} @ ₹{price / 100:,.2f} ({note})"


def _consume_lots_fifo(conn, book: str, iid: str, qty: int) -> int:
    """Reduce the oldest lots first; returns the cost basis taken out (paise)."""
    taken, cost_out = qty, 0
    for lot in conn.execute("SELECT * FROM paper_lots WHERE book_id=? AND instrument_id=? AND qty_open>0 "
                            "ORDER BY lot_id", (book, iid)).fetchall():
        if taken == 0:
            break
        use = min(taken, lot["qty_open"])
        part = lot["cost_paise"] * use // lot["qty_open"]
        conn.execute("UPDATE paper_lots SET qty_open=qty_open-?, cost_paise=cost_paise-? WHERE lot_id=?",
                     (use, part, lot["lot_id"]))
        taken -= use
        cost_out += part
    return cost_out


# ---------------------------------------------------------------- checks and safety copies

def reconcile(conn, book: str) -> list[str]:
    """Everything that must be true. An empty list means the book reconciles."""
    problems = []
    for eid, asset, total in conn.execute(
            "SELECT p.entry_id, p.asset, SUM(p.amount) FROM postings p JOIN journal j ON j.entry_id=p.entry_id "
            "WHERE j.book_id=? GROUP BY p.entry_id, p.asset HAVING SUM(p.amount) <> 0", (book,)):
        problems.append(f"journal entry {eid} does not balance for {asset} ({total})")
    s = settings(conn, book)
    free, res = cash(conn, book)
    if free < 0 or res < 0:
        problems.append(f"negative cash: free {free}, reserved {res}")
    orders = conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=?", (book, s["epoch"])).fetchall()
    want_res = sum(o["reserved_cash"] for o in orders if o["status"] in OPEN_STATES)
    if want_res != res:
        problems.append(f"reserved cash {res} != open orders' reservations {want_res}")
    pos = positions(conn, book)
    for iid, (f, r) in pos.items():
        if f < 0 or r < 0:
            problems.append(f"negative units in {iid}")
        want = sum(o["reserved_qty"] for o in orders if o["instrument_id"] == iid and o["status"] in OPEN_STATES)
        if want != r:
            problems.append(f"{iid}: reserved units {r} != open sell orders' reservations {want}")
        lots = conn.execute("SELECT COALESCE(SUM(qty_open),0) FROM paper_lots WHERE book_id=? AND epoch=? AND "
                            "instrument_id=?", (book, s["epoch"], iid)).fetchone()[0]
        if lots != f + r:
            problems.append(f"{iid}: ledger units {f + r} != open lots {lots}")
    for o in orders:
        got = conn.execute("SELECT COALESCE(SUM(qty),0) FROM fills WHERE order_id=?", (o["order_id"],)).fetchone()[0]
        if got != o["filled_qty"]:
            problems.append(f"order {o['order_id']}: fills {got} != filled quantity {o['filled_qty']}")
    return problems


def backup(conn, dest: Path) -> Path:
    """A consistent copy of the whole portfolio database (SQLite's own backup method)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    out = sqlite3.connect(str(dest))
    with out:
        conn.backup(out)
    out.close()
    return dest


def restore(backup_file: Path, target: Path, overwrite: bool = False) -> None:
    if target.exists() and not overwrite:
        raise PaperError(f"{target} exists; restoring would replace it (use overwrite after checking)")
    shutil.copyfile(backup_file, target)
