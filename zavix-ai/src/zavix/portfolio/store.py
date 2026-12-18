"""SQLite storage for portfolio records. Key rules are enforced by the database itself,
so a bug elsewhere cannot break them:

- quantities > 0, money in whole paise >= 0
- manual lots can only go into manual books (paper positions will come only from the simulator)
- manual books never hold virtual cash
- a symbol on an exchange belongs to one instrument at a time
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from .models import Instrument, Lot, PortfolioFile

SCHEMA = """
CREATE TABLE IF NOT EXISTS instruments (
    instrument_id TEXT PRIMARY KEY,
    isin          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    type          TEXT NOT NULL CHECK (type IN ('equity', 'etf', 'mutual_fund')),
    sector        TEXT,                       -- NULL = unknown
    synthetic     INTEGER NOT NULL CHECK (synthetic IN (0, 1))
);
CREATE TABLE IF NOT EXISTS listings (
    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    exchange      TEXT NOT NULL CHECK (exchange IN ('NSE', 'BSE')),
    symbol        TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to  TEXT,                       -- NULL = current
    UNIQUE (exchange, symbol, effective_from)
);
CREATE TABLE IF NOT EXISTS books (
    book_id       TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    kind          TEXT NOT NULL CHECK (kind IN ('manual', 'paper', 'clone')),
    virtual_cash_paise INTEGER CHECK (virtual_cash_paise IS NULL OR virtual_cash_paise >= 0),
    parent_book_id TEXT REFERENCES books(book_id),
    CHECK (kind <> 'manual' OR virtual_cash_paise IS NULL),
    CHECK (kind <> 'paper' OR virtual_cash_paise IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS lots (
    lot_id        TEXT PRIMARY KEY,
    book_id       TEXT NOT NULL REFERENCES books(book_id),
    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    acquired_on   TEXT,
    quantity      TEXT NOT NULL,              -- exact decimal as text
    cost_paise    INTEGER NOT NULL CHECK (cost_paise >= 0),
    fees_paise    INTEGER NOT NULL CHECK (fees_paise >= 0),
    basis_complete INTEGER NOT NULL CHECK (basis_complete IN (0, 1)),
    source        TEXT NOT NULL CHECK (source IN ('SYNTHETIC', 'MANUAL')),
    note          TEXT NOT NULL DEFAULT '',
    CHECK (CAST(quantity AS REAL) > 0),
    CHECK (acquired_on IS NOT NULL OR basis_complete = 0)
);
CREATE TRIGGER IF NOT EXISTS lots_manual_books_only
BEFORE INSERT ON lots
WHEN (SELECT kind FROM books WHERE book_id = NEW.book_id) IS NOT 'manual'
BEGIN
    SELECT RAISE(ABORT, 'manual lots can only be added to manual books; paper positions come from the simulator');
END;
CREATE TABLE IF NOT EXISTS watchlists (
    watchlist_id  TEXT PRIMARY KEY,
    name          TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS watchlist_items (
    watchlist_id  TEXT NOT NULL REFERENCES watchlists(watchlist_id),
    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    UNIQUE (watchlist_id, instrument_id)
);
CREATE TABLE IF NOT EXISTS imports (
    import_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    mode          TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    purpose       TEXT NOT NULL,
    origin        TEXT NOT NULL
);
"""


def connect(db_path: Path | str) -> sqlite3.Connection:
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def import_file(conn: sqlite3.Connection, data: PortfolioFile, origin: str) -> dict[str, int]:
    """Import everything in one transaction: all of it or none of it."""
    with conn:
        conn.execute("INSERT INTO imports (mode, created_at, purpose, origin) VALUES (?,?,?,?)",
                     (data.mode, data.created_at, data.purpose, origin))
        for i in data.instruments:
            add_instrument(conn, i)
        for b in data.books:
            conn.execute("INSERT INTO books VALUES (?,?,?,?,?)",
                         (b.book_id, b.name, b.kind, b.virtual_cash_paise, b.parent_book_id))
        for lot in data.lots:
            add_manual_lot(conn, lot, source=data.mode)
        for w in data.watchlists:
            conn.execute("INSERT INTO watchlists VALUES (?,?)", (w.watchlist_id, w.name))
            for iid in w.instrument_ids:
                conn.execute("INSERT INTO watchlist_items VALUES (?,?)", (w.watchlist_id, iid))
    return {"instruments": len(data.instruments), "books": len(data.books), "lots": len(data.lots),
            "watchlists": len(data.watchlists)}


def add_instrument(conn: sqlite3.Connection, i: Instrument) -> None:
    conn.execute("INSERT INTO instruments VALUES (?,?,?,?,?,?)",
                 (i.instrument_id, i.isin, i.name, i.type, i.sector, int(i.synthetic)))
    for li in i.listings:
        clash = conn.execute(
            """SELECT instrument_id FROM listings WHERE exchange=? AND symbol=? AND instrument_id<>?
               AND effective_from < COALESCE(?, '9999-12-31') AND COALESCE(effective_to, '9999-12-31') > ?""",
            (li.exchange, li.symbol, i.instrument_id, li.effective_to and li.effective_to.isoformat(),
             li.effective_from.isoformat())).fetchone()
        if clash:
            raise ValueError(f"{li.exchange}:{li.symbol} already belongs to {clash[0]} in that period")
        conn.execute("INSERT INTO listings VALUES (?,?,?,?,?)",
                     (i.instrument_id, li.exchange, li.symbol, li.effective_from.isoformat(),
                      li.effective_to.isoformat() if li.effective_to else None))


def add_manual_lot(conn: sqlite3.Connection, lot: Lot, source: str = "MANUAL") -> None:
    conn.execute(
        "INSERT INTO lots VALUES (?,?,?,?,?,?,?,?,?,?)",
        (lot.lot_id, lot.book_id, lot.instrument_id, lot.acquired_on.isoformat() if lot.acquired_on else None,
         str(lot.quantity), lot.cost_paise, lot.fees_paise, int(lot.basis_complete), source, lot.note))


def resolve_symbol(conn: sqlite3.Connection, exchange: str, symbol: str, on: date) -> str | None:
    """Which instrument had this symbol on this date? (Symbols change; ISINs do not.)"""
    row = conn.execute(
        """SELECT instrument_id FROM listings WHERE exchange=? AND symbol=? AND effective_from<=?
           AND (effective_to IS NULL OR effective_to>?)""",
        (exchange, symbol.upper(), on.isoformat(), on.isoformat())).fetchone()
    return row[0] if row else None


def symbol_on(conn: sqlite3.Connection, instrument_id: str, exchange: str, on: date) -> str | None:
    row = conn.execute(
        """SELECT symbol FROM listings WHERE instrument_id=? AND exchange=? AND effective_from<=?
           AND (effective_to IS NULL OR effective_to>?)""",
        (instrument_id, exchange, on.isoformat(), on.isoformat())).fetchone()
    return row[0] if row else None


@dataclass
class Holding:
    book_id: str
    instrument_id: str
    name: str
    sector: str | None
    quantity: Decimal
    cost_paise: int
    fees_paise: int
    lots: int
    basis_complete: bool

    @property
    def average_cost_paise(self) -> int | None:
        """Average cost per unit including fees, rounded to the nearest paisa. None if basis incomplete."""
        if not self.basis_complete:
            return None
        total = Decimal(self.cost_paise + self.fees_paise) / self.quantity
        return int(total.quantize(Decimal(1), rounding="ROUND_HALF_UP"))


def holdings(conn: sqlite3.Connection, book_id: str) -> list[Holding]:
    """Holdings of one book, summed from its lots with exact Decimal quantities."""
    rows = conn.execute(
        """SELECT l.instrument_id, i.name, i.sector, l.quantity, l.cost_paise, l.fees_paise, l.basis_complete
           FROM lots l JOIN instruments i ON i.instrument_id = l.instrument_id
           WHERE l.book_id=? ORDER BY l.instrument_id, l.acquired_on""", (book_id,)).fetchall()
    out: dict[str, Holding] = {}
    for r in rows:
        h = out.setdefault(r["instrument_id"], Holding(book_id, r["instrument_id"], r["name"], r["sector"],
                                                       Decimal(0), 0, 0, 0, True))
        h.quantity += Decimal(r["quantity"])
        h.cost_paise += r["cost_paise"]
        h.fees_paise += r["fees_paise"]
        h.lots += 1
        h.basis_complete = h.basis_complete and bool(r["basis_complete"])
    return list(out.values())


def watchlist_items(conn: sqlite3.Connection, watchlist_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT i.instrument_id, i.name, i.sector FROM watchlist_items w
           JOIN instruments i ON i.instrument_id = w.instrument_id WHERE w.watchlist_id=? ORDER BY i.name""",
        (watchlist_id,)).fetchall()
