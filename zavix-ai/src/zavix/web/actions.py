"""Everything the website may change (decision 0003, approved 19 Dec 2026), plus the reads those screens need.

All money is converted to paise here; every write is validated by the existing models and the paper engine,
logged in web_audit, and practice books are reconciled straight after. Orders can never reach a real broker.
"""

from __future__ import annotations

import re
from contextlib import closing
import sqlite3
import threading
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from zavix.agents.technical.models import load_file as load_bars
from zavix.core.money import format_inr, to_paise
from zavix.core.timeutil import IST
from zavix.paper import engine as E
from zavix.paper.rules import load_config
from zavix.portfolio.models import Instrument, Listing, Lot
from zavix.portfolio.store import add_instrument, add_manual_lot, connect as connect_portfolio

SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9\-&]{0,29}$")
KEY = re.compile(r"^[A-Za-z0-9_\-]{6,64}$")
DEFAULT_CASH_RUPEES = "1000000"  # owner's choice: ₹10,00,000
DEMO_START = "2026-09-28"

AUDIT = """
CREATE TABLE IF NOT EXISTS web_audit (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    ok INTEGER NOT NULL,
    summary TEXT NOT NULL
);
"""


def sector_choices() -> list[dict]:
    """The sector ids Agent 02's rule map knows, so a typed holding can be matched to sector notes."""
    from zavix.agents.india_impact.models import load_map
    seen: dict[str, str] = {}
    for driver in load_map().drivers.values():
        for e in driver.effects:
            seen.setdefault(e.sector, e.label)
    return [{"id": k, "label": v} for k, v in sorted(seen.items(), key=lambda kv: kv[1])]


