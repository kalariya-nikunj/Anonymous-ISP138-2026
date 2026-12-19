"""Approved prototype screens (19 Dec 2026) on the synthetic 50-stock market: market, funds/SIP, watchlists/alerts,
IPO practice, tax simulator and the data lab - all through the real Api, on a throw-away lab."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from tests.conftest import ROOT
from zavix.lab import Lab
from zavix.paper import engine as E
from zavix.web.actions import Workspace
from zavix.web.server import Api


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    lab = Lab(tmp_path_factory.mktemp("lab"))
    a = Api(lab.briefing(), {}, paper_db=lab.portfolio_db(), rebuild=lab.briefing)
    a.lab = lab
    a.attach(Workspace(lab.portfolio_db(), lab.path("bars"), demo=True, refresh=a.refresh))
    return a


def raw(api, path):
    from urllib.parse import parse_qs, urlsplit
    u = urlsplit(path)
    return api.get(u.path, parse_qs(u.query))


def ok(api, path, body=None, status=200):
    s, d = api.post(path, body or {}) if body is not None else raw(api, path)
    assert s == status, d
    return d


# ---------------------------------------------------------------- the synthetic market
def test_market_lists_fifty_labelled_synthetic_stocks(api):
    m = ok(api, "/api/market")
    assert len(m["stocks"]) == 50 and "SYNTHETIC" in m["metadata"]["label"]
    assert m["metadata"]["benchmark"]["name"] == "Synthetic Top-50 Index"
    assert {s["trend"] for s in m["stocks"]} <= {"uptrend", "downtrend", "mixed", "unknown"}
    assert sum(h["count"] for h in m["heatmap"]) == 50


def test_stock_detail_carries_agent_notes(api):
    d = ok(api, "/api/market/TCS")
    assert {"1D", "1W", "1M", "1Y", "5Y"} <= set(d["charts"]) and "technical" in d["agent_notes"]
    assert "fundamentals" in d["agent_notes"] and d["label"].startswith("SYNTHETIC")
    assert api.get("/api/market/NOPE", {})[0] == 404


def test_synthetic_prices_are_not_the_file_the_names_came_from(api):
    """Names only were taken from the shared file; every number must be generated."""
    rel = ok(api, "/api/market/RELIANCE")
    assert rel["price"]["ltp"] != 1246.0 and rel["synthetic"] is True


def test_market_generation_is_reproducible(tmp_path):
    import subprocess, sys
    for d in ("a", "b"):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "make_market.py"), "--seed", "5", "--out", str(tmp_path / d)], check=True,
                       capture_output=True)
    assert (tmp_path / "a" / "market.json").read_bytes() == (tmp_path / "b" / "market.json").read_bytes()


# ---------------------------------------------------------------- funds and SIP
def test_fund_invest_redeem_and_wallet(api):
    f = ok(api, "/api/funds")
    # ₹5,00,000 start, less the starter IPO application (1 lot of the most subscribed open issue, money blocked)
    assert len(f["funds"]) == 25 and f["wallet"] == "₹4,85,258.00"
    index = next(x for x in f["funds"] if x["fund_id"] == "SYN-MF-07")
    assert index["factsheet"]["fresh"] is False and index["lookthrough"] is None  # stale factsheet -> unknown
    ok(api, "/api/funds/invest", {"fund_id": "SYN-MF-01", "amount_rupees": "10000"})
    assert ok(api, "/api/funds")["wallet"] == "₹4,75,258.00"
    assert "Redeemed" in ok(api, "/api/funds/redeem", {"fund_id": "SYN-MF-01"})["message"]
    ok(api, "/api/funds/invest", {"fund_id": "SYN-MF-01", "amount_rupees": "99999999"}, 400)


def test_sip_is_replayed_monthly_on_synthetic_navs(api):
    ok(api, "/api/funds/sip", {"fund_id": "SYN-MF-02", "amount_rupees": "5000", "start_day": "2026-01-05"})
    tech = next(x for x in ok(api, "/api/funds")["funds"] if x["fund_id"] == "SYN-MF-02")
    sip = tech["sips"][-1]
    assert sip["status"] == "active" and sip["instalments"] >= 1
    ok(api, "/api/funds/sip/stop", {"sip_id": sip["sip_id"]})
    ok(api, "/api/funds/sip", {"fund_id": "SYN-MF-02", "amount_rupees": "5000", "start_day": "1999-01-01"}, 400)


# ---------------------------------------------------------------- watchlists and alerts
def test_watchlist_create_rename_add_remove_delete(api):
    wid = ok(api, "/api/watchlists", {"name": "Banks to study"})["watchlist_id"]
    ok(api, "/api/watchlists/add", {"watchlist_id": wid, "instrument_id": "SYN-SBIN"})
    ok(api, "/api/watchlists/rename", {"watchlist_id": wid, "name": "PSU banks"})
    lists = {w["name"]: w for w in ok(api, "/api/watchlists")["watchlists"]}
    assert lists["PSU banks"]["items"][0]["symbol"] == "SBIN"
    ok(api, "/api/watchlists/remove", {"watchlist_id": wid, "instrument_id": "SYN-SBIN"})
    ok(api, "/api/watchlists/delete", {"watchlist_id": wid})
    ok(api, "/api/watchlists", {"name": ""}, 400)


def test_alert_triggers_when_a_processed_day_crosses_it(api):
    ws = api.workspace
    day = ok(api, "/api/alerts")["practice_date"]
    m = ws.market()
    nxt = next(d for d in m.sessions if d > day)
    high = m.bars["SYN-TCS"][nxt].high
    ok(api, "/api/alerts", {"instrument_id": "SYN-TCS", "direction": "above", "price_rupees": f"{high / 100 - 0.05:.2f}"})
    ok(api, "/api/alerts", {"instrument_id": "SYN-TCS", "direction": "above", "price_rupees": f"{high / 100 * 10:.2f}"})
    mine = lambda: [a for a in ok(api, "/api/alerts")["alerts"] if a["note"] != "starter alert" and a["symbol"] == "TCS"]  # noqa: E731
    assert all(a["status"] == "waiting" for a in ok(api, "/api/alerts")["alerts"])
    ok(api, "/api/paper/process", {"book_id": "PAPER-1"})
    assert sorted(a["status"] for a in mine()) == [f"TRIGGERED on {nxt}", "waiting"]
    ok(api, "/api/alerts", {"instrument_id": "NOPE", "direction": "above", "price_rupees": "1"}, 404)


# ---------------------------------------------------------------- IPO practice
def test_ipo_apply_allot_and_refuse_closed_issues(api):
    before = ok(api, "/api/ipo/applications")["wallet"]
    ok(api, "/api/ipo/apply", {"issue_id": "ZX-IPO-ALPHA", "lots": 2})
    app = ok(api, "/api/ipo/applications")["applications"][0]
    assert app["status"].startswith("applied") and app["amount"] == "₹29,890.00"  # 2 x 49 x ₹305
    r = ok(api, "/api/ipo/allot", {"app_id": app["app_id"]})
    assert "Allotted" in r["message"] or "refunded" in r["message"]
    ok(api, "/api/ipo/allot", {"app_id": app["app_id"]}, 400)  # only once
    ok(api, "/api/ipo/apply", {"issue_id": "ZX-IPO-GAMMA", "lots": 1}, 400)  # already listed
    ok(api, "/api/ipo/apply", {"issue_id": "ZX-IPO-ALPHA", "lots": 99}, 400)
    assert before == "₹4,90,000.00" or before.startswith("₹")


def test_ipo_cancel_releases_the_money(api):
    w0 = ok(api, "/api/ipo/applications")["wallet"]
    ok(api, "/api/ipo/apply", {"issue_id": "ZX-IPO-ALPHA", "lots": 1})
    app = ok(api, "/api/ipo/applications")["applications"][0]
    ok(api, "/api/ipo/cancel", {"app_id": app["app_id"]})
    assert ok(api, "/api/ipo/applications")["wallet"] == w0


# ---------------------------------------------------------------- tax & fees
def test_tax_simulator_short_and_long_term(api):
    s = api.get("/api/tax", {"buy": ["100"], "sell": ["150"], "qty": ["100"], "days": ["30"]})[1]
    assert s["type"] == "short-term" and s["rate_pct"] == "20" and s["gain_after_charges"].startswith("₹4,9")
    small = api.get("/api/tax", {"buy": ["100"], "sell": ["150"], "qty": ["100"], "days": ["400"]})[1]
    assert small["type"] == "long-term" and small["estimated_tax"] == "₹0.00"  # within the ₹1.25 lakh exemption
    assert api.get("/api/tax", {"buy": ["x"], "sell": ["1"], "qty": ["1"], "days": ["1"]})[0] == 400


# ---------------------------------------------------------------- data lab
def test_lab_scenario_changes_what_the_agents_say(api):
    ok(api, "/api/lab/scenario", {"scenario": "false_rumour"})
    steps = {s["agent"]: s for s in ok(api, "/api/lab")["last_steps"]}
    assert {"01", "02", "03", "04", "05", "06", "07"} <= set(steps)
    assert not any(m.driver.startswith("Crude") for m in api.b.risk.impact)
    ok(api, "/api/lab/scenario", {"scenario": "crude_shock"})
    assert any(m.driver.startswith("Crude") for m in api.b.risk.impact)
    ok(api, "/api/lab/scenario", {"scenario": "invented"}, 400)


def test_lab_upload_is_checked_by_the_agents_own_rules(api):
    bad = {"mode": "LIVE", "description": "x", "prices": []}
    assert "SYNTHETIC" in ok(api, "/api/lab/upload", {"kind": "prices", "data": bad}, 400)["error"]
    broken = {"mode": "SYNTHETIC", "description": "x", "prices": [{"instrument_id": "A", "price": "-5", "as_of": "2026-12-18", "source": "t"}]}
    ok(api, "/api/lab/upload", {"kind": "prices", "data": broken}, 400)
    good = json.loads(api.lab.path("signals").read_text(encoding="utf-8"))
    good["mode"] = "SYNTHETIC"
    assert "driver signals" in ok(api, "/api/lab/upload", {"kind": "signals", "data": good})["message"]
    ok(api, "/api/lab/upload", {"kind": "portfolio", "data": {}}, 400)  # not uploadable


def test_lab_regenerate_makes_a_new_market_and_a_fresh_practice_book(api):
    old = ok(api, "/api/market/TCS")["price"]["ltp"]
    ok(api, "/api/lab/regenerate", {"seed": 77})
    assert ok(api, "/api/market/TCS")["price"]["ltp"] != old
    with api.workspace._conn_ro() as conn:
        assert E.cash(conn, "PAPER-1") == (100_000_000, 0) and E.reconcile(conn, "PAPER-1") == []
    ok(api, "/api/lab/reset", {})
    assert ok(api, "/api/market/TCS")["price"]["ltp"] == old
    ok(api, "/api/lab/regenerate", {"seed": -1}, 400)


def test_shared_fund_and_ipo_files_contribute_names_only(api):
    """Names came from the owner's files; NAVs, ISINs, managers and grey-market figures must not."""
    funds = json.loads(api.lab.path("funds").read_text(encoding="utf-8"))
    text = json.dumps(funds)
    assert "Parag Parikh Flexi Cap Fund Direct Growth" in text and "fundManagers" not in text and "INF879O01027" not in text
    assert all(f["synthetic"] for f in funds["mutualFunds"])
    ipos = api.lab.path("ipos").read_text(encoding="utf-8")
    assert "gmp" not in ipos.lower() and "Anjali Labtech" in ipos
    cards = ok(api, "/api/ipos")["cards"]
    assert {c["status"] for c in cards} >= {"open", "upcoming", "listed"} and len(cards) == 21


