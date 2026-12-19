"""End-to-end check of the whole project, as a user would run it.

  .\\.venv\\Scripts\\python scripts\\e2e_check.py            (offline: every demo + website flows on sample data)
  .\\.venv\\Scripts\\python scripts\\e2e_check.py --online   (also fetches real Tej HQ end-of-day prices)

It never touches your real records: the "real mode" website flow runs on a temporary copy in data\\e2e\\.
Each step prints PASS or FAIL; the exit code is the number of failures.
"""

from __future__ import annotations

import argparse
import http.client
import json
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / ".venv" / "Scripts"
WORK = ROOT / "data" / "e2e"
results: list[tuple[str, bool, str]] = []


def step(name: str):
    def wrap(fn):
        def run(*a, **k):
            t = time.time()
            try:
                detail = fn(*a, **k) or ""
                results.append((name, True, detail))
                print(f"PASS  {name}  ({time.time() - t:.1f}s) {detail}")
            except Exception as exc:  # report and continue
                results.append((name, False, f"{type(exc).__name__}: {exc}"))
                print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
                traceback.print_exc(limit=2)
        return run
    return wrap


def cli(cmd: str, *args: str, expect: list[str] = (), code: int = 0, timeout: int = 300) -> str:
    exe = BIN / f"{cmd}.exe"
    p = subprocess.run([str(exe), *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    out = p.stdout + p.stderr
    if p.returncode != code:
        raise AssertionError(f"{cmd} {' '.join(args)} exited {p.returncode}: {out[-400:]}")
    for e in expect:
        if e not in out:
            raise AssertionError(f"{cmd} {' '.join(args)}: expected {e!r} in output")
    return out


# ---------------------------------------------------------------- every command-line tool

def offline_tools() -> None:
    step("01 events demo")(lambda: cli("zavix-events", "demo", expect=["repeat"]) and None)()
    step("02 India impact demo")(lambda: cli("zavix-impact", "demo", expect=["tailwind", "headwind"]) and None)()
    step("03 portfolio & risk demo")(lambda: cli("zavix-risk", "demo", expect=["₹93,938.84"]) and None)()
    step("04 evidence review demo")(lambda: cli("zavix-review", "demo", expect=["reject", "citation_not_found"]) and None)()
    step("05 company & fund demo")(lambda: cli("zavix-fundamentals", "demo", expect=["43.02", "STALE"]) and None)()
    step("06 technical demo")(lambda: cli("zavix-technical", "demo", expect=["not a collapse", "NOT adjusted"]) and None)()
    step("07 IPO demo")(lambda: cli("zavix-ipo", "demo", expect=["Corrected terms", "not shown and not used"]) and None)()
    step("08 assistant demo (4 languages)")(lambda: cli("zavix-ask", "demo", expect=["Written to"]) and None)()
    step("briefing demo (all agents)")(lambda: cli("zavix-brief", "demo", expect=["Held back by the reviewer"]) and None)()
    step("paper trading demo")(lambda: cli("zavix-paper", "demo", expect=["reconcile live + restored copies: OK"]) and None)()
    step("assistant refuses orders")(lambda: cli("zavix-ask", "ask", "ZEXPAINT ke 50 shares kharido", "--demo",
                                                 expect=["practice order bhi nahi"]) and None)()


# ---------------------------------------------------------------- website, through real HTTP

class Site:
    def __init__(self, api, ws):
        from zavix.web.server import make_server
        self.api = api
        self.srv = make_server(api, 0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def req(self, method, path, body=None, ok=(200,)):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        h = {"Accept": "application/json"}
        data = None
        if method == "POST":
            h |= {"Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json", "X-Zavix-Token": self.api.token}
            data = json.dumps(body or {}).encode()
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        raw = r.read()
        c.close()
        out = json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode("utf-8", "replace")
        if r.status not in ok:
            raise AssertionError(f"{method} {path} -> {r.status}: {out}")
        return out

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def website_demo() -> None:
    from zavix.agents.technical import cli as technical_cli
    from zavix.briefing import cli as briefing_cli
    from zavix.portfolio import cli as portfolio_cli
    from zavix.web.actions import Workspace
    from zavix.web.server import Api

    db = WORK / "demo_portfolio.db"
    if db.exists():
        db.unlink()
    portfolio_cli.DEFAULT_DB = db  # the demo briefing loads the sample into this copy
    b = briefing_cli.build_demo_briefing()
    api = Api(b, {}, paper_db=db, rebuild=briefing_cli.build_demo_briefing)
    api.workspace = Workspace(db, technical_cli.FIXTURE, demo=True, refresh=api.refresh)
    s = Site(api, api.workspace)
    try:
        @step("web demo: every page's data loads")
        def _():
            for p in ("/", "/app.js", "/app.css", "/prototype.css"):
                s.req("GET", p)
            for p in ("/api/overview", "/api/briefing", "/api/portfolio", "/api/companies", "/api/charts", "/api/ipos",
                      "/api/uncertain", "/api/search", "/api/paper", "/api/books", "/api/instruments",
                      "/api/orders?book=PAPER-1", "/api/charts/ZX-PAINTS"):
                s.req("GET", p)
            return "17 resources"
        _()

        @step("web demo: assistant in four languages + order refusal")
        def _():
            for q in ("Give me the morning summary", "आज का सारांश बताइए", "Aaj ka saar batao", "આજનો સારાંશ આપો"):
                assert "₹93,938.84" in s.req("GET", "/api/ask?q=" + quote(q))["answer"], q
            assert "can't place" in s.req("GET", "/api/ask?q=Buy%2010%20shares")["answer"]
        _()

        @step("web demo: full virtual trade (check, place, fill, sell, stop, kill switch, reset)")
        def _():
            o = {"book_id": "PAPER-1", "request_key": "e2e-buy-0001", "instrument_id": "ZX-UPSTREAM", "side": "buy",
                 "type": "market", "qty": "40", "validity": "gtc"}
            assert s.req("POST", "/api/paper/orders/preview", o)["ok"]
            s.req("POST", "/api/paper/orders", o)
            r = s.req("POST", "/api/paper/process", {"book_id": "PAPER-1"})
            assert any("FILLED 40" in x for x in r["log"]), r
            stop = dict(o, request_key="e2e-stop-0001", side="sell", type="stop", trigger_rupees="200.00", qty="40")
            s.req("POST", "/api/paper/orders", stop)
            sell = dict(o, request_key="e2e-sell-0001", side="sell", type="market", qty="10")
            err = s.req("POST", "/api/paper/orders", sell, ok=(400,))  # all 40 reserved by the stop
            assert "unreserved" in err["error"], err
            k = s.req("POST", "/api/paper/kill-switch", {"book_id": "PAPER-1", "on": True})
            assert k["summary"]["kill_switch"] and k["summary"]["reconciled"]
            s.req("POST", "/api/paper/kill-switch", {"book_id": "PAPER-1", "on": False})
            s.req("POST", "/api/paper/orders", sell)
            for _ in range(3):
                s.req("POST", "/api/paper/process", {"book_id": "PAPER-1"})
            d = s.req("GET", "/api/orders?book=PAPER-1")
            assert d["summary"]["reconciled"] and d["positions"][0]["units"] == 30, d["positions"]
            r = s.req("POST", "/api/paper/reset", {"book_id": "PAPER-1", "confirm": "PAPER-1"})
            assert r["summary"]["cash"] == "₹10,00,000.00"
            return "40 bought, 10 sold, books balance"
        _()

        @step("web demo: add a real holding, it appears everywhere")
        def _():
            h = {"preview": False, "instrument": {"isin": "INE002A01018", "nse_symbol": "E2ETEST", "name": "E2E Test (MADE UP)",
                                                  "sector": "paints"},
                 "lot": {"quantity": "3", "price": "100.00", "fees": "1.00", "acquired_on": "2026-01-05"}}
            s.req("POST", "/api/holdings", h)
            p = s.req("GET", "/api/portfolio")
            assert any(r["name"] == "E2E Test (MADE UP)" for r in p["rows"]), "holding missing from portfolio page"
            assert any(x["name"] == "E2E Test (MADE UP)" for x in s.req("GET", "/api/search")["items"])
        _()

        @step("web demo: clone of real holdings is isolated")
        def _():
            c = s.req("POST", "/api/paper/books", {"kind": "clone", "cash_rupees": "50000"})
            assert c["summary"]["reconciled"]
            lots_before = s.req("GET", "/api/books")["books"]
            manual = next(x for x in lots_before if x["kind"] == "manual")
            o = {"book_id": c["book"], "request_key": "e2e-clone-sell1", "instrument_id": "ZX-UPSTREAM", "side": "sell",
                 "type": "market", "qty": "50", "validity": "gtc"}
            s.req("POST", "/api/paper/orders", o)
            manual_after = next(x for x in s.req("GET", "/api/books")["books"] if x["kind"] == "manual")
            assert manual["lots"] == manual_after["lots"]
        _()

        @step("web demo: safety refusals over HTTP")
        def _():
            c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=20)
            c.request("POST", "/api/paper/orders", body=b"{}", headers={"Content-Type": "application/json"})
            assert c.getresponse().status == 403
            c.close()
            s.req("POST", "/api/paper/orders", {"book_id": "MANUAL-1", "request_key": "e2e-manual-01",
                                                 "instrument_id": "ZX-PAINTS", "side": "buy", "type": "market", "qty": "1"},
                  ok=(400,))
        _()
    finally:
        s.close()


def website_real(online: bool) -> None:
    """Real mode on a temporary portfolio: real Tej HQ end-of-day prices (approved), real-format holdings."""
    from zavix.prices import cli as prices_cli
    from zavix.web import cli as web_cli
    from zavix.web.actions import Workspace
    from zavix.web.server import Api

    db = WORK / "real_portfolio.db"
    for f in (db,):
        if f.exists():
            f.unlink()
    a = web_cli.build_parser().parse_args(["--portfolio-db", str(db)])
    b = web_cli.real_briefing(a)
    api = Api(b, {}, paper_db=db, rebuild=lambda: web_cli.real_briefing(a))
    api.workspace = Workspace(db, a.bars, demo=False, refresh=api.refresh, sync_prices=web_cli.sync_prices if online else None)
    s = Site(api, api.workspace)
    try:
        @step("web real: starts with no holdings and says so")
        def _():
            assert s.req("GET", "/api/portfolio")["has_portfolio"] is False
            assert s.req("GET", "/api/books")["books"] == []
        _()

        @step("web real: add RELIANCE and TCS holdings (real ISINs, test quantities)")
        def _():
            for isin, sym, name, sector, qty, px, day in [
                ("INE002A01018", "RELIANCE", "Reliance Industries", "", "10", "1300.00", "2026-06-15"),
                ("INE467B01029", "TCS", "Tata Consultancy Services", "it_services", "4", "3100.00", "2026-05-04")]:
                body = {"instrument": {"isin": isin, "nse_symbol": sym, "name": name, "sector": sector},
                        "lot": {"quantity": qty, "price": px, "fees": "20", "acquired_on": day}}
                pv = s.req("POST", "/api/holdings", dict(body, preview=True))
                assert pv["preview"] and pv["new_company"]
                s.req("POST", "/api/holdings", dict(body, preview=False))
            assert next(x for x in s.req("GET", "/api/books")["books"] if x["kind"] == "manual")["lots"] == 2
        _()

        if online:
            @step("web real: fetch Tej HQ end-of-day prices for the holdings")
            def _():
                r = s.req("POST", "/api/prices/sync", {})
                assert any("ok, latest" in x for x in r["log"]), r["log"]
                return "; ".join(r["log"][:2])
            _()
        else:
            print("SKIP  web real: Tej HQ fetch (run with --online)")

        @step("web real: portfolio valued on END OF DAY prices, labelled honestly")
        def _():
            o = s.req("GET", "/api/overview")
            if not online and not Path(a.prices).exists():
                return "no price file yet (offline)"
            assert o["kpis"] and "END OF DAY" in o["modes"], o["modes"]
            assert not o["test_data"]
            p = s.req("GET", "/api/portfolio")
            assert all(r["value"] != "unknown" for r in p["rows"]), p["rows"]
            return f"value {o['kpis']['value']}, P&L {o['kpis']['pnl']}"
        _()

        @step("web real: practice copy of real holdings, virtual sell, nothing waits")
        def _():
            c = s.req("POST", "/api/paper/books", {"kind": "clone", "cash_rupees": "100000"})
            book = c["book"]
            insts = {x["symbol"]: x["id"] for x in s.req("GET", "/api/instruments")["items"]}
            o = {"book_id": book, "request_key": "e2e-real-sell1", "instrument_id": insts["RELIANCE"], "side": "sell",
                 "type": "limit", "limit_rupees": "5000.00", "qty": "5", "validity": "gtc"}
            pv = s.req("POST", "/api/paper/orders/preview", o)
            assert pv["ok"], pv
            s.req("POST", "/api/paper/orders", o)
            r = s.req("POST", "/api/paper/process", {"book_id": book})
            assert "No new prices yet" in r["message"], r["message"]
            d = s.req("GET", "/api/orders?book=" + book)
            assert d["summary"]["reconciled"] and d["orders"][0]["status"] == "open"
            return f"{book}: limit sell waiting for the next end-of-day prices"
        _()

        @step("web real: charts drawn from real daily bars")
        def _():
            items = s.req("GET", "/api/charts")["items"]
            if not items:
                return "no bars yet (offline)"
            ch = s.req("GET", "/api/charts/" + items[0]["id"])
            assert len(ch["bars"]) > 100
            return f"{items[0]['name']}: {len(ch['bars'])} bars to {ch['last_date']}"
        _()
    finally:
        s.close()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--online", action="store_true", help="also fetch real end-of-day prices from Tej HQ")
    p.add_argument("--skip-cli", action="store_true")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    WORK.mkdir(parents=True, exist_ok=True)
    if not a.skip_cli:
        offline_tools()
    website_demo()
    website_real(a.online)
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    for name, _, why in failed:
        print(f"  FAIL {name}: {why}")
    return len(failed)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    raise SystemExit(main())
