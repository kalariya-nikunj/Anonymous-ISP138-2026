"""Local website API content, safety rules, preserved components and animation resources."""

from __future__ import annotations

import http.client
import json
import subprocess
import shutil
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
SCRIPTS = ["app.js", "screens.js", "market-world.js", "scenes.js", "galaxy.js", "galaxy-config.js", "live-video.js"]
STATIC_FILES = ["index.html", *SCRIPTS, "app.css", "prototype.css", "market.css", "galaxy.css", "live-video.css"]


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
    for script in SCRIPTS:
        r, _ = request(server, "GET", "/" + script)
        assert r.status == 200 and r.getheader("Content-Type").startswith("application/javascript")
    r, _ = request(server, "GET", "/market.css")
    assert r.status == 200 and r.getheader("Content-Type").startswith("text/css")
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
    assert re.findall(r"<script[^>]*>", html) == [
        '<script src="/app.js" defer>', '<script src="/screens.js" defer>',
        '<script type="module" src="/market-world.js">', '<script type="module" src="/galaxy.js">',
        '<script type="module" src="/live-video.js">',
    ]
    for f in STATIC_FILES:
        text = (STATIC / f).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")  # an SVG name, not a download
        # The local login handoff compares this origin without fetching a resource.
        text = text.replace('location.origin === "http://127.0.0.1:8765"', 'location.origin === "local"')
        assert "http://" not in text and "cdn" not in text.lower() and "googleapis" not in text


def test_script_never_inserts_html_or_stores_anything():
    js = "\n".join((STATIC / f).read_text(encoding="utf-8") for f in SCRIPTS)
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


# ---------------------------------------------------------------- optional on-device AI (isolated page, 19 Dec 2026)
def test_only_the_ai_page_may_run_wasm_or_reach_huggingface(server):
    main, _ = request(server, "GET", "/")
    ai, _ = request(server, "GET", "/ai.html")
    main_csp, ai_csp = main.getheader("Content-Security-Policy"), ai.getheader("Content-Security-Policy")
    assert "wasm-unsafe-eval" not in main_csp and "huggingface" not in main_csp and "hf.co" not in main_csp
    assert "script-src 'self' 'wasm-unsafe-eval'" in ai_csp
    assert "https://huggingface.co" in ai_csp and "https://*.hf.co" in ai_csp
    assert "frame-ancestors 'self'" in ai_csp and ai.getheader("X-Frame-Options") == "SAMEORIGIN"
    assert "frame-src 'self' https://www.youtube-nocookie.com;" in main_csp  # the news video is the only outside frame
    assert main_csp.count("https://") == 1 and main.getheader("X-Frame-Options") == "DENY"
    for name in ("/app.js", "/screens.js", "/app.css"):  # every other file keeps the strict policy
        r, _ = request(server, "GET", name)
        assert r.getheader("Content-Security-Policy") == main_csp, name


def test_ai_runtime_files_are_served_from_this_site_with_the_right_types(server):
    if not (STATIC / "transformers.min.js").exists():
        pytest.skip("the optional on-device AI runtime is not installed: run scripts\\fetch_ai_runtime.py")
    for name, ctype in (("/ort-wasm-simd-threaded.asyncify.wasm", "application/wasm"), ("/ort-wasm-simd-threaded.asyncify.mjs", "text/javascript"),
                        ("/transformers.min.js", "application/javascript"), ("/ai.js", "application/javascript")):
        r, body = request(server, "GET", name)
        assert r.status == 200 and r.getheader("Content-Type").startswith(ctype) and len(body) > 1000, name
    assert (STATIC / "LICENSE-transformers-js.txt").read_text(encoding="utf-8").lstrip().startswith("Apache License")


def test_ai_page_is_locked_down():
    js = (STATIC / "ai.js").read_text(encoding="utf-8")
    html = (STATIC / "ai.html").read_text(encoding="utf-8")
    assert "http://" not in js and "cdn" not in js.lower() and "fetch(" not in js  # the library fetches the model; this file does not
    assert "env.useWasmCache = false" in js and 'wasmPaths = { mjs: "/ort-wasm' in js  # the runtime is loaded from this site, not a CDN
    assert "e.origin !== location.origin" in js and "e.source !== parentWindow" in js  # only our own page may talk to it
    assert 'postMessage(msg, location.origin)' in js  # and it answers only that page
    assert 'MODEL = "HuggingFaceTB/SmolLM2-360M-Instruct"' in js and 'dtype: "q4f16"' in js  # the model is pinned
    assert re.findall(r"<script[^>]*>", html) == ['<script type="module" src="/ai.js">']
    for forbidden in ("localStorage", "document.cookie", "eval(", "innerHTML"):
        assert forbidden not in js