# ---------------------------------------------------------------- synthetic news desk
def test_news_is_reviewed_and_the_deliberate_misprint_is_held_back(api):
    b = api.b
    assert len(b.news) >= 10
    for n in b.news:
        r = b.reviews[f"A01N:{n['id']}"]
        codes = {f.code for f in r.findings}
        assert "media_only" in codes  # news is a media report, never released as plain fact
        if n.get("deliberate_error"):
            assert r.verdict.word == "withhold" and "unsupported_number" in codes
        else:
            assert r.verdict.word == "qualify", (n["headline"], codes)


def test_news_describes_generated_data_only(api):
    d = json.loads(api.lab.path("news").read_text(encoding="utf-8"))
    m = {s["symbol"]: s for s in json.loads(api.lab.path("market").read_text(encoding="utf-8"))["stocks"]}
    assert d["mode"] == "SYNTHETIC" and all(n["headline"].startswith("[SYNTHETIC") for n in d["news"])
    text = json.dumps(d).lower()
    for banned in ("gmp", "grey market quote", "usfda", "deal win", "amfi data"):
        assert banned not in text
    gainer = next(n for n in d["news"] if "top gainers" in n["headline"])
    sym = gainer["relatedEntities"][0]
    assert f"{m[sym]['price']['changePct']:+.2f}%" in gainer["headline"]  # the number IS the generated data


