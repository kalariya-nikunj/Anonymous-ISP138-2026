"""Local store of end-of-day prices (data/market.db, never uploaded), sync from Tej HQ, export to other agents.

- sync: for each symbol, ask only for days after the last stored one (first time: the last ~400 days),
  plus the symbol's corporate actions. A failure is recorded and stored prices stay usable (offline fallback).
- a day that comes back with different numbers is updated and counted as a revision (corrections are kept visible)
- export: writes the Agent 03 price file and the Agent 06 bars file (used by charts and the paper simulator),
  both labelled END OF DAY
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from . import MODE, SOURCE
from .tejhq import Client, TejError

SCHEMA = """
CREATE TABLE IF NOT EXISTS eod_bars (
    source TEXT NOT NULL, exchange TEXT NOT NULL, symbol TEXT NOT NULL, date TEXT NOT NULL,
    open TEXT NOT NULL, high TEXT NOT NULL, low TEXT NOT NULL, close TEXT NOT NULL,
    prev_close TEXT, volume INTEGER NOT NULL, trades INTEGER,
    fetched_at TEXT NOT NULL, revisions INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (source, exchange, symbol, date)
);
CREATE TABLE IF NOT EXISTS corp_actions (
    source TEXT NOT NULL, exchange TEXT NOT NULL, symbol TEXT NOT NULL, ex_date TEXT NOT NULL, type TEXT NOT NULL,
    ratio_num INTEGER, ratio_den INTEGER, fv_from TEXT, fv_to TEXT, raw_subject TEXT NOT NULL, fetched_at TEXT NOT NULL,
    PRIMARY KEY (source, exchange, symbol, ex_date, type, raw_subject)
);
CREATE TABLE IF NOT EXISTS sync_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT NOT NULL, symbol TEXT NOT NULL, exchange TEXT NOT NULL,
    status TEXT NOT NULL, new_days INTEGER NOT NULL DEFAULT 0, revised_days INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT ''
);
"""
FIRST_HISTORY_DAYS = 400  # enough for a one-year range and a 200-day average


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _px(v: Decimal) -> str:
    return str(Decimal(v).quantize(Decimal("0.01")))


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SyncReport:
    symbol: str
    status: str  # ok / failed
    new_days: int = 0
    revised_days: int = 0
    last_date: str | None = None
    message: str = ""


def last_date(conn, exchange: str, symbol: str) -> str | None:
    return conn.execute("SELECT MAX(date) FROM eod_bars WHERE source=? AND exchange=? AND symbol=?",
                        (SOURCE, exchange, symbol)).fetchone()[0]


def sync_symbol(conn, client: Client, exchange: str, symbol: str, today: date, now: str | None = None) -> SyncReport:
    exchange, symbol = exchange.upper(), symbol.strip().upper()
    now = now or _now()
    have = last_date(conn, exchange, symbol)
    start = date.fromisoformat(have) - timedelta(days=7) if have else today - timedelta(days=FIRST_HISTORY_DAYS)
    rep = SyncReport(symbol, "ok")
    try:
        rows = client.ohlcv(exchange, symbol, start, today)
        actions = client.actions(symbol)
    except TejError as exc:
        rep.status, rep.message = "failed", str(exc)
        rep.last_date = have
        with conn:
            conn.execute("INSERT INTO sync_runs (started_at, symbol, exchange, status, message) VALUES (?,?,?,?,?)",
                         (now, symbol, exchange, "failed", rep.message))
        return rep
    with conn:
        for r in rows:
            # Equity prices have two decimals. A fixed form means "101.7" and "101.70" are the same price,
            # so a correction is only counted when the value really changed.
            values = (_px(r.open), _px(r.high), _px(r.low), _px(r.close),
                      _px(r.prev_close) if r.prev_close is not None else None, r.volume, r.trades)
            old = conn.execute("SELECT open, high, low, close, prev_close, volume, trades FROM eod_bars WHERE source=? "
                               "AND exchange=? AND symbol=? AND date=?", (SOURCE, exchange, symbol, r.date.isoformat())).fetchone()
            if old is None:
                conn.execute("INSERT INTO eod_bars VALUES (?,?,?,?,?,?,?,?,?,?,?,?,0)",
                             (SOURCE, exchange, symbol, r.date.isoformat(), *values, now))
                rep.new_days += 1
            elif tuple(old) != values:
                conn.execute("UPDATE eod_bars SET open=?, high=?, low=?, close=?, prev_close=?, volume=?, trades=?, "
                             "fetched_at=?, revisions=revisions+1 WHERE source=? AND exchange=? AND symbol=? AND date=?",
                             (*values, now, SOURCE, exchange, symbol, r.date.isoformat()))
                rep.revised_days += 1
        for a in actions:
            if a.exchange.upper() != exchange:
                continue
            conn.execute("INSERT OR IGNORE INTO corp_actions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (SOURCE, exchange, symbol, a.ex_date.isoformat(), a.type.lower(), a.ratio_num, a.ratio_den,
                          str(a.face_value_from) if a.face_value_from is not None else None,
                          str(a.face_value_to) if a.face_value_to is not None else None, a.raw_subject, now))
        conn.execute("INSERT INTO sync_runs (started_at, symbol, exchange, status, new_days, revised_days) "
                     "VALUES (?,?,?,?,?,?)", (now, symbol, exchange, "ok", rep.new_days, rep.revised_days))
    rep.last_date = last_date(conn, exchange, symbol)
    return rep


def sync(conn, client: Client, symbols: list[tuple[str, str]], today: date) -> list[SyncReport]:
    return [sync_symbol(conn, client, ex, sym, today) for ex, sym in dict.fromkeys(symbols)]


# ---------------------------------------------------------------- corporate actions -> share-count changes

def share_change(row) -> tuple[int, int] | None:
    """(shares_before, shares_after) for a split or bonus, or None when the record can't be read safely.

    split: face value from -> to, e.g. 10 -> 2 means 1 share becomes 5
    bonus: ratio_num : ratio_den means ratio_num new shares for every ratio_den held (Indian convention)
    """
    kind = row["type"]
    if kind == "split" and row["fv_from"] and row["fv_to"]:
        f, t = Decimal(row["fv_from"]), Decimal(row["fv_to"])
        if t > 0 and f > t and (f / t) == (f / t).to_integral_value():
            return 1, int(f / t)
    if kind == "bonus" and row["ratio_num"] and row["ratio_den"] and row["ratio_num"] > 0 and row["ratio_den"] > 0:
        return row["ratio_den"], row["ratio_den"] + row["ratio_num"]
    return None


# ---------------------------------------------------------------- export for the other agents

@dataclass
class ExportResult:
    prices_file: Path
    bars_file: Path
    instruments: int = 0
    bars: int = 0
    actions: int = 0
    unreadable_actions: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def export(conn, symbols: dict[str, tuple[str, str, str]], out_dir: Path) -> ExportResult:
    """symbols: instrument_id -> (exchange, symbol, display name). Writes prices_eod.json and bars_eod.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    res = ExportResult(out_dir / "prices_eod.json", out_dir / "bars_eod.json")
    prices, bars, instruments, actions = [], [], [], []
    for iid, (exchange, sym, name) in symbols.items():
        rows = conn.execute("SELECT * FROM eod_bars WHERE source=? AND exchange=? AND symbol=? ORDER BY date",
                            (SOURCE, exchange, sym)).fetchall()
        if not rows:
            res.missing.append(f"{exchange}:{sym}")
            continue
        res.instruments += 1
        instruments.append({"instrument_id": iid, "name": name, "price_band_pct": None})
        last = rows[-1]
        prices.append({"instrument_id": iid, "price": last["close"], "as_of": last["date"],
                       "source": f"Tej HQ end-of-day ({exchange} bhavcopy), fetched {last['fetched_at']}"})
        for r in rows:
            bars.append({"instrument_id": iid, "session_date": r["date"], "open": r["open"], "high": r["high"],
                         "low": r["low"], "close": r["close"], "volume": r["volume"], "complete": True,
                         "received_at": r["fetched_at"]})
        first = rows[0]["date"]
        # Only actions inside the stored history change anything; older ones would just be noise in the report.
        for a in conn.execute("SELECT * FROM corp_actions WHERE source=? AND exchange=? AND symbol=? AND type IN "
                              "('split','bonus') AND ex_date > ? ORDER BY ex_date", (SOURCE, exchange, sym, first)).fetchall():
            change = share_change(a)
            if change is None:
                res.unreadable_actions.append(f"{sym} {a['type']} {a['ex_date']}: {a['raw_subject']}")
                continue
            actions.append({"instrument_id": iid, "kind": a["type"], "ex_date": a["ex_date"],
                            "shares_before": change[0], "shares_after": change[1],
                            "announced_at": f"{a['ex_date']}T00:00:00Z", "source": f"Tej HQ: {a['raw_subject']}"})
    res.bars, res.actions = len(bars), len(actions)
    res.prices_file.write_text(json.dumps({"mode": MODE, "description": "End-of-day closes from Tej HQ (NSE/BSE "
                                           "bhavcopy). Not live.", "prices": prices}, indent=1), encoding="utf-8")
    res.bars_file.write_text(json.dumps({"mode": MODE, "description": "End-of-day daily bars from Tej HQ. Not live.",
                                         "instruments": instruments, "bars": bars, "actions": actions}, indent=1),
                             encoding="utf-8")
    return res


def status(conn, symbols: list[tuple[str, str]], today: date, stale_after_days: int = 4) -> list[dict]:
    out = []
    for exchange, sym in dict.fromkeys(symbols):
        last = last_date(conn, exchange, sym)
        run = conn.execute("SELECT * FROM sync_runs WHERE exchange=? AND symbol=? ORDER BY run_id DESC LIMIT 1",
                           (exchange, sym)).fetchone()
        stale = last is None or (today - date.fromisoformat(last)).days > stale_after_days
        out.append({"symbol": f"{exchange}:{sym}", "last_date": last or "none", "stale": stale,
                    "last_sync": run["started_at"] if run else "never", "last_status": run["status"] if run else "-",
                    "message": run["message"] if run else ""})
    return out
