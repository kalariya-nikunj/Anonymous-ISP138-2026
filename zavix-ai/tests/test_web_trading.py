"""Decision 0003: the website's write API - security first, then each approved action."""

from __future__ import annotations

import http.client
import json
import threading
from datetime import datetime

import pytest

from tests.conftest import ROOT
from zavix.agents.technical import cli as technical_cli
from zavix.paper import engine as E
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file
from zavix.web.actions import Workspace
from zavix.web.server import HOST, Api, make_server

VALID_ISIN = "INE002A01018"  # a real-format ISIN with a correct check digit; the holding itself is made up


@pytest.fixture
def ws(tmp_path):
    db = tmp_path / "p.db"
    conn = connect_portfolio(db)
    import_file(conn, portfolio_cli.load_file(portfolio_cli.SAMPLE), origin="test")
    conn.close()
    calls = []
    w = Workspace(db, technical_cli.FIXTURE, demo=True, refresh=lambda: calls.append(1))
    w.refreshed = calls
    return w


@pytest.fixture
def server(ws):
    api = Api(briefing=None, config={}, paper_db=ws.db, workspace=ws)
    srv = make_server(api, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    srv.api = api
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, method, path, body=None, *, token=True, origin=True, ctype="application/json", host=None, raw=None):
    port = srv.server_address[1]
    headers = {}
    if host:
        headers["Host"] = host
    if origin:
        headers["Origin"] = origin if isinstance(origin, str) else f"http://127.0.0.1:{port}"
    if token:
        headers["X-Zavix-Token"] = token if isinstance(token, str) else srv.api.token
    if ctype:
        headers["Content-Type"] = ctype
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    c = http.client.HTTPConnection(HOST, port, timeout=20)
    c.request(method, path, body=data, headers=headers)
    r = c.getresponse()
    out = json.loads(r.read() or b"{}")
    c.close()
    return r.status, out


ORDER = {"book_id": "PAPER-1", "request_key": "web-test-0001", "instrument_id": "ZX-UPSTREAM", "side": "buy",
         "type": "market", "qty": "20", "validity": "gtc"}


# ---------------------------------------------------------------- security of every write