def test_the_parent_only_trusts_its_own_frame_and_keeps_ai_opt_in():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "e.origin !== location.origin" in js and "e.source !== AI.frame.contentWindow" in js
    assert 'AI_LANGS = ["en", "hinglish"]' in js  # Hindi and Gujarati keep the written answers
    assert 'state: "off"' in js and "confirmBox(\"Turn on the on-device AI?\"" in js  # nothing downloads until the visitor agrees
    assert "aiStart();" in js and js.count("aiStart()") == 2  # the function and its single caller


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to run the page's checking code")
def test_the_numbers_and_advice_check_on_ai_text():
    """Runs the page's real aiCheck() in Node: an invented number, advice wording or an empty text must be refused."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    code = js[js.index("const AI_LANGS"):js.index("function aiStart")]
    harness = code + """
    const facts = ["TCS - Tata Consultancy Services (IT Services): synthetic close ₹2,684.95 (-1.15% today), 52-week range ₹2,181.25 to ₹2,772.10, P/E 62.7."];
    const cases = {
      ok: aiCheck("TCS closed at ₹2,684.95, down 1.15% today. Its 52-week range is ₹2,181.25 to ₹2,772.10 and its P/E is 62.7.", facts),
      comma: aiCheck("The synthetic close of Tata Consultancy is 2684.95 and its 52-week range is 2181.25 to 2772.10.", facts),
      invented: aiCheck("The synthetic close of Tata Consultancy is ₹2,999.00 today.", facts),
      extra: aiCheck("The synthetic close of Tata Consultancy is ₹2,684.95 and it rose 3% today.", facts),
      advice: aiCheck("You should buy Tata Consultancy at its synthetic close of ₹2,684.95.", facts),
      predict: aiCheck("The synthetic close of Tata Consultancy is ₹2,684.95 and it will rise soon.", facts),
      empty: aiCheck("", facts),
      long: aiCheck("x".repeat(1000), facts),
      junk: aiCheck("QUESTION", facts),
      echo: aiCheck("FACTS: TCS closed at 2684.95 and the QUESTION is about TCS today", facts),
      offtopic: aiCheck("The weather in Mumbai is pleasant during the winter months.", facts),
      invented_prose: aiCheck("TCS is a leading company with a strong track record of delivering quality services worldwide.", facts),
      half_range: aiCheck("The synthetic close of Tata Consultancy is ₹2,684.95 and its 52-week range goes up to ₹2,772.10.", facts),
      other_fact: aiCheck("The synthetic close of Tata Consultancy is the best, ₹1,000.00.", ["Best fund: Alpha +70.81%.", "Tata Consultancy synthetic close 1,000.00 today."]),
    };
    console.log(JSON.stringify(cases));
    """
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30, check=True).stdout
    r = json.loads(out)
    assert r["ok"] == "" and r["comma"] == ""  # a faithful rewording passes (commas do not matter)
    assert "2999.00" in r["invented"] and "number 3" in r["extra"]
    assert "advice" in r["advice"] and "advice" in r["predict"] and r["empty"] and r["long"]
    assert "added words" in r["invented_prose"] and "one end of a range" in r["half_range"] and ("not in the sources" in r["other_fact"] or "top fact" in r["other_fact"])
    assert "short" in r["junk"] and "instructions" in r["echo"] and "facts" in r["offtopic"]  # junk text is refused even with no numbers


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to run the page's checking code")
def test_the_check_on_real_outputs_of_the_small_model():
    """Answers SmolLM2-360M and Qwen2.5-0.5B really gave in the browser (19 Dec 2026): good ones pass, bad ones are refused."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    code = js[js.index("const AI_LANGS"):js.index("function aiStart")]
    harness = code + """
    const tcs = ["TCS - Tata Consultancy Services Ltd. (IT Services): synthetic close ₹2,684.95 (-1.15% today), 52-week range ₹2,181.25 to ₹2,772.10, P/E 62.7, market value ₹2,889,093 crore."];
    const ipo = ["Anjali Labtech Ltd. (synthetic data) (mainboard): open now; price band ₹730-₹768, lot 20, minimum application ₹15,360.00; opening date 2026-12-16, closing date 2026-12-22."];
    const gain = ["Biggest gainers today: JSWSTEEL +5.10%; ONGC +4.33%; ADANIPORTS +4.26%; ETERNAL +3.25%; TITAN +2.90%."];
    const etf = ["NIFTYBEES - Nippon India ETF Nifty 50 BeES (Equity - Large Cap): ₹292.75 (+0.62% today), +23.58% over 1 year; follows Synthetic Top-50 Index; tracking error 0.48%; expense ratio 0.04%."];
    const r = {
      qwen_junk: aiCheck("QUESTION", tcs, "Tell me about TCS"),
      smol_invented: aiCheck("TCS, Tata Consultancy Services Ltd., is a leading IT consulting firm based in Mumbai, India. It provides services such as IT solutions, business process management, and technology implementation.", tcs, "Tell me about TCS"),
      smol_echo: aiCheck("Reliance share price", tcs, "Reliance share price"),
      smol_half_band: aiCheck("Anjali Labtech IPO price band is ₹768.", ipo, "Anjali Labtech IPO price band"),
      smol_good_ipo: aiCheck("Anjali Labtech IPO price band: ₹730-₹768, lot 20, minimum application ₹15,360.00.", ipo, "Anjali Labtech IPO price band"),
      smol_good_list: aiCheck("The top gainers today are:\\n\\n- JSWSTEEL +5.10%\\n- ONGC +4.33%\\n- ADANIPORTS +4.26%\\n- ETERNAL +3.25%\\n- TITAN +2.90%", gain, "Top gainers today"),
      smol_flipped: aiCheck("- The largest gains today: JSWSTEEL +5.10%; ONGC +4.33%.\\n\\n- The largest losses today: JSWSTEEL -1.70%; ONGC -4.33%.", gain, "Top gainers today"),
      smol_repeats: aiCheck("- Biggest gains today: JSWSTEEL +5.10%; ONGC +4.33%; ADANIPORTS +4.26%.\\n\\n- What are the biggest gains today?\\n- What are the biggest gains today?", gain, "kaun sa stock sabse zyada badha"),
      smol_short_good: aiCheck("NIFTYBEES tracking error: 0.48%", etf, "NIFTYBEES tracking error"),
    };
    console.log(JSON.stringify(r));
    """
    r = json.loads(subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30, check=True).stdout)
    for good in ("smol_good_ipo", "smol_good_list", "smol_short_good"):
        assert r[good] == "", (good, r[good])
    for bad in ("qwen_junk", "smol_invented", "smol_echo", "smol_half_band", "smol_flipped", "smol_repeats"):
        assert r[bad] != "", bad


