"""Milestone 5: the local website - API content, safety rules of the server, and the design kept unchanged."""

from __future__ import annotations

import http.client
import json
import re
import threading
from datetime import datetime

import pytest

from tests.conftest import MANIFEST, ROOT
from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.ipo import cli as ipo_cli
from zavix.agents.technical import cli as technical_cli
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.core.timeutil import IST
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file
from zavix.web.server import HOST, SECURITY_HEADERS, STATIC, Api, make_server

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
STATIC_FILES = ["index.html", "app.js", "app.css", "prototype.css"]


@pytest.fixture
def briefing(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    pdb = tmp_path / "portfolio.db"
    import_file(connect_portfolio(pdb), portfolio_cli.load_file(ROOT / "fixtures/portfolio/sample_portfolio.json"),
                origin="test")
    return run(BriefingInputs(as_of=MORNING, events_db=tmp_path / "test.db",
                              signal_files=[impact_cli.FIXTURES / "crude_shock.json"], portfolio_db=pdb, book="MANUAL-1",
                              prices=ROOT / "fixtures/portfolio/sample_prices.json", fundamentals=fundamentals_cli.FIXTURE,
                              bars=technical_cli.FIXTURE, ipos=ipo_cli.FIXTURE))


@pytest.fixture
def api(briefing):
    return Api(briefing, {"display_name": "Asha"})


@pytest.fixture
def server(api):
    srv = make_server(api, 0)  # port 0: any free port
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def request(srv, method, path, host=None):
    c = http.client.HTTPConnection(HOST, srv.server_address[1], timeout=10)
    headers = {"Host": host} if host else {}
    c.request(method, path, headers=headers)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r, body


# ---------------------------------------------------------------- API content

def test_overview_shows_reviewed_figures_with_dates_and_modes(api):
    status, o = api.get("/api/overview", {})
    assert status == 200 and o["greeting"] == "Good morning, Asha" and o["test_data"] is True
    assert o["kpis"]["value"] == "₹93,938.84" and o["kpis"]["pnl"] == "+₹689.24"
    assert all(t["note"] for t in o["ticker"])  # every strip item carries its date or period
    assert any("SYNTHETIC" in t["note"] for t in o["ticker"]) and any("STALE" in t["note"] for t in o["ticker"])
    assert o["review"]["held_back"] == 0


def test_every_page_answers(api):
    for path in ("/api/health", "/api/briefing", "/api/portfolio", "/api/companies", "/api/charts", "/api/ipos",
                 "/api/uncertain", "/api/search"):
        status, data = api.get(path, {})
        assert status == 200, path
    status, idx = api.get("/api/charts", {})
    assert [x["id"] for x in idx["items"]] == ["ZX-PAINTS", "ZX-UPSTREAM"]  # held or watched only


def test_chart_data_is_complete_reviewed_bars(api):
    status, c = api.get("/api/charts/ZX-PAINTS", {})
    assert status == 200 and len(c["bars"]) == 130 and len(c["sma50"]) == 130
    assert c["last_date"] == "2026-12-17"  # the incomplete 18 Dec bar is not drawn
    assert api.get("/api/charts/ZX-SPLITCO", {})[0] == 404  # not held or watched
    assert api.get("/api/charts/../../etc", {})[0] == 404


def test_portfolio_shows_lookthrough_and_watchlist_without_weight(api):
    _, p = api.get("/api/portfolio", {})
    fund = next(r for r in p["rows"] if "Index Fund" in r["name"])
    assert fund["lookthrough"] and fund["sector"] == "fund look-through"
    assert {w["name"] for w in p["watchlist"]} >= {"Zavix Example Fuel Retail Ltd (FICTIONAL)"}
    assert not any("Fuel Retail" in r["name"] for r in p["rows"])


def test_ipo_cards_never_show_grey_market_figures_and_offer_no_real_application(api):
    _, d = api.get("/api/ipos", {})
    text = json.dumps(d)
    assert "messaging group" not in text and "premium" not in text.lower()
    assert all("grey_market_quotes" in c for c in d["cards"]) and d["asba_guide"].startswith("https://investor.sebi.gov.in")
    alpha = next(c for c in d["cards"] if "Alpha" in c["company"])
    assert alpha["band"] == "₹290 - ₹305" and alpha["changes"]  # corrected terms


def test_assistant_endpoint_answers_and_refuses_orders(api):
    status, a = api.get("/api/ask", {"q": ["Meri holdings par kya asar hai?"]})
    assert status == 200 and "Aapki holdings" in a["answer"]
    _, r = api.get("/api/ask", {"q": ["Buy 100 shares of ZEXUP"]})
    assert r["answer"].startswith("I can't place, change or cancel any order")
    assert api.get("/api/ask", {"q": [""]})[0] == 400
    assert api.get("/api/ask", {"q": ["hi"], "lang": ["fr"]})[0] == 400


def test_overly_long_questions_are_cut(api):
    status, _ = api.get("/api/ask", {"q": ["what changed " * 200]})
    assert status == 200


def test_practice_books_view_is_read_only_and_reconciled(briefing, tmp_path):
    from zavix.paper.cli import run_demo
    db = tmp_path / "paper.db"
    assert run_demo(db, out=lambda *_: None) == []
    before = db.read_bytes()
    status, d = Api(briefing, {}, paper_db=db).get("/api/paper", {})
    assert status == 200 and d["available"] and d["prices"] == "SYNTHETIC"
    books = {b["book"]: b for b in d["books"]}
    assert set(books) == {"PAPER-1", "CLONE-1"} and all(b["reconciled"] for b in books.values())
    assert books["PAPER-1"]["cash"] == "₹10,00,000.00"  # after its reset
    assert "snapshot of MANUAL-1" in books["CLONE-1"]["snapshot"]
    assert db.read_bytes() == before  # looking never changes the ledger


def test_no_paper_database_is_said_plainly(api):
    assert api.get("/api/paper", {}) == (200, {"available": False})


# ---------------------------------------------------------------- the server's safety rules

def test_server_listens_on_this_computer_only(server):
    assert server.server_address[0] == "127.0.0.1"


def test_pages_have_strict_security_headers(server):
    r, body = request(server, "GET", "/")
    assert r.status == 200 and b"Zavix AI" in body
    for k, v in SECURITY_HEADERS.items():
        assert r.getheader(k) == v
    assert "script-src 'self'" in r.getheader("Content-Security-Policy")
    assert r.getheader("Set-Cookie") is None


def test_static_files_and_api_are_served_with_the_right_types(server):
    r, _ = request(server, "GET", "/app.js")
    assert r.getheader("Content-Type").startswith("application/javascript")
    r, body = request(server, "GET", "/api/overview")
    assert r.getheader("Content-Type").startswith("application/json") and r.getheader("Cache-Control") == "no-store"
    assert json.loads(body)["kpis"]["value"] == "₹93,938.84"


@pytest.mark.parametrize("method, status", [("POST", 403), ("PUT", 405), ("DELETE", 405), ("PATCH", 405)])
def test_changes_without_the_page_token_are_refused(server, method, status):
    """A bare POST (no Origin, no token, no JSON) is refused; other methods are never accepted (decision 0003)."""
    r, _ = request(server, method, "/api/overview")
    assert r.status == status


def test_requests_for_another_host_name_are_refused(server):
    """Blocks DNS-rebinding: a web page elsewhere cannot use a look-alike name to read this computer's data."""
    r, _ = request(server, "GET", "/api/portfolio", host="evil.example:8765")
    assert r.status == 403
    r, _ = request(server, "GET", "/api/portfolio", host="localhost:8765")
    assert r.status == 200


@pytest.mark.parametrize("path", ["/../config/web.toml", "/..%2Fconfig%2Fweb.toml", "/%2e%2e/pyproject.toml",
                                  "/data/portfolio.db", "/nope.html"])
def test_no_files_outside_the_static_folder(server, path):
    r, body = request(server, "GET", path)
    assert r.status == 404 and b"display_name" not in body and b"[build-system]" not in body


# ---------------------------------------------------------------- the page itself

def test_page_has_no_inline_scripts_or_handlers_and_no_outside_resources():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"\son[a-z]+\s*=", html)  # no onclick=... (blocked by the security policy anyway)
    assert re.findall(r"<script[^>]*>", html) == ['<script src="/app.js" defer>']
    for f in STATIC_FILES:
        text = (STATIC / f).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")  # an SVG name, not a download
        assert "http://" not in text and "cdn" not in text.lower() and "googleapis" not in text


def test_script_never_inserts_html_or_stores_anything():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "localStorage",
                      "sessionStorage", "document.cookie"):
        assert forbidden not in js, forbidden
    # Changes (decision 0003) go out in exactly one place, which always sends the page token.
    assert js.count('method: "POST"') == 1 and '"X-Zavix-Token": state.token' in js


def test_design_is_the_prototype_stylesheet_unchanged():
    proto = (ROOT / "references" / "prototype.html").read_text(encoding="utf-8").splitlines()
    start, end = proto.index("<style>"), proto.index("</style>")
    original = proto[start + 1:end]
    copied = (STATIC / "prototype.css").read_text(encoding="utf-8-sig").splitlines()
    assert copied[0].startswith("/* Copied unchanged")
    assert copied[1:] == original


def test_page_uses_the_prototype_building_blocks():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for cls in ("app-shell", "liquid-glass top-frame", "ticker-shell", "navbar", "search-pill", "hero-card",
                "kpi-group", "hide-btn", "main-grid", "workspace-card", "sidebar-stack", "modal-backdrop", "toast"):
        assert cls in html, cls