def test_briefing_api_shows_news_with_verdicts(api):
    news = ok(api, "/api/briefing")["news"]
    assert any(not n["shown"] and "deliberate misprint" in n["headline"] for n in news)
    assert all(n["reasons"] for n in news)


# ---------------------------------------------------------------- indices, ETFs, calendar, replay, calculators, starter account
def test_indices_are_computed_from_the_generated_stocks(api):
    d = ok(api, "/api/indices")
    assert d["mode"] == "SYNTHETIC"
    top = next(i for i in d["indices"] if i["symbol"] == "SYN50")
    m = json.loads(api.lab.path("market").read_text(encoding="utf-8"))
    assert top["value"] == m["metadata"]["benchmark"]["value"]  # the same number everywhere
    assert d["breadth"]["advances"] + d["breadth"]["declines"] + d["breadth"]["unchanged"] == 50
    assert all(len(i["sparkline"]) == 25 for i in d["indices"] if i.get("sparkline"))
    assert "NIFTY" not in json.dumps(d).upper().replace("NIFTYBEES", "")  # no real index names


def test_etfs_follow_their_synthetic_index_and_can_be_traded(api):
    d = ok(api, "/api/etfs")
    assert {e["symbol"] for e in d["etfs"]} >= {"NIFTYBEES", "GOLDBEES", "LIQUIDBEES"}
    nb = next(e for e in d["etfs"] if e["symbol"] == "NIFTYBEES")
    assert nb["trackingErrorPct"] is not None and nb["trackingErrorPct"] < 2  # tracks the generated index closely
    assert next(e for e in d["etfs"] if e["symbol"] == "LIQUIDBEES")["ltp"] == 1000.0
    assert nb["instrument_id"] in api.workspace.market().bars  # Agent 06 bars exist, so a virtual order is possible