@pytest.mark.parametrize("kwargs, status", [
    ({"token": False}, 403),                          # no page token
    ({"token": "guessed-token"}, 403),                # wrong token
    ({"origin": False}, 403),                         # no Origin (not from a browser page)
    ({"origin": "https://evil.example"}, 403),        # another website
    ({"origin": "http://127.0.0.1:1"}, 403),          # this computer, but another port/app
    ({"ctype": "application/x-www-form-urlencoded"}, 415),  # a plain HTML form from another site
    ({"ctype": "text/plain"}, 415),
    ({"host": "evil.example:8765"}, 403),             # DNS rebinding
])
def test_writes_without_every_safeguard_change_nothing(server, ws, kwargs, status):
    got, _ = call(server, "POST", "/api/paper/orders", ORDER, **kwargs)
    assert got == status
    with connect_portfolio(ws.db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0


def test_oversized_or_broken_bodies_are_refused(server):
    assert call(server, "POST", "/api/paper/orders", raw=b"x" * (33 * 1024))[0] == 413
    assert call(server, "POST", "/api/paper/orders", raw=b"{not json")[0] == 400
    assert call(server, "POST", "/api/paper/orders", raw=b"[1, 2]")[0] == 400


def test_the_token_is_new_on_every_start_and_only_readable_here(ws):
    a, b = Api(None, {}, workspace=ws), Api(None, {}, workspace=ws)
    assert a.token != b.token and len(a.token) >= 40


def test_read_only_start_refuses_every_write(ws):
    api = Api(None, {}, workspace=None)
    assert api.post("/api/paper/orders", ORDER)[0] == 404
    assert api.get("/api/session", {})[1]["can_write"] is False


def test_unknown_write_paths_are_not_found(server):
    assert call(server, "POST", "/api/paper/everything", {})[0] == 404


# ---------------------------------------------------------------- virtual orders through the website

def test_preview_writes_nothing_and_place_matches_it(server, ws):
    s, pv = call(server, "POST", "/api/paper/orders/preview", ORDER)
    assert s == 200 and pv["ok"] and pv["status"] == "open"
    with connect_portfolio(ws.db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
        assert E.cash(conn, "PAPER-1")[1] == 0
    s, placed = call(server, "POST", "/api/paper/orders", ORDER)
    assert s == 200 and "-> open" in placed["message"] and placed["summary"]["reconciled"]


def test_double_click_sends_one_order(server, ws):
    first = call(server, "POST", "/api/paper/orders", ORDER)[1]
    second = call(server, "POST", "/api/paper/orders", ORDER)[1]
    assert first["order_id"] == second["order_id"]
    with connect_portfolio(ws.db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1


def test_process_moves_one_trading_day_and_fills(server):
    call(server, "POST", "/api/paper/orders", ORDER)
    s, r = call(server, "POST", "/api/paper/process", {"book_id": "PAPER-1"})
    assert s == 200 and r["message"].startswith("Processed 2026-09-29") and "more day(s) waiting" in r["message"]
    assert any("FILLED 20" in line for line in r["log"])
    orders = call(server, "GET", "/api/orders?book=PAPER-1", token=False, origin=False, ctype=None)[1]
    assert orders["positions"][0]["units"] == 20 and orders["summary"]["reconciled"]


def test_approval_cancel_and_kill_switch(server, ws):
    with connect_portfolio(ws.db) as conn:
        E.set_mode(conn, "PAPER-1", "approval")
    oid = call(server, "POST", "/api/paper/orders", ORDER)[1]["order_id"]
    assert call(server, "POST", f"/api/paper/orders/{oid}/approve", {"book_id": "PAPER-1"})[0] == 200
    assert call(server, "POST", f"/api/paper/orders/{oid}/cancel", {"book_id": "PAPER-1"})[0] == 200
    s, k = call(server, "POST", "/api/paper/kill-switch", {"book_id": "PAPER-1", "on": True})
    assert s == 200 and k["summary"]["kill_switch"]
    s, refused = call(server, "POST", "/api/paper/orders", dict(ORDER, request_key="web-test-0002"))
    assert s == 400 and "kill switch" in refused["error"]


def test_practice_actions_never_touch_the_manual_book(server):
    for path, body in [("/api/paper/orders", dict(ORDER, book_id="MANUAL-1")), ("/api/paper/process", {"book_id": "MANUAL-1"}),
                       ("/api/paper/reset", {"book_id": "MANUAL-1", "confirm": "MANUAL-1"})]:
        s, r = call(server, "POST", path, body)
        assert s == 400 and "real holdings" in r["error"]


def test_reset_needs_the_exact_name(server):
    call(server, "POST", "/api/paper/orders", ORDER)
    assert call(server, "POST", "/api/paper/reset", {"book_id": "PAPER-1", "confirm": "paper-1"})[0] == 400
    s, r = call(server, "POST", "/api/paper/reset", {"book_id": "PAPER-1", "confirm": "PAPER-1"})
    assert s == 200 and r["summary"]["cash"] == "₹10,00,000.00"


@pytest.mark.parametrize("bad, words", [
    ({"qty": "1.5"}, "whole number"), ({"qty": "-3"}, "whole number"), ({"type": "magic"}, "unsupported"),
    ({"type": "limit", "limit_rupees": "300.001"}, "rupees"), ({"type": "limit", "limit_rupees": "NaN"}, "rupees"),
    ({"request_key": "x"}, "request key"), ({"side": "short"}, "buy or sell"),
])
def test_bad_orders_get_plain_refusals(server, bad, words):
    s, r = call(server, "POST", "/api/paper/orders", dict(ORDER, **bad))
    assert s == 400 and words in r["error"]


def test_new_practice_book_and_clone(server, ws):
    s, r = call(server, "POST", "/api/paper/books", {"kind": "paper", "cash_rupees": "100000"})
    assert s == 200 and r["book"] == "PAPER-2" and r["summary"]["cash"] == "₹1,00,000.00"
    s, c = call(server, "POST", "/api/paper/books", {"kind": "clone", "cash_rupees": "0"})
    assert s == 200 and c["book"].startswith("CLONE-")
    with connect_portfolio(ws.db) as conn:
        assert E.reconcile(conn, c["book"]) == [] and E.positions(conn, c["book"])


# ---------------------------------------------------------------- real holdings and watchlist

HOLDING = {"instrument": {"isin": VALID_ISIN, "nse_symbol": "TESTHOLD", "name": "Test Holding (MADE UP)", "sector": "paints"},
           "lot": {"quantity": "10", "price": "1250.50", "fees": "15.25", "acquired_on": "2026-03-02"}}


def test_holding_preview_then_save(server, ws):
    s, pv = call(server, "POST", "/api/holdings", dict(HOLDING, preview=True))
    assert s == 200 and pv["preview"] and "₹12,505.00" in pv["message"] and pv["new_company"]
    with connect_portfolio(ws.db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM instruments WHERE isin=?", (VALID_ISIN,)).fetchone()[0] == 0
    s, saved = call(server, "POST", "/api/holdings", dict(HOLDING, preview=False))
    assert s == 200 and ws.refreshed  # the briefing is rebuilt so every page agrees
    with connect_portfolio(ws.db) as conn:
        lot = conn.execute("SELECT * FROM lots WHERE instrument_id='NSE-TESTHOLD'").fetchone()
        assert (lot["book_id"], lot["quantity"], lot["cost_paise"], lot["fees_paise"], lot["source"]) == \
            ("MANUAL-1", "10", 1250500, 1525, "MANUAL")


@pytest.mark.parametrize("change, words", [
    ({"instrument": dict(HOLDING["instrument"], isin="INE002A01019")}, "ISIN"),          # wrong check digit
    ({"instrument": dict(HOLDING["instrument"], nse_symbol="BAD SYMBOL")}, "NSE symbol"),
    ({"instrument": dict(HOLDING["instrument"], nse_symbol="ZEXPAINT")}, "already saved"),  # someone else's symbol
    ({"lot": dict(HOLDING["lot"], quantity="2.5")}, "whole number"),
    ({"lot": dict(HOLDING["lot"], price="0")}, "above zero"),
    ({"lot": dict(HOLDING["lot"], acquired_on="2099-01-01")}, "future"),
    ({"lot": dict(HOLDING["lot"], acquired_on="yesterday")}, "YYYY-MM-DD"),
])
def test_bad_holdings_are_refused_with_reasons(server, change, words):
    s, r = call(server, "POST", "/api/holdings", dict(HOLDING, preview=False, **change))
    assert s == 400 and words in r["error"]


def test_watchlist_add_and_remove(server, ws):
    s, _ = call(server, "POST", "/api/watchlist", {"instrument_id": "ZX-PAINTS"})
    assert s == 200
    s, _ = call(server, "POST", "/api/watchlist/remove", {"instrument_id": "ZX-PAINTS"})
    assert s == 200
    assert call(server, "POST", "/api/watchlist/remove", {"instrument_id": "ZX-PAINTS"})[0] == 404


def test_price_sync_is_refused_in_the_demo(server):
    s, r = call(server, "POST", "/api/prices/sync", {})
    assert s == 400 and "synthetic" in r["error"]


def test_every_write_is_audited(server, ws):
    call(server, "POST", "/api/paper/orders", ORDER)
    call(server, "POST", "/api/paper/orders", dict(ORDER, book_id="MANUAL-1", request_key="web-test-0003"))
    with connect_portfolio(ws.db) as conn:
        rows = conn.execute("SELECT endpoint, ok FROM web_audit ORDER BY audit_id").fetchall()
    assert [(r["endpoint"], r["ok"]) for r in rows] == [("/api/paper/orders", 1), ("/api/paper/orders", 0)]


def test_page_script_sends_the_token_and_confirms_first():
    js = (ROOT / "web" / "static" / "app.js").read_text(encoding="utf-8")
    assert '"X-Zavix-Token": state.token' in js and "confirmBox(" in js and "/api/paper/orders/preview" in js