def test_the_data_lab_refreshes_the_page_header_after_every_change():
    """Found by testing the website (20 Dec 2026): the header kept the old value and claim counts after a Data Lab change."""
    js = (STATIC / "screens.js").read_text(encoding="utf-8")
    assert "state.cache = {}; return loadShell().then(render)" in js


def test_the_ai_runtime_is_kept_out_of_git_and_installed_with_a_checked_download():
    """GitHub's scanner blocks transformers.min.js (false 'Mistral key'), so it is fetched by a script with pinned checksums."""
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    script = (ROOT / "scripts" / "fetch_ai_runtime.py").read_text(encoding="utf-8")
    for f in ("transformers.min.js", "ort-wasm-simd-threaded.asyncify.mjs", "ort-wasm-simd-threaded.asyncify.wasm"):
        assert f"web/static/{f}" in ignore and f in script
    assert "transformers-4.3.2.tgz" in script and "onnxruntime-web-1.31.0-dev.20260914-8d85527a0.tgz" in script
    assert len(re.findall(r"[0-9a-f]{64}", script)) == 3  # one SHA-256 per file
    for f in ("transformers.min.js", "ort-wasm-simd-threaded.asyncify.wasm", "ort-wasm-simd-threaded.asyncify.mjs"):  # if present, they match
        p = STATIC / f
        if p.exists():
            import hashlib
            assert hashlib.sha256(p.read_bytes()).hexdigest() in script, f