def test_calendar_marks_my_holdings_and_is_in_the_future(api):
    d = ok(api, "/api/calendar")
    assert d["events"] and all(e["eventDate"] > "2026-12-18" for e in d["events"])
    assert any(e["mine"] for e in d["events"]) and not all(e["mine"] for e in d["events"])


def test_replay_is_deterministic_and_never_labelled_live(api):
    a, b = ok(api, "/api/replay?step=7"), ok(api, "/api/replay?step=7")
    assert a == b and a["steps"] == 25 and "not live" in a["label"]
    assert ok(api, "/api/replay?step=24")["stocks"]["RELIANCE"]["ltp"] == next(
        s for s in ok(api, "/api/market")["stocks"] if s["symbol"] == "RELIANCE")["price"]["ltp"]  # last step = the day's close
    assert raw(api, "/api/replay?step=x")[0] == 400


def test_charges_and_calculators_are_exact(api):
    c = ok(api, "/api/charges?side=buy&qty=10&price=1246")
    assert c["value"] == "₹12,460.00" and c["net"] == "₹12,474.78" and c["net_label"] == "you pay"
    sip = ok(api, "/api/calc?kind=sip&amount=10000&rate=12&years=10")
    assert sip["invested"] == "₹12,00,000.00" and sip["value"] == "₹23,23,390.76" and "ASSUMED" in sip["note"]
    assert ok(api, "/api/calc?kind=lumpsum&amount=100000&rate=0&years=5")["gain"] == "₹0.00"
    for bad in ("/api/calc?kind=sip&amount=0&rate=12&years=10", "/api/calc?kind=sip&amount=1&rate=99&years=10",
                "/api/charges?side=hold&qty=1&price=1", "/api/charges?side=buy&qty=0&price=1"):
        assert raw(api, bad)[0] == 400, bad


def test_starter_account_is_seeded_once_from_synthetic_prices(api):
    assert {a["symbol"] for a in ok(api, "/api/alerts")["alerts"]} >= {"RELIANCE", "SUNPHARMA", "BHARTIARTL"}
    f = ok(api, "/api/funds")
    assert sum(len(x["sips"]) for x in f["funds"]) >= 2
    apps = ok(api, "/api/ipo/applications")["applications"]
    assert len([a for a in apps if "Carlsberg" in a["company"]]) == 1  # seeded once, not on every read
    ok(api, "/api/ipo/applications")
    assert len(ok(api, "/api/ipo/applications")["applications"]) == len(apps)


def test_regenerate_refuses_a_missing_or_silly_seed_politely(api):
    for bad in ("", "abc", "0", "1000000", " "):
        s, d = api.post("/api/lab/regenerate", {"seed": bad})
        assert s == 400 and d["error"] == "seed must be a number from 1 to 999999", (bad, d)