class WriteError(Exception):
    """A refused change. `status` is the HTTP status; the message is safe to show."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


MAX_PAISE = 10**15  # ₹10 lakh crore: anything bigger is a typing mistake


def _rupees(v, field: str) -> int:
    text = str(v).strip()
    try:
        if not Decimal(text.replace(",", "").replace("₹", "")).is_finite():
            raise ValueError
        paise = to_paise(text)
    except (ValueError, TypeError, InvalidOperation, OverflowError) as exc:
        raise WriteError(f"{field}: '{v}' is not an amount in rupees (up to 2 decimals)") from exc
    if paise < 0:
        raise WriteError(f"{field} cannot be negative")
    if paise > MAX_PAISE:
        raise WriteError(f"{field} is too large")
    return paise


def _first_error(exc: ValidationError) -> str:
    e = exc.errors()[0]
    where = ".".join(str(x) for x in e.get("loc", ()))
    return f"{where}: {e.get('msg', 'invalid')}" if where else e.get("msg", "invalid input")


class Workspace:
    def __init__(self, portfolio_db: Path, bars_file: Path | None, demo: bool,
                 refresh: Callable[[], None] | None = None, sync_prices: Callable[[Path], list[str]] | None = None):
        self.db, self.bars_file, self.demo = Path(portfolio_db), bars_file, demo
        self.refresh = refresh or (lambda: None)
        self.sync_prices = sync_prices
        self.cfg = load_config()
        self.lock = threading.Lock()  # one change at a time
        self.api = None  # set by the server; practice endpoints read the reviewed briefing through it
        self._market: E.Market | None = None
        self._market_stamp: float | None = None
        with closing(self._conn()) as c:
            if demo:  # the sample practice book is ready to use in the demo
                book = c.execute("SELECT book_id FROM books WHERE kind='paper' ORDER BY book_id").fetchone()
                if book:
                    E.ensure_paper_book(c, book[0], self.cfg, self._demo_start())

    # ---------------------------------------------------------------- plumbing

    def _conn(self) -> sqlite3.Connection:
        from . import practice
        conn = connect_portfolio(self.db)
        E.init(conn)
        conn.executescript(AUDIT)
        practice.ensure(conn, self.db.parent / "starter.json")
        return conn

    def _conn_ro(self):
        """A connection that is closed after the `with` block (for reads)."""
        return closing(self._conn())

    def reinit(self) -> None:
        """After the data lab replaced the dataset: new database, practice book ready again."""
        self._market = None
        with closing(self._conn()) as c:
            if self.demo:
                book = c.execute("SELECT book_id FROM books WHERE kind='paper' ORDER BY book_id").fetchone()
                if book:
                    E.ensure_paper_book(c, book[0], self.cfg, self._demo_start())

    def market(self) -> E.Market:
        if not self.bars_file or not Path(self.bars_file).exists():
            return E.Market({}, [], [], "NONE")
        stamp = Path(self.bars_file).stat().st_mtime
        if self._market is None or stamp != self._market_stamp:
            self._market, self._market_stamp = E.market_from(load_bars(self.bars_file)), stamp
        return self._market

    def _demo_start(self) -> str | None:
        s = self.market().sessions
        later = [d for d in s if d >= DEMO_START]
        return later[0] if later else (s[-1] if s else None)

    def _latest_session(self) -> str | None:
        s = self.market().sessions
        return s[-1] if s else None

    def _audit(self, conn, endpoint: str, ok: bool, summary: str) -> None:
        with conn:
            conn.execute("INSERT INTO web_audit (at, endpoint, ok, summary) VALUES (?,?,?,?)",
                         (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), endpoint, int(ok), summary[:300]))

    def _manual_book(self, conn, create: bool = False) -> str | None:
        row = conn.execute("SELECT book_id FROM books WHERE kind='manual' ORDER BY book_id").fetchone()
        if row:
            return row[0]
        if not create:
            return None
        with conn:
            conn.execute("INSERT INTO books VALUES ('MY-HOLDINGS', 'My holdings', 'manual', NULL, NULL)")
        return "MY-HOLDINGS"

    def _practice_book(self, conn, book: str) -> str:
        row = conn.execute("SELECT kind FROM books WHERE book_id=?", (book,)).fetchone()
        if row is None:
            raise WriteError(f"no book {book!r}", 404)
        if row["kind"] == "manual":
            raise WriteError("that is your manual book of real holdings - practice actions never touch it")
        if conn.execute("SELECT 1 FROM paper_settings WHERE book_id=?", (book,)).fetchone() is None:
            raise WriteError(f"{book} is not set up as a practice book")
        return book

    def _book_summary(self, conn, book: str) -> dict:
        s = E.settings(conn, book)
        free, res = E.cash(conn, book)
        day = s["sim_date"]
        problems = E.reconcile(conn, book)
        return {"book": book, "cash": format_inr(free), "reserved": format_inr(res),
                "value": format_inr(E.equity(conn, book, self.market(), day)) if day else "-",
                "replay_date": day or "not started", "mode": s["mode"], "kill_switch": bool(s["kill_switch"]),
                "reconciled": not problems, "problems": problems}

    def _instrument_from(self, conn, block: dict) -> tuple[str, Instrument | None]:
        """Existing instrument id, or a new validated Instrument (not yet saved)."""
        if block.get("instrument_id"):
            row = conn.execute("SELECT instrument_id FROM instruments WHERE instrument_id=?",
                               (block["instrument_id"],)).fetchone()
            if row is None:
                raise WriteError("unknown instrument", 404)
            return row[0], None
        isin = str(block.get("isin", "")).strip().upper()
        symbol = str(block.get("nse_symbol", "")).strip().upper()
        if not SYMBOL.match(symbol):
            raise WriteError("NSE symbol: letters, digits, - or & only (e.g. RELIANCE)")
        row = conn.execute("SELECT instrument_id FROM instruments WHERE isin=?", (isin,)).fetchone()
        if row:
            return row[0], None
        taken = conn.execute("SELECT instrument_id FROM listings WHERE exchange='NSE' AND symbol=? AND "
                             "effective_to IS NULL", (symbol,)).fetchone()
        if taken:
            raise WriteError(f"{symbol} is already saved (as {taken[0]}) with a different ISIN - check the ISIN")
        iid = f"NSE-{symbol}"
        if conn.execute("SELECT 1 FROM instruments WHERE instrument_id=?", (iid,)).fetchone():
            raise WriteError(f"{symbol} is already saved with a different ISIN - check the ISIN")
        try:
            inst = Instrument(instrument_id=iid, isin=isin, name=str(block.get("name", "")).strip() or symbol,
                              type=block.get("type", "equity"), sector=(str(block.get("sector", "")).strip() or None),
                              synthetic=False, listings=[Listing(exchange="NSE", symbol=symbol,
                                                                 effective_from=date(1990, 1, 1))])
        except ValidationError as exc:
            raise WriteError(_first_error(exc)) from exc
        return iid, inst

    # ---------------------------------------------------------------- reads

    def dashboard_metrics(self, book, profile):
        from zavix.agents.portfolio_risk.inputs import load_profiles
        from . import practice

        market = self.market()
        if self.api and self.api.lab:
            practice._seed_ipo_apps(self.api)
        with self._conn_ro() as conn:
            conn.execute("BEGIN")
            row = conn.execute(
                "SELECT b.book_id, b.name, s.epoch, s.sim_date FROM books b "
                "JOIN paper_settings s USING (book_id) WHERE (? = '' OR b.book_id = ?) "
                "ORDER BY b.kind, b.book_id LIMIT 1", (book, book)
            ).fetchone()
            if row is None:
                return None
            lots = conn.execute(
                "SELECT l.instrument_id, i.sector, SUM(l.qty_open) AS qty, SUM(l.cost_paise) AS cost "
                "FROM paper_lots l JOIN instruments i USING (instrument_id) "
                "WHERE l.book_id=? AND l.epoch=? AND l.qty_open>0 GROUP BY l.instrument_id, i.sector",
                (row["book_id"], row["epoch"])
            ).fetchall()
            wallet_positions = practice.dashboard_positions(self.api, conn) if self.api else []
        profile = profile or load_profiles()["balanced"]
        values = []
        sectors = {}
        pnl = 0
        for lot in lots:
            bar = market.last_bar(lot["instrument_id"], row["sim_date"]) if row["sim_date"] else None
            if bar is None:
                continue
            value = lot["qty"] * bar.close
            values.append(value)
            pnl += value - lot["cost"]
            sector = lot["sector"]
            sectors[sector] = sectors.get(sector, 0) + value
        for _, sector, value, cost in wallet_positions:
            values.append(value)
            pnl += value - cost
            sectors[sector] = sectors.get(sector, 0) + value
        total = sum(values)
        warnings = sum(v * 100 > total * profile.max_single_holding_pct for v in values)
        for sector, value in sectors.items():
            limit = profile.max_sector_pct if sector else profile.max_unknown_pct
            warnings += value * 100 > total * limit
        coverage = f"{len(values)} of {len(lots) + len(wallet_positions)}"
        return {"book": row["name"], "value": format_inr(total), "priced": coverage,
                "pnl": ("+" if pnl > 0 else "") + format_inr(pnl), "pnl_count": coverage,
                "pnl_cls": "up" if pnl > 0 else "down" if pnl < 0 else "neutral",
                "warnings": warnings, "profile": profile.name,
                "price_mode": market.mode + (" · includes funds, SIPs and blocked IPO amounts where present" if wallet_positions else "")}

    def books(self) -> dict:
        with closing(self._conn()) as conn:
            out = []
            for b in conn.execute("SELECT * FROM books ORDER BY kind, book_id").fetchall():
                item = {"book": b["book_id"], "name": b["name"], "kind": b["kind"]}
                if b["kind"] == "manual":
                    item["lots"] = conn.execute("SELECT COUNT(*) FROM lots WHERE book_id=?", (b["book_id"],)).fetchone()[0]
                elif conn.execute("SELECT 1 FROM paper_settings WHERE book_id=?", (b["book_id"],)).fetchone():
                    item.update(self._book_summary(conn, b["book_id"]))
                out.append(item)
            return {"books": out, "latest_prices": self._latest_session() or "none", "prices_mode": self.market().mode,
                    "demo": self.demo, "default_cash": DEFAULT_CASH_RUPEES, "sectors": sector_choices()}

    def orders(self, book: str) -> dict:
        with closing(self._conn()) as conn:
            self._practice_book(conn, book)
            s = E.settings(conn, book)
            m = self.market()
            positions = []
            for iid, (f, r) in sorted(E.positions(conn, book).items()):
                bar = m.last_bar(iid, s["sim_date"]) if s["sim_date"] else None
                positions.append({"instrument": iid, "units": f + r, "reserved": r,
                                  "price": f"₹{bar.close / 100:,.2f} ({bar.date})" if bar else "no price",
                                  "value": format_inr(bar.close * (f + r)) if bar else "unknown"})
            orders = [dict(o) | {"limit": format_inr(o["limit_paise"]) if o["limit_paise"] else None,
                                 "trigger": format_inr(o["trigger_paise"]) if o["trigger_paise"] else None}
                      for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? ORDER BY order_id DESC "
                                            "LIMIT 30", (book, s["epoch"]))]
            fills = [{"date": f["sim_date"], "order": f["order_id"], "qty": f["qty"],
                      "price": f"₹{f['price_paise'] / 100:,.2f}", "fees": format_inr(f["fees_paise"]), "note": f["note"]}
                     for f in conn.execute("SELECT f.* FROM fills f JOIN orders o ON o.order_id=f.order_id WHERE "
                                           "o.book_id=? AND o.epoch=? ORDER BY f.fill_id DESC LIMIT 20", (book, s["epoch"]))]
            pending_days = [d for d in m.sessions if s["sim_date"] and d > s["sim_date"]]
            return {"summary": self._book_summary(conn, book), "positions": positions, "orders": orders,
                    "fills": fills, "days_waiting": len(pending_days)}

    def instruments(self, q: str = "") -> dict:
        q = q.strip().lower()
        m = self.market()
        with closing(self._conn()) as conn:
            rows = conn.execute("""SELECT i.instrument_id, i.name, i.isin, i.sector, l.symbol FROM instruments i
                                   LEFT JOIN listings l ON l.instrument_id=i.instrument_id AND l.exchange='NSE'
                                   AND l.effective_to IS NULL ORDER BY i.name""").fetchall()
        out = []
        for r in rows:
            if q and q not in (r["name"] or "").lower() and q not in (r["symbol"] or "").lower():
                continue
            last = m.last_bar(r["instrument_id"], m.sessions[-1]) if m.sessions else None
            out.append({"id": r["instrument_id"], "name": r["name"], "symbol": r["symbol"], "isin": r["isin"],
                        "sector": r["sector"] or "unknown", "has_prices": last is not None,
                        "last_close": f"₹{last.close / 100:,.2f} ({last.date})" if last else "no prices yet"})
        return {"items": out[:200], "prices_mode": m.mode}

    # ---------------------------------------------------------------- writes

    def post(self, path: str, body: dict) -> dict:
        handlers = {
            "/api/holdings": self.add_holding,
            "/api/watchlist": self.watch_add,
            "/api/watchlist/remove": self.watch_remove,
            "/api/paper/books": self.new_book,
            "/api/paper/orders/preview": self.preview_order,
            "/api/paper/orders": self.place_order,
            "/api/paper/process": self.process,
            "/api/paper/kill-switch": self.kill,
            "/api/paper/reset": self.reset,
            "/api/prices/sync": self.prices_sync,
        }
        from . import practice
        if path in practice.POST:
            return self._run(path, lambda c: practice.POST[path](self.api, c, body))
        m = re.fullmatch(r"/api/paper/orders/(\d+)/(approve|cancel)", path)
        if m:
            return self._run(path, lambda c: self.order_action(c, body, int(m.group(1)), m.group(2)))
        if path not in handlers:
            raise WriteError("not found", 404)
        return self._run(path, lambda c: handlers[path](c, body))

    def _run(self, path: str, fn) -> dict:
        with self.lock:
            conn = self._conn()
            try:
                result = fn(conn)
                self._audit(conn, path, True, result.get("message", "ok"))
                return result
            except E.PaperError as exc:
                self._audit(conn, path, False, str(exc))
                raise WriteError(str(exc)) from exc
            except WriteError as exc:
                self._audit(conn, path, False, str(exc))
                raise
            except ValidationError as exc:
                self._audit(conn, path, False, _first_error(exc))
                raise WriteError(_first_error(exc)) from exc
            except (ValueError, sqlite3.IntegrityError) as exc:  # database rules and model checks
                self._audit(conn, path, False, str(exc))
                raise WriteError(f"refused: {exc}") from exc
            finally:
                conn.close()

    def add_holding(self, conn, body: dict) -> dict:
        lot_in = body.get("lot") or {}
        iid, new_inst = self._instrument_from(conn, body.get("instrument") or {})
        try:
            qty = Decimal(str(lot_in.get("quantity", "")).strip())
            acquired = date.fromisoformat(str(lot_in.get("acquired_on", "")))
        except (InvalidOperation, ValueError) as exc:
            raise WriteError("quantity must be a number and purchase date YYYY-MM-DD") from exc
        if acquired > datetime.now(IST).date():
            raise WriteError("purchase date is in the future")
        if qty <= 0 or qty != qty.to_integral_value():
            raise WriteError("quantity must be a whole number of shares above zero")
        price = _rupees(lot_in.get("price", ""), "price per share")
        if price == 0:
            raise WriteError("price per share must be above zero")
        fees = _rupees(lot_in.get("fees", "0") or "0", "fees")
        cost = int(qty) * price
        book = self._manual_book(conn, create=not body.get("preview", True))
        n = conn.execute("SELECT COUNT(*) FROM lots").fetchone()[0] + 1
        lot = Lot(lot_id=f"WEB-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{n}", book_id=book or "MY-HOLDINGS",
                  instrument_id=iid, acquired_on=acquired, quantity=qty, cost_paise=cost, fees_paise=fees,
                  note="added on the website")
        summary = (f"{int(qty)} shares of {new_inst.name if new_inst else iid} bought {acquired} at "
                   f"{format_inr(price)} each: cost {format_inr(cost)} + fees {format_inr(fees)}")
        if body.get("preview", True):
            return {"preview": True, "message": summary, "new_company": new_inst is not None, "book": book or "MY-HOLDINGS"}
        with conn:
            if new_inst:
                add_instrument(conn, new_inst)
            add_manual_lot(conn, lot, source="MANUAL")
        self.refresh()
        return {"preview": False, "message": "Saved to your real-holdings record: " + summary, "book": book}

    def watch_add(self, conn, body: dict) -> dict:
        iid, new_inst = self._instrument_from(conn, body)
        row = conn.execute("SELECT watchlist_id FROM watchlists ORDER BY watchlist_id").fetchone()
        wid = row[0] if row else "W-MAIN"
        with conn:
            if not row:
                conn.execute("INSERT INTO watchlists VALUES ('W-MAIN', 'Watching')")
            if new_inst:
                add_instrument(conn, new_inst)
            conn.execute("INSERT OR IGNORE INTO watchlist_items VALUES (?,?)", (wid, iid))
        self.refresh()
        return {"message": f"{iid} is on your watchlist (no quantity, no weight in any total)"}

    def watch_remove(self, conn, body: dict) -> dict:
        iid = str(body.get("instrument_id", ""))
        with conn:
            n = conn.execute("DELETE FROM watchlist_items WHERE instrument_id=?", (iid,)).rowcount
        if not n:
            raise WriteError("that stock is not on your watchlist", 404)
        self.refresh()
        return {"message": f"{iid} removed from the watchlist"}

    def new_book(self, conn, body: dict) -> dict:
        kind = body.get("kind", "paper")
        cash = _rupees(body.get("cash_rupees", DEFAULT_CASH_RUPEES) or "0", "virtual cash")
        start = self._demo_start() if self.demo else self._latest_session()
        if start is None:
            raise WriteError("no prices stored yet - sync prices first")
        prefix = "PAPER" if kind == "paper" else "CLONE"
        n = 1
        while conn.execute("SELECT 1 FROM books WHERE book_id=?", (f"{prefix}-{n}",)).fetchone():
            n += 1
        book = f"{prefix}-{n}"
        name = str(body.get("name", "")).strip()[:60] or ("Practice book" if kind == "paper" else "Practice copy of my holdings")
        if kind == "paper":
            E.create_paper_book(conn, book, name, cash, self.cfg, start)
        elif kind == "clone":
            parent = self._manual_book(conn)
            if parent is None:
                raise WriteError("add your real holdings first - a clone copies them")
            E.clone_manual_book(conn, parent, book, name, cash, self.cfg, start, self.market())
        else:
            raise WriteError("kind must be paper or clone")
        return {"message": f"{book} created with {format_inr(cash)} virtual cash, starting {start}", "book": book,
                "summary": self._book_summary(conn, book)}

    def _request(self, body: dict) -> E.OrderRequest:
        key = str(body.get("request_key", ""))
        if not KEY.match(key):
            raise WriteError("missing or invalid request key")
        try:
            qty = int(str(body.get("qty", "")).strip())
        except ValueError as exc:
            raise WriteError("quantity must be a whole number") from exc
        trail = body.get("trail_pct")
        return E.OrderRequest(
            key, str(body.get("instrument_id", "")), str(body.get("side", "")), str(body.get("type", "market")), qty,
            _rupees(body["limit_rupees"], "limit price") if body.get("limit_rupees") not in (None, "") else None,
            _rupees(body["trigger_rupees"], "trigger price") if body.get("trigger_rupees") not in (None, "") else None,
            Decimal(str(trail)) if trail not in (None, "") else None, str(body.get("validity", "day")))

    def preview_order(self, conn, body: dict) -> dict:
        """Run the order on a throw-away copy of the database: nothing is written."""
        book = self._practice_book(conn, str(body.get("book_id", "")))
        req = self._request(body)
        copy = sqlite3.connect(":memory:")
        copy.row_factory = sqlite3.Row
        conn.backup(copy)
        try:
            before = E.cash(copy, book)[0]
            o = E.place(copy, book, req, self.market(), self.cfg)
            after_free, reserved = E.cash(copy, book)
            set_aside = f"{o['reserved_qty']} shares" if o["side"] == "sell" else format_inr(before - after_free)
            return {"ok": True, "status": o["status"], "set_aside": set_aside,
                    "message": f"Would be accepted as '{o['status']}'. Set aside now: {set_aside}. Fills happen when the "
                               "next trading day's end-of-day prices are processed (modelled, not live)."}
        except E.PaperError as exc:
            return {"ok": False, "message": f"Would be refused: {exc}"}
        finally:
            copy.close()

    def place_order(self, conn, body: dict) -> dict:
        book = self._practice_book(conn, str(body.get("book_id", "")))
        o = E.place(conn, book, self._request(body), self.market(), self.cfg)
        return {"message": f"Order {o['order_id']}: {o['side']} {o['qty']} {o['instrument_id']} {o['type']} -> "
                           f"{o['status']}", "order_id": o["order_id"], "summary": self._book_summary(conn, book)}

    def order_action(self, conn, body: dict, order_id: int, action: str) -> dict:
        book = self._practice_book(conn, str(body.get("book_id", "")))
        if action == "approve":
            E.approve(conn, book, order_id, self.market(), self.cfg)
        else:
            E.cancel(conn, book, order_id)
        return {"message": f"Order {order_id} {action}d", "summary": self._book_summary(conn, book)}

    def process(self, conn, body: dict) -> dict:
        book = self._practice_book(conn, str(body.get("book_id", "")))
        day = E.settings(conn, book)["sim_date"]
        waiting = [d for d in self.market().sessions if day is None or d > day]
        if not waiting:
            return {"message": f"No new prices yet (latest stored day is {self._latest_session()}). End-of-day prices "
                               "arrive after about 18:30 IST - sync prices, then process.",
                    "log": [], "summary": self._book_summary(conn, book)}
        log = E.step(conn, book, waiting[0], self.market(), self.cfg)
        more = len(waiting) - 1
        return {"message": f"Processed {waiting[0]}" + (f"; {more} more day(s) waiting" if more else ""),
                "log": log, "summary": self._book_summary(conn, book)}

    def kill(self, conn, body: dict) -> dict:
        book = self._practice_book(conn, str(body.get("book_id", "")))
        on = bool(body.get("on"))
        n = E.kill_switch(conn, book, on)
        return {"message": f"Kill switch {'ON' if on else 'off'} for {book}" + (f"; {n} order(s) cancelled" if on else ""),
                "summary": self._book_summary(conn, book)}

    def reset(self, conn, body: dict) -> dict:
        book = self._practice_book(conn, str(body.get("book_id", "")))
        if body.get("confirm") != book:
            raise WriteError(f"type the book name exactly ({book}) to confirm the reset")
        E.reset_book(conn, book, self.cfg)
        return {"message": f"{book} reset (history kept)", "summary": self._book_summary(conn, book)}

    def prices_sync(self, conn, body: dict) -> dict:
        if self.demo:
            raise WriteError("the demo uses synthetic prices - start the site without --demo to sync real prices")
        if self.sync_prices is None:
            raise WriteError("price sync is not configured")
        lines = self.sync_prices(self.db)
        self._market = None
        self.refresh()
        return {"message": "End-of-day prices synced (Tej HQ)", "log": lines}
