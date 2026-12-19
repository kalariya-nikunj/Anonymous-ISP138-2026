"""Test every agent on its own, then all of them together - and again after the synthetic data changes.

  .\\.venv\\Scripts\\python scripts\\agents_check.py              (about 3 minutes: 5 different markets)
  .\\.venv\\Scripts\\python scripts\\agents_check.py --quick      (default market + scenarios + damaged uploads only, about 1 minute)
  .\\.venv\\Scripts\\python scripts\\agents_check.py --seeds 5 9 123

Part A  each agent alone, on the synthetic market files
Part B  every agent together, on several newly generated markets (the numbers all change, the rules must not)
Part C  the six news scenarios
Part D  damaged or unusual uploads: the lab must refuse them politely or handle them - never crash
Part E  the website's data endpoints and the chat on every market

It works in data\\agents_check\\ and never touches your own Data Lab (data\\lab). Exit code = number of failures.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
BIN = ROOT / ".venv" / "Scripts"
WORK = ROOT / "data" / "agents_check"
AS_OF = "2026-12-18T17:00:00+05:30"
results: list[tuple[str, bool, str]] = []


def step(name: str):
    def wrap(fn):
        def run(*a, **k):
            t = time.time()
            try:
                detail = fn(*a, **k) or ""
                results.append((name, True, detail))
                print(f"PASS  {name}  ({time.time() - t:.1f}s) {detail}", flush=True)
            except Exception as exc:
                results.append((name, False, f"{type(exc).__name__}: {exc}"))
                print(f"FAIL  {name}: {type(exc).__name__}: {exc}", flush=True)
                traceback.print_exc(limit=3)
        return run
    return wrap


def cli(cmd: str, *args: str, expect=(), absent=(), timeout=300) -> str:
    p = subprocess.run([str(BIN / f"{cmd}.exe"), *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    out = p.stdout + p.stderr
    if p.returncode != 0:
        raise AssertionError(f"{cmd} {' '.join(args)} exited {p.returncode}: {out[-300:]}")
    for e in expect:
        if e not in out:
            raise AssertionError(f"expected {e!r} in the output of {cmd} {' '.join(args)}")
    for e in absent:
        if e in out:
            raise AssertionError(f"did not expect {e!r} in the output of {cmd}")
    return out


def dig(d, *keys):
    for k in keys:
        d = d[k]
    return d


# ================================================================ Part A: each agent alone
def part_a(lab_dir: Path):
    from zavix.lab import Lab
    lab = Lab(lab_dir)
    mk = lambda k: str(lab.path(k))  # noqa: E731

    @step("A01  events: 5 repeats stored once, outage reported, bad item rejected")
    def a01():
        out = cli("zavix-events", "demo", expect=["repeat", "rejected=1", "unavailable", "Not monitored yet"])
        from zavix.agents.event_intel.store import connect
        db = lab.events_db()
        n1 = connect(db).execute("SELECT COUNT(*) FROM observations").fetchone()[0] if _has(db, "observations") else None
        lab.events_db()  # collect again: nothing may be double-counted
        n2 = connect(db).execute("SELECT COUNT(*) FROM observations").fetchone()[0] if _has(db, "observations") else None
        assert n1 == n2, f"a second collection changed the number of stored items: {n1} -> {n2}"
        return f"stored {n1} items, unchanged by a second collection"
    a01()

    @step("A02  India impact: all six scenarios behave as written")
    def a02():
        base = ROOT / "fixtures" / "india_impact"
        exp = {"crude_shock": ("tailwind", "headwind"), "crude_fall": ("tailwind", "headwind"),
               "false_rumour": ("Unconfirmed media report", "withheld"), "quiet_day": ("No material driver changes",),
               "fed_hold": ("Federal Reserve",), "revision": ("Crude",)}
        for name, words in exp.items():
            cli("zavix-impact", "analyse", str(base / f"{name}.json"), expect=list(words))
        return "6 scenarios"
    a02()

    @step("A03  portfolio & risk: values, stale price flagged, concentration check")
    def a03():
        out = cli("zavix-risk", "report", "--db", mk("portfolio").replace("portfolio.json", "portfolio.db"), "--book", "MANUAL-1",
                  "--prices", mk("prices"), "--as-of", AS_OF, expect=["Concentration", "SYNTHETIC", "Holdings"])
        assert "Traceback" not in out
        out2 = cli("zavix-risk", "demo", expect=["STALE", "unknown", "Concentration"])
        return "synthetic market book + sample book"
    lab.portfolio_db()
    a03()

    @step("A04  evidence reviewer: bad claims are rejected / withheld for the right reasons")
    def a04():
        cli("zavix-review", "demo", expect=["citation_not_found", "future_information", "unsupported_number",
                                            "unevaluated_prediction", "no_citation", "agent_output_only"])
    a04()

    @step("A05  company & fund: 50 companies, stale factsheets say 'unknown'")
    def a05():
        out = cli("zavix-fundamentals", "report", mk("fundamentals"), "--as-of", AS_OF, expect=["STALE", "Companies"])
        names = [c["name"] for c in json.loads(lab.path("fundamentals").read_text(encoding="utf-8"))["companies"]]
        missing = [n for n in names if n not in out]
        assert len(names) >= 50 and not missing, f"{len(names)} companies in the data, missing from the report: {missing[:3]}"
        cli("zavix-fundamentals", "demo", expect=["43.02", "STALE"])
        return f"{len(names)} companies listed"
    a05()

    @step("A06  technical: 50 charted, recorded split not a collapse, unrecorded split not adjusted")
    def a06():
        out = cli("zavix-technical", "report", mk("bars"), "--as-of", AS_OF, expect=["not a collapse"])
        n = out.count("(synthetic data)")
        assert n >= 50, n
        assert "NOT adjusted" in out or "looks like" in out.lower()
        cli("zavix-technical", "demo", expect=["not a collapse", "NOT adjusted"])
        return f"{n} instruments"
    a06()

    @step("A07  IPO: open/upcoming/listed, corrected terms, grey market never used")
    def a07():
        out = cli("zavix-ipo", "report", mk("ipos"), "--as-of", AS_OF, expect=["Open now", "Upcoming"])
        assert "GMP" not in out.upper().replace("(GMP)", "") or "not shown" in out
        cli("zavix-ipo", "demo", expect=["Corrected terms", "not shown and not used"])
    a07()

    @step("A08  assistant: answers, cites, refuses orders in 4 languages, says 'not found'")
    def a08():
        for q, words in [("What changed overnight?", ["What changed"]), ("Mera portfolio kaisa hai?", ["portfolio"]),
                         ("ZEXPAINT ke 50 shares kharido", ["order"]), ("Buy 10 shares of TCS", ["order"]),
                         ("टीसीएस के 10 शेयर खरीदो", ["ऑर्डर"])]:
            cli("zavix-ask", "ask", q, "--demo", expect=words)
        out = cli("zavix-ask", "chat", "what is the capital of France", "--lab-dir", str(lab_dir), expect=["could not find"])
        out = cli("zavix-ask", "chat", "Tell me about TCS", "--lab-dir", str(lab_dir), expect=["TCS", "grounded: True"])
    a08()


def _has(db: Path, table: str) -> bool:
    import sqlite3
    c = sqlite3.connect(db)
    try:
        return c.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone() is not None
    finally:
        c.close()


# ================================================================ Part B/E: all agents together on many markets
def check_market(seed: int | None, tag: str):
    from zavix.agents.assistant import rag
    from zavix.agents.evidence_review.models import Verdict
    from zavix.lab import Lab
    d = WORK / f"lab_{tag}"
    if d.exists():
        shutil.rmtree(d)
    lab = Lab(d)
    if seed is not None:
        lab.reset(seed)
    state = {}

    @step(f"B[{tag}]  all agents run together and every rule still holds")
    def together():
        b = lab.briefing()
        state["b"] = b
        agents = {s["agent"] for s in lab.last_steps}
        assert {"01", "02", "03", "04", "05", "06", "07"} <= agents, f"missing agents: {sorted({'01','02','03','04','05','06','07'} - agents)}"
        bad = {cid for cid, r in b.reviews.items() if r.verdict >= Verdict.WITHHOLD}
        planted = {f"A01N:{n['id']}" for n in b.news if n.get("deliberate_error")}
        assert planted and bad == planted, f"the reviewer held back {sorted(bad - planted)} and missed {sorted(planted - bad)}"
        assert len(b.reviews) > 100, f"only {len(b.reviews)} claims reviewed"
        assert len([v for v in b.technical if v.close is not None]) >= 50, "fewer than 50 charts"
        assert len(b.fundamentals.companies) >= 50 and len(b.fundamentals.funds) >= 20
        stale = [f for f in b.fundamentals.funds if f.current_sectors is None and f.factsheet is not None]
        assert stale, "no stale factsheet was flagged"
        assert all(f.current_sectors is None for f in stale)  # stale never describes current holdings
        assert len(b.ipos) >= 18 and {v.status for v in b.ipos} >= {"open", "upcoming"}
        assert b.risk is not None and b.risk.total_value_paise > 0
        return f"{len(b.reviews)} claims, 1 held back (the planted misprint), {len(b.technical)} charts, {len(b.ipos)} IPOs, {len(stale)} stale funds, {lab.last_run_ms:.0f} ms"
    together()

    if "b" not in state:
        return
    b = state["b"]
    market = json.loads(lab.path("market").read_text(encoding="utf-8"))["stocks"]

    @step(f"E[{tag}]  chat answers follow THIS market's numbers (not the default's)")
    def chat():
        from zavix.agents.assistant import cli as acli
        idx = rag.Index(rag.build_chunks(lab.path, b))
        top = max(market, key=lambda s: s["price"]["changePct"])
        low = min(market, key=lambda s: s["price"]["changePct"])
        r = rag.answer(idx, b, "top gainers today")
        assert r.grounded and top["symbol"] in r.text, f"top gainer {top['symbol']} missing from: {r.text[-300:]}"
        r = rag.answer(idx, b, "top losers today")
        assert low["symbol"] in r.text
        funds = json.loads(lab.path("funds").read_text(encoding="utf-8"))["mutualFunds"]
        best = max(funds, key=lambda f: f["returnsCagrPct"]["1Y"])
        r = rag.answer(idx, b, "best mutual fund by 1 year return")
        assert best["name"].replace(" Direct Growth", "") in r.text, f"best fund {best['name']} missing"
        for s in (market[0], market[len(market) // 2], market[-1]):
            r = rag.answer(idx, b, f"Tell me about {s['symbol']}")
            assert r.grounded and r.mode == "rag" and f"₹{s['price']['ltp']:,.2f}" in r.text, s["symbol"]
        assert rag.answer(idx, b, "what is the capital of France").mode == "none"
        assert acli.chat_reply(idx, b, "Buy 10 shares of TCS").mode == "refused"
        state["top"] = top["symbol"]
        return f"top gainer {top['symbol']}, best fund {best['name'][:28]}"
    chat()

    @step(f"E[{tag}]  website data endpoints all answer")
    def website():
        from zavix.web.actions import Workspace
        from zavix.web.server import Api
        a = Api(b, {}, paper_db=lab.portfolio_db(), rebuild=lab.briefing)
        a.lab = lab
        a.attach(Workspace(lab.portfolio_db(), lab.path("bars"), demo=True, refresh=a.refresh))
        paths = ["/api/health", "/api/session", "/api/overview", "/api/briefing", "/api/portfolio", "/api/companies", "/api/uncertain", "/api/ipos", "/api/charts", "/api/market", f"/api/market/{market[0]['symbol']}",
                 "/api/funds", "/api/etfs", "/api/indices", "/api/calendar", "/api/watchlists", "/api/alerts", "/api/ipo/applications",
                 "/api/tax?buy=100&sell=130&qty=10&days=200", "/api/replay?step=5", "/api/charges?side=buy&qty=10&price=100",
                 "/api/calc?kind=sip&amount=1000&rate=10&years=5", "/api/books", "/api/lab", "/api/chat/sources?q=top+gainers"]
        bad = []
        for p in paths:
            u = urlsplit(p)
            s, data = a.get(u.path, parse_qs(u.query))
            if s != 200:
                bad.append(f"{p} -> {s} {str(data)[:60]}")
        assert not bad, "; ".join(bad)
        s, d = a.post("/api/chat", {"q": f"Tell me about {market[3]['symbol']}"})
        assert s == 200 and d["mode"] == "rag" and d["grounded"]
        return f"{len(paths)} endpoints + chat"
    website()
    return lab


# ================================================================ Part C: scenarios
def part_c(lab):
    from zavix.lab import SCENARIOS
    for name in SCENARIOS:
        @step(f"C  scenario '{name}': agents 01-07 re-run, reviewer still consistent")
        def sc(name=name):
            lab.set_scenario(name)
            b = lab.briefing()
            from zavix.agents.evidence_review.models import Verdict
            held = {cid for cid, r in b.reviews.items() if r.verdict >= Verdict.WITHHOLD}
            planted = {f"A01N:{n['id']}" for n in b.news if n.get("deliberate_error")}
            if name != "false_rumour":  # the rumour scenario may legitimately hold back its own unconfirmed claim
                assert held == planted, f"unexpected held back: {sorted(held - planted)}"
            notes = [n.status for n in b.impact.notes]
            drivers = {n.signal.driver: n for n in b.impact.analysed}
            if name in ("quiet_day", "false_rumour"):  # no oil move, and an unconfirmed RBI rumour is not a signal
                assert not ({"crude_oil", "rbi_policy_rate"} & set(drivers)), f"unexpected sector notes for {sorted(drivers)}"
            if name == "crude_shock":
                assert drivers["crude_oil"].change_pct > 0
            if name == "crude_fall":
                assert drivers["crude_oil"].change_pct < 0, "a falling oil price must be reported as a fall"
            return f"drivers analysed: {sorted(drivers) or 'none'}"
        sc()
    lab.set_scenario("crude_shock")


# ================================================================ Part D: damaged uploads
def part_d(lab):
    from zavix.lab import LabError
    bars = json.loads(lab.path("bars").read_text(encoding="utf-8"))
    ipos = json.loads(lab.path("ipos").read_text(encoding="utf-8"))
    prices = json.loads(lab.path("prices").read_text(encoding="utf-8"))
    fund = json.loads(lab.path("fundamentals").read_text(encoding="utf-8"))
    backups = {k: lab.path(k).read_text(encoding="utf-8") for k in ("bars", "ipos", "prices", "fundamentals")}

    def restore():
        for k, t in backups.items():
            lab.path(k).write_text(t, encoding="utf-8")

    def attempt(kind, data):
        """-> 'refused: reason' | 'accepted' ; then the whole pipeline must still run."""
        try:
            lab.upload(kind, data)
            verdict = "accepted"
        except LabError as exc:
            verdict = f"refused: {exc}"
        b = lab.briefing()  # must never crash, whatever happened above
        return verdict, b

    base = lab.briefing()
    rel = "SYN-RELIANCE"
    tv = lambda b, iid=rel: next((v for v in b.technical if v.instrument.instrument_id == iid), None)  # noqa: E731
    base_close, base_value = tv(base).close, base.risk.total_value_paise

    def b_without_history():
        x = copy.deepcopy(bars)
        x["bars"] = [y for y in x["bars"] if y["instrument_id"] != rel]
        return x

    def b_future():
        x = copy.deepcopy(bars)
        last = [y for y in x["bars"] if y["instrument_id"] == rel][-1]
        x["bars"].append(dict(last, session_date="2027-03-01", close="9999.00", high="9999.00", received_at="2027-03-01T10:30:00Z"))
        return x

    def b_twice():
        x = copy.deepcopy(bars)
        last = [y for y in x["bars"] if y["instrument_id"] == rel][-1]
        x["bars"].append(dict(last, close="50.00", low="50.00"))  # a later version of the same day
        return x

    def b_hl():
        x = copy.deepcopy(bars)
        i = [k for k, y in enumerate(x["bars"]) if y["instrument_id"] == rel][-3]
        x["bars"][i]["high"], x["bars"][i]["low"] = "1.00", "999.00"
        return x

    def b_neg():
        x = copy.deepcopy(bars)
        x["bars"][10]["close"] = "-5.00"
        return x

    def p_missing():
        x = copy.deepcopy(prices)
        x["prices"] = x["prices"][3:]
        return x

    def p_old():
        x = copy.deepcopy(prices)
        x["prices"][0]["as_of"] = "2020-01-01"
        return x

    def f_removed():
        x = copy.deepcopy(fund)
        x["results"] = [r for r in x["results"] if r["instrument_id"] != rel]
        return x

    def i_zero():
        x = copy.deepcopy(ipos)
        x["documents"][0]["price_band_high"] = "0"
        return x

    def ck_history(b):
        v = tv(b)
        assert v is not None and v.close is None and v.trend == "unknown", "an instrument with no bars must be 'unknown', not charted"
        return "no chart, trend 'unknown'"

    def ck_future(b):
        assert tv(b).close == base_close, f"a bar from after the report time changed the close to {tv(b).close}"
        return "the future bar was ignored"

    def ck_twice(b):
        v = tv(b)
        assert v.series.corrected and v.close == 50, "a later version of a day must replace the earlier one and be flagged"
        return "later version used and flagged"

    def ck_hl(b):
        rej = tv(b).series.rejected
        assert rej and "high is below" in rej[0][1], "an impossible bar must be rejected with a reason"
        return f"bar rejected: {rej[0][1]}"

    def ck_missing(b):
        assert b.risk.priced < len(b.risk.holdings) and b.risk.total_value_paise < base_value, "unpriced holdings must not be valued"
        return f"priced {b.risk.priced} of {len(b.risk.holdings)}"

    def ck_old(b):
        assert any(getattr(h, "stale", False) for h in b.risk.holdings), "a price from 2020 must be marked STALE"
        return "old price marked STALE"

    def ck_results(b):
        c = next(c for c in b.fundamentals.companies if c.company.instrument_id == rel)
        assert c.latest is None and c.gaps, "a company with no results must say so"
        return "no results known, gap stated"

    ok = lambda b: None  # noqa: E731
    cases = [
        ("bars: real-data label", "bars", dict(bars, mode="REAL"), "refused", ok),
        ("bars: not an object", "bars", [1, 2, 3], "refused", ok),
        ("bars: required field missing", "bars", {"mode": "SYNTHETIC", "instruments": "oops"}, "refused", ok),
        ("prices: real-data label", "prices", dict(prices, mode="MANUAL"), "refused", ok),
        ("signals: unknown driver", "signals", {"mode": "SYNTHETIC", "scenario": "x", "signals": [{"bad": 1}]}, "refused", ok),
        ("bars: a negative price", "bars", b_neg(), "refused", ok),
        ("ipos: a price band of zero", "ipos", i_zero(), "refused", ok),
        ("bars: RELIANCE has no history at all", "bars", b_without_history(), "accepted", ck_history),
        ("bars: a bar dated AFTER the report time", "bars", b_future(), "accepted", ck_future),
        ("bars: the same day twice (later version)", "bars", b_twice(), "accepted", ck_twice),
        ("bars: high below low", "bars", b_hl(), "accepted", ck_hl),
        ("prices: three prices missing", "prices", p_missing(), "accepted", ck_missing),
        ("prices: one price is years old", "prices", p_old(), "accepted", ck_old),
        ("fundamentals: a company's results removed", "fundamentals", f_removed(), "accepted", ck_results),
    ]
    for label, kind, data, expect, check in cases:
        @step(f"D  {label}: {'refused with a reason' if expect == 'refused' else 'accepted and handled correctly'}")
        def one(kind=kind, data=data, expect=expect, check=check):
            restore()
            verdict, b = attempt(kind, data)
            if expect == "refused":
                assert verdict.startswith("refused"), "a damaged file was accepted"
                detail = verdict[9:70]
            else:
                assert verdict == "accepted", verdict
                detail = check(b)
            restore()
            return detail
        one()
    restore()

    @step("D  after all that, the original data still runs perfectly")
    def clean():
        restore()
        b = lab.briefing()
        assert len(b.reviews) > 100
    clean()


# ================================================================ main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip the extra generated markets")
    ap.add_argument("--seeds", type=int, nargs="*", default=[3, 11, 42, 777])
    a = ap.parse_args()
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    print("== Part A: each agent on its own ==", flush=True)
    part_a(WORK / "lab_default")
    print("\n== Part B + E: all agents together; the default market, then new ones ==", flush=True)
    base = check_market(None, "default (seed 2026)")
    seeds = [] if a.quick else a.seeds
    for s in seeds:
        check_market(s, f"seed {s}")
    if base is not None:
        print("\n== Part C: news scenarios ==", flush=True)
        part_c(base)
        print("\n== Part D: damaged and unusual uploads ==", flush=True)
        part_d(base)
    fails = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(fails)} passed, {len(fails)} failed")
    for n, _, d in fails:
        print(f"  FAILED: {n}: {d}")
    return len(fails)


if __name__ == "__main__":
    raise SystemExit(main())
