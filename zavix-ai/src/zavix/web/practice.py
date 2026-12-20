"""Endpoints for the prototype screens approved on 19 Dec 2026 - all SYNTHETIC data, all virtual money:

Reads  GET  /api/market, /api/market/<SYMBOL>, /api/funds, /api/watchlists, /api/alerts, /api/ipo/applications,
            /api/tax?buy=&sell=&qty=&days=, /api/lab
            (approved later the same day) /api/indices, /api/etfs, /api/calendar, /api/replay?step=, /api/charges?side=&qty=&price=,
            /api/calc?kind=sip|lumpsum&amount=&rate=&years=
Writes POST /api/funds/invest|redeem|sip|sip/stop, /api/watchlists (create) |/rename|/delete,
            /api/alerts|/api/alerts/delete, /api/ipo/apply|cancel|allot, /api/lab/scenario|regenerate|upload|run|reset

The practice wallet (funds and IPOs) is separate from the trading ledger: ₹5,00,000 of virtual money.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from contextlib import closing
from datetime import date, datetime, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from pathlib import Path

from zavix.core.money import format_inr
from zavix.paper import engine as E
from zavix.paper.rules import fees, load_config

from .actions import WriteError, _rupees

ROOT = Path(__file__).resolve().parents[3]
WALLET_START = 50_000_000  # ₹5,00,000 in paise
SCHEMA = """
CREATE TABLE IF NOT EXISTS practice_wallet (id INTEGER PRIMARY KEY CHECK (id = 1), cash_paise INTEGER NOT NULL CHECK (cash_paise >= 0));
CREATE TABLE IF NOT EXISTS fund_txns (txn_id INTEGER PRIMARY KEY AUTOINCREMENT, fund_id TEXT NOT NULL, day TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('invest','redeem')), amount_paise INTEGER NOT NULL, nav TEXT NOT NULL, units TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sip_plans (sip_id INTEGER PRIMARY KEY AUTOINCREMENT, fund_id TEXT NOT NULL, amount_paise INTEGER NOT NULL
    CHECK (amount_paise > 0), start_day TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', stopped_day TEXT);
CREATE TABLE IF NOT EXISTS price_alerts (alert_id INTEGER PRIMARY KEY AUTOINCREMENT, instrument_id TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (direction IN ('above','below')), price_paise INTEGER NOT NULL CHECK (price_paise > 0),
    created_day TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS ipo_apps (app_id INTEGER PRIMARY KEY AUTOINCREMENT, issue_id TEXT NOT NULL, lots INTEGER NOT NULL CHECK (lots > 0),
    price_paise INTEGER NOT NULL, amount_paise INTEGER NOT NULL, applied_day TEXT NOT NULL, status TEXT NOT NULL,
    allotted_lots INTEGER NOT NULL DEFAULT 0, listing_price_paise INTEGER, result_paise INTEGER);
CREATE TABLE IF NOT EXISTS practice_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def ensure(conn, starter: Path | None = None) -> None:
    conn.executescript(SCHEMA)
    if conn.execute("SELECT 1 FROM practice_wallet").fetchone() is None:
        conn.execute("INSERT INTO practice_wallet VALUES (1, ?)", (WALLET_START,))
        conn.commit()
    if starter is not None and starter.exists() and conn.execute("SELECT 1 FROM practice_meta WHERE key='starter'").fetchone() is None:
        _seed_starter(conn, _json(starter))


def _seed_starter(conn, st: dict) -> None:
    """Once per practice database: the starter SIPs, price alerts and IPO application (all SYNTHETIC, virtual money)."""
    if st.get("mode") != "SYNTHETIC":
        return
    with conn:
        for x in st.get("sips", []):
            conn.execute("INSERT INTO sip_plans (fund_id, amount_paise, start_day) VALUES (?,?,?)",
                         (x["fund_id"], int(Decimal(x["amount_rupees"]) * 100), x["start_day"]))
        for x in st.get("alerts", []):
            conn.execute("INSERT INTO price_alerts (instrument_id, direction, price_paise, created_day, note) VALUES (?,?,?,?,?)",
                         (x["instrument_id"], x["direction"], int(Decimal(x["price_rupees"]) * 100), "2026-12-18", x.get("note", "")))
        conn.execute("INSERT INTO practice_meta VALUES ('starter', ?)", (json.dumps(st.get("ipo_applications", [])),))


def _seed_ipo_apps(api) -> None:
    """The starter IPO application needs Agent 07's view of the issue, so it is placed on first use."""
    ws = api.workspace
    with closing(ws._conn()) as conn:
        row = conn.execute("SELECT value FROM practice_meta WHERE key='starter'").fetchone()
        if row is None or row[0] in ("", "[]", "done"):
            return
        for x in json.loads(row[0]):
            try:
                ipo_apply(api, conn, x)
            except WriteError:
                pass  # issue no longer open in this dataset, or not enough virtual money
        with conn:
            conn.execute("UPDATE practice_meta SET value='done' WHERE key='starter'")


def _wallet(conn) -> int:
    return conn.execute("SELECT cash_paise FROM practice_wallet").fetchone()[0]


def _wallet_add(conn, paise: int) -> None:
    if _wallet(conn) + paise < 0:
        raise WriteError(f"not enough virtual money in the practice wallet ({format_inr(_wallet(conn))} left)")
    conn.execute("UPDATE practice_wallet SET cash_paise = cash_paise + ?", (paise,))


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _clock(ws) -> str:
    """The practice date: the paper book's replay date, or the last market day."""
    s = ws.market().sessions
    with ws._conn_ro() as conn:
        row = conn.execute("SELECT sim_date FROM paper_settings ORDER BY book_id").fetchone()
    return (row[0] if row and row[0] else None) or (s[-1] if s else date.today().isoformat())


# ---------------------------------------------------------------- market
def market(api) -> dict:
    lab = api.lab
    m = _json(lab.path("market"))
    tech = {v.instrument.instrument_id: v for v in api.b.technical}
    rows, heat = [], {}
    for s in m["stocks"]:
        v = tech.get(s["instrument_id"])
        rows.append({k: s[k] for k in ("rank", "symbol", "instrument_id", "name", "sector", "sector_id", "price", "range52Week",
                                       "fundamentals", "performancePct")}
                    | {"spark": [c["close"] for c in s["charts"]["1M"]], "trend": v.trend.split(" ")[0] if v and v.close else "unknown",
                       "rsi": str(v.rsi) if v and v.rsi is not None else None})
        h = heat.setdefault(s["sector"], {"sector": s["sector"], "cap": 0, "w": 0.0, "count": 0})
        h["cap"] += s["fundamentals"]["marketCapCr"]
        h["w"] += s["fundamentals"]["marketCapCr"] * s["price"]["changePct"]
        h["count"] += 1
    sectors = sorted(({"sector": h["sector"], "changePct": round(h["w"] / h["cap"], 2), "count": h["count"],
                       "marketCapCr": h["cap"]} for h in heat.values()), key=lambda x: -x["marketCapCr"])
    return {"metadata": m["metadata"], "stocks": rows, "heatmap": sectors}


def market_detail(api, symbol: str) -> tuple[int, dict]:
    m = _json(api.lab.path("market"))
    s = next((x for x in m["stocks"] if x["symbol"] == symbol), None)
    if s is None:
        return 404, {"error": "no such stock in the synthetic market"}
    iid = s["instrument_id"]
    v = next((t for t in api.b.technical if t.instrument.instrument_id == iid), None)
    notes = {}
    if v is not None and v.close is not None:
        notes["technical"] = {"trend": v.trend, "weekly": v.weekly_trend, "rsi": str(v.rsi), "atr": str(v.atr),
                              "volatility": f"{v.volatility_pct}%", "support": [str(x) for x in v.support],
                              "resistance": [str(x) for x in v.resistance], "patterns_today": v.patterns_today,
                              "flags": v.flags, "gaps": v.gaps}
    if api.b.fundamentals:
        c = next((c for c in api.b.fundamentals.companies if c.company.instrument_id == iid), None)
        if c and c.latest:
            notes["fundamentals"] = {"quarter": str(c.latest.period_end), "revenue_cr": str(c.latest.revenue),
                                     "revenue_yoy": str(c.revenue_yoy) if c.revenue_yoy is not None else None,
                                     "profit_yoy": str(c.profit_yoy) if c.profit_yoy is not None else None,
                                     "ebitda_margin": str(c.ebitda_margin), "flags": c.flags, "gaps": c.gaps}
    reviewed = [{"text": r.claim.text, "verdict": r.verdict.word} for cid, r in api.b.reviews.items() if iid in cid]
    return 200, {**s, "agent_notes": notes, "reviewed_claims": reviewed, "label": m["metadata"]["label"]}


# ---------------------------------------------------------------- funds
def _navs(api) -> dict[str, list[dict]]:
    return {f["fund_id"]: f for f in _json(api.lab.path("funds"))["funds"]}


def _nav_on(f: dict, day: str) -> dict:
    hist = [x for x in f["nav_history"] if x["date"] <= day]
    return hist[-1] if hist else f["nav_history"][0]


def _sip_numbers(f: dict, plan, upto: str) -> tuple[int, Decimal, int, int]:
    """A monthly SIP replayed over the synthetic NAV history: one instalment on the first NAV day of each month."""
    end = plan["stopped_day"] or upto
    units, paid, months, seen = Decimal(0), 0, 0, set()
    for x in f["nav_history"]:
        if x["date"] < plan["start_day"] or x["date"] > end or x["date"][:7] in seen:
            continue
        seen.add(x["date"][:7])
        units += (Decimal(plan["amount_paise"]) / 100 / Decimal(str(x["nav"]))).quantize(Decimal("0.0001"), ROUND_DOWN)
        paid += plan["amount_paise"]
        months += 1
    nav = Decimal(str(_nav_on(f, upto)["nav"]))
    value = int((units * nav * 100).quantize(Decimal(1), ROUND_HALF_UP))
    return months, units, paid, value


def _sip_value(f: dict, plan, upto: str) -> dict:
    months, units, paid, value = _sip_numbers(f, plan, upto)
    return {"instalments": months, "invested": format_inr(paid), "units": str(units), "value": format_inr(value),
            "gain": ("+" if value >= paid else "") + format_inr(value - paid)}


def dashboard_positions(api, conn) -> list[tuple[str, str | None, int, int]]:
    """Wallet fund positions as (id, sector, market value, remaining cost) in paise."""
    if api.lab is None:
        return []
    navs = _navs(api)
    day = _clock(api.workspace)
    positions = {}
    for txn in conn.execute("SELECT * FROM fund_txns ORDER BY txn_id"):
        units, cost = positions.get(txn["fund_id"], (Decimal(0), 0))
        if txn["kind"] == "invest":
            units += Decimal(txn["units"])
            cost += txn["amount_paise"]
        else:
            units -= Decimal(txn["units"])
            cost = 0 if units <= 0 else cost
        positions[txn["fund_id"]] = units, cost
    result = []
    for fid, (units, cost) in positions.items():
        if units <= 0 or fid not in navs:
            continue
        nav = _nav_on(navs[fid], day)
        value = int((units * Decimal(str(nav["nav"])) * 100).quantize(Decimal(1), ROUND_HALF_UP))
        result.append((fid, None, value, cost))
    for plan in conn.execute("SELECT * FROM sip_plans"):
        if plan["fund_id"] not in navs:
            continue
        _, units, paid, value = _sip_numbers(navs[plan["fund_id"]], plan, day)
        if units:
            result.append((f"SIP-{plan['sip_id']}", None, value, paid))
    for row in conn.execute("SELECT app_id, amount_paise FROM ipo_apps WHERE status LIKE 'applied%'"):
        result.append((f"IPO-{row['app_id']}", None, row["amount_paise"], row["amount_paise"]))
    return result


def funds(api) -> dict:
    day = _clock(api.workspace)
    navs = _navs(api)
    looks = {f.fund_id: f for f in (api.b.fundamentals.funds if api.b.fundamentals else [])}
    with api.workspace._conn_ro() as conn:
        txns = conn.execute("SELECT * FROM fund_txns ORDER BY txn_id").fetchall()
        sips = conn.execute("SELECT * FROM sip_plans ORDER BY sip_id").fetchall()
        wallet = _wallet(conn)
    out = []
    for fid, f in navs.items():
        nav = _nav_on(f, day)
        units = sum((Decimal(t["units"]) * (1 if t["kind"] == "invest" else -1) for t in txns if t["fund_id"] == fid), Decimal(0))
        cost = sum(t["amount_paise"] * (1 if t["kind"] == "invest" else -1) for t in txns if t["fund_id"] == fid)
        value = int((units * Decimal(str(nav["nav"])) * 100).quantize(Decimal(1), ROUND_HALF_UP))
        lt = looks.get(fid)
        hist = f["nav_history"]
        ret_1y = round((hist[-1]["nav"] / hist[0]["nav"] - 1) * 100, 2)
        out.append({"fund_id": fid, "name": f["name"], "category": f["category"], "expense_ratio_pct": f["expense_ratio_pct"],
                    "nav": nav["nav"], "nav_date": nav["date"], "return_1y_pct": ret_1y,
                    "nav_series": [x["nav"] for x in hist[::5]],
                    "units": str(units), "value": format_inr(value), "invested": format_inr(cost),
                    "lookthrough": ({k: str(v) for k, v in lt.current_sectors.items()} if lt and lt.current_sectors else None),
                    "factsheet": {"as_of": str(lt.factsheet.portfolio_as_of), "age_days": lt.age_days, "fresh": lt.fresh,
                                  "flags": lt.flags, "gaps": lt.gaps} if lt and lt.factsheet else None,
                    "sips": [dict(sip_id=p["sip_id"], amount=format_inr(p["amount_paise"]), start=p["start_day"], status=p["status"],
                                  **_sip_value(f, p, day)) for p in sips if p["fund_id"] == fid]})
    return {"practice_date": day, "wallet": format_inr(wallet), "funds": out,
            "note": "Synthetic NAVs. Virtual money from the practice wallet. Not advice."}


def _fund(api, body) -> dict:
    f = _navs(api).get(str(body.get("fund_id", "")))
    if f is None:
        raise WriteError("unknown fund", 404)
    return f


def fund_invest(api, conn, body) -> dict:
    f = _fund(api, body)
    amount = _rupees(body.get("amount_rupees", ""), "amount")
    if amount < 10000:
        raise WriteError("the minimum practice investment is ₹100")
    day = _clock(api.workspace)
    nav = _nav_on(f, day)
    units = (Decimal(amount) / 100 / Decimal(str(nav["nav"]))).quantize(Decimal("0.0001"), ROUND_DOWN)
    with conn:
        _wallet_add(conn, -amount)
        conn.execute("INSERT INTO fund_txns (fund_id, day, kind, amount_paise, nav, units) VALUES (?,?,?,?,?,?)",
                     (f["fund_id"], day, "invest", amount, str(nav["nav"]), str(units)))
    return {"message": f"Invested {format_inr(amount)} in {f['name']} at NAV ₹{nav['nav']} ({nav['date']}): {units} units"}


def fund_redeem(api, conn, body) -> dict:
    f = _fund(api, body)
    held = sum((Decimal(t["units"]) * (1 if t["kind"] == "invest" else -1) for t in
                conn.execute("SELECT * FROM fund_txns WHERE fund_id=?", (f["fund_id"],))), Decimal(0))
    if held <= 0:
        raise WriteError("you hold no units of this fund")
    day = _clock(api.workspace)
    nav = _nav_on(f, day)
    value = int((held * Decimal(str(nav["nav"])) * 100).quantize(Decimal(1), ROUND_HALF_UP))
    with conn:
        _wallet_add(conn, value)
        conn.execute("INSERT INTO fund_txns (fund_id, day, kind, amount_paise, nav, units) VALUES (?,?,?,?,?,?)",
                     (f["fund_id"], day, "redeem", value, str(nav["nav"]), str(held)))
    return {"message": f"Redeemed {held} units of {f['name']} for {format_inr(value)}"}


def sip_start(api, conn, body) -> dict:
    f = _fund(api, body)
    amount = _rupees(body.get("amount_rupees", ""), "monthly amount")
    if amount < 10000:
        raise WriteError("the minimum SIP is ₹100 a month")
    start = str(body.get("start_day", ""))
    first = f["nav_history"][0]["date"]
    try:
        date.fromisoformat(start)
    except ValueError as exc:
        raise WriteError("start date must be YYYY-MM-DD") from exc
    if not first <= start <= f["nav_history"][-1]["date"]:
        raise WriteError(f"start date must be within the synthetic NAV history ({first} to {f['nav_history'][-1]['date']})")
    with conn:
        conn.execute("INSERT INTO sip_plans (fund_id, amount_paise, start_day) VALUES (?,?,?)", (f["fund_id"], amount, start))
    return {"message": f"SIP of {format_inr(amount)} a month in {f['name']} from {start} (replayed on synthetic NAVs)"}


def sip_stop(api, conn, body) -> dict:
    with conn:
        n = conn.execute("UPDATE sip_plans SET status='stopped', stopped_day=? WHERE sip_id=? AND status='active'",
                         (_clock(api.workspace), int(body.get("sip_id", 0)))).rowcount
    if not n:
        raise WriteError("no active SIP with that number", 404)
    return {"message": "SIP stopped; past instalments stay invested"}


# ---------------------------------------------------------------- watchlists and alerts
def watchlists(api) -> dict:
    m = {s["instrument_id"]: s for s in _json(api.lab.path("market"))["stocks"]}
    with api.workspace._conn_ro() as conn:
        lists = conn.execute("SELECT * FROM watchlists ORDER BY name").fetchall()
        out = []
        for w in lists:
            items = []
            for r in conn.execute("""SELECT i.instrument_id, i.name, l.symbol FROM watchlist_items w JOIN instruments i
                                     ON i.instrument_id=w.instrument_id LEFT JOIN listings l ON l.instrument_id=i.instrument_id
                                     AND l.exchange='NSE' AND l.effective_to IS NULL WHERE w.watchlist_id=?""", (w["watchlist_id"],)):
                s = m.get(r["instrument_id"])
                items.append({"instrument_id": r["instrument_id"], "name": r["name"], "symbol": r["symbol"],
                              "ltp": s["price"]["ltp"] if s else None, "changePct": s["price"]["changePct"] if s else None})
            out.append({"watchlist_id": w["watchlist_id"], "name": w["name"], "items": items})
    return {"watchlists": out}


def _list_id(conn, body) -> str:
    wid = str(body.get("watchlist_id", ""))
    if conn.execute("SELECT 1 FROM watchlists WHERE watchlist_id=?", (wid,)).fetchone() is None:
        raise WriteError("no such watchlist", 404)
    return wid


def _name(body) -> str:
    name = str(body.get("name", "")).strip()
    if not 1 <= len(name) <= 40:
        raise WriteError("a watchlist name needs 1 to 40 characters")
    return name


def list_create(api, conn, body) -> dict:
    name = _name(body)
    wid = "W-" + hashlib.sha1(f"{name}{datetime.now(timezone.utc)}".encode()).hexdigest()[:8]
    with conn:
        conn.execute("INSERT INTO watchlists VALUES (?,?)", (wid, name))
    return {"message": f"Watchlist '{name}' created", "watchlist_id": wid}


def list_rename(api, conn, body) -> dict:
    wid, name = _list_id(conn, body), _name(body)
    with conn:
        conn.execute("UPDATE watchlists SET name=? WHERE watchlist_id=?", (name, wid))
    return {"message": f"Renamed to '{name}'"}


def list_delete(api, conn, body) -> dict:
    wid = _list_id(conn, body)
    with conn:
        conn.execute("DELETE FROM watchlist_items WHERE watchlist_id=?", (wid,))
        conn.execute("DELETE FROM watchlists WHERE watchlist_id=?", (wid,))
    return {"message": "Watchlist deleted (your holdings are not affected)"}


def list_add(api, conn, body) -> dict:
    wid = _list_id(conn, body)
    iid = str(body.get("instrument_id", ""))
    if conn.execute("SELECT 1 FROM instruments WHERE instrument_id=?", (iid,)).fetchone() is None:
        raise WriteError("unknown instrument", 404)
    with conn:
        conn.execute("INSERT OR IGNORE INTO watchlist_items VALUES (?,?)", (wid, iid))
    return {"message": "Added to the watchlist"}


def list_remove(api, conn, body) -> dict:
    wid = _list_id(conn, body)
    with conn:
        conn.execute("DELETE FROM watchlist_items WHERE watchlist_id=? AND instrument_id=?", (wid, str(body.get("instrument_id", ""))))
    return {"message": "Removed from the watchlist"}


def alerts(api) -> dict:
    """Each alert is checked against every complete daily bar after it was created, up to the practice date."""
    ws = api.workspace
    m = ws.market()
    day = _clock(ws)
    names = {s["instrument_id"]: s["symbol"] for s in _json(api.lab.path("market"))["stocks"]}
    with ws._conn_ro() as conn:
        rows = conn.execute("SELECT * FROM price_alerts ORDER BY alert_id DESC").fetchall()
    out = []
    for a in rows:
        hit = None
        for d, b in sorted(m.bars.get(a["instrument_id"], {}).items()):
            if a["created_day"] < d <= day and ((a["direction"] == "above" and b.high >= a["price_paise"]) or
                                                (a["direction"] == "below" and b.low <= a["price_paise"])):
                hit = d
                break
        last = m.last_bar(a["instrument_id"], day)
        out.append({"alert_id": a["alert_id"], "instrument_id": a["instrument_id"], "symbol": names.get(a["instrument_id"], a["instrument_id"]),
                    "condition": f"{a['direction']} {format_inr(a['price_paise'])}", "created": a["created_day"], "note": a["note"],
                    "status": f"TRIGGERED on {hit}" if hit else "waiting",
                    "last_close": format_inr(last.close) if last else "no price"})
    return {"practice_date": day, "alerts": out, "note": "Checked by Agent 06's daily bars when a trading day is processed."}


def alert_add(api, conn, body) -> dict:
    iid = str(body.get("instrument_id", ""))
    if iid not in api.workspace.market().bars:
        raise WriteError("no price history for that instrument", 404)
    direction = str(body.get("direction", ""))
    if direction not in ("above", "below"):
        raise WriteError("direction must be above or below")
    price = _rupees(body.get("price_rupees", ""), "alert price")
    if price <= 0:
        raise WriteError("alert price must be above zero")
    with conn:
        conn.execute("INSERT INTO price_alerts (instrument_id, direction, price_paise, created_day, note) VALUES (?,?,?,?,?)",
                     (iid, direction, price, _clock(api.workspace), str(body.get("note", ""))[:80]))
    return {"message": f"Alert set: {direction} {format_inr(price)}"}


def alert_delete(api, conn, body) -> dict:
    with conn:
        n = conn.execute("DELETE FROM price_alerts WHERE alert_id=?", (int(body.get("alert_id", 0)),)).rowcount
    if not n:
        raise WriteError("no such alert", 404)
    return {"message": "Alert removed"}


# ---------------------------------------------------------------- IPO practice
def _issue(api, issue_id):
    v = next((x for x in api.b.ipos if x.doc.issue_id == issue_id), None)
    if v is None:
        raise WriteError("unknown IPO", 404)
    return v


def _seeded(*parts) -> float:
    return int(hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def ipo_apps(api) -> dict:
    with api.workspace._conn_ro() as conn:
        rows = conn.execute("SELECT * FROM ipo_apps ORDER BY app_id DESC").fetchall()
        wallet = _wallet(conn)
    names = {v.doc.issue_id: v.doc.company for v in api.b.ipos}
    return {"wallet": format_inr(wallet), "applications": [
        {"app_id": r["app_id"], "issue_id": r["issue_id"], "company": names.get(r["issue_id"], r["issue_id"]), "lots": r["lots"],
         "amount": format_inr(r["amount_paise"]), "status": r["status"], "allotted_lots": r["allotted_lots"],
         "listing_price": format_inr(r["listing_price_paise"]) if r["listing_price_paise"] else None,
         "result": (("+" if r["result_paise"] > 0 else "") + format_inr(r["result_paise"])) if r["result_paise"] is not None else None}
        for r in rows],
        "note": "Practice only. Allotment is a seeded lottery using the latest subscription; listing prices are SYNTHETIC."}


def ipo_apply(api, conn, body) -> dict:
    v = _issue(api, str(body.get("issue_id", "")))
    if v.status != "open":
        raise WriteError(f"applications are only accepted while an issue is open (this one is {v.status})")
    try:
        lots = int(body.get("lots", 0))
    except (TypeError, ValueError) as exc:
        raise WriteError("lots must be a whole number") from exc
    if not 1 <= lots <= 13:
        raise WriteError("apply for 1 to 13 lots (the usual retail limit)")
    price = int(v.doc.price_band_high * 100)
    amount = price * v.doc.lot_size * lots
    with conn:
        _wallet_add(conn, -amount)
        conn.execute("INSERT INTO ipo_apps (issue_id, lots, price_paise, amount_paise, applied_day, status) VALUES (?,?,?,?,?,?)",
                     (v.doc.issue_id, lots, price, amount, str(v.doc.open_date), "applied - money blocked"))
    return {"message": f"Applied for {lots} lot(s) of {v.doc.company} at ₹{v.doc.price_band_high}: {format_inr(amount)} blocked"}


def ipo_cancel(api, conn, body) -> dict:
    r = conn.execute("SELECT * FROM ipo_apps WHERE app_id=?", (int(body.get("app_id", 0)),)).fetchone()
    if r is None or not r["status"].startswith("applied"):
        raise WriteError("only an application that is still pending can be cancelled")
    with conn:
        _wallet_add(conn, r["amount_paise"])
        conn.execute("UPDATE ipo_apps SET status='cancelled - money released' WHERE app_id=?", (r["app_id"],))
    return {"message": "Application cancelled; blocked money released"}


def ipo_allot(api, conn, body) -> dict:
    """Simulate allotment and listing: a seeded lottery with odds 1/retail-subscription, then a SYNTHETIC listing price."""
    r = conn.execute("SELECT * FROM ipo_apps WHERE app_id=?", (int(body.get("app_id", 0)),)).fetchone()
    if r is None or not r["status"].startswith("applied"):
        raise WriteError("only a pending application can be allotted")
    v = _issue(api, r["issue_id"])
    times = Decimal(str((v.subscription.times_subscribed.get("retail") if v.subscription else None) or 1))
    odds = float(min(Decimal(1), 1 / times)) if times > 0 else 1.0
    allotted = 1 if _seeded("allot", r["app_id"], r["issue_id"]) < odds else 0
    move = (_seeded("list", r["issue_id"]) - 0.45) * 0.4  # SYNTHETIC listing move, about -18% to +22%
    listing = int(Decimal(r["price_paise"]) * (1 + Decimal(str(round(move, 4)))) // 5 * 5)
    lot = v.doc.lot_size
    used = allotted * lot * r["price_paise"]
    result = allotted * lot * (listing - r["price_paise"])
    with conn:
        _wallet_add(conn, r["amount_paise"] - used + allotted * lot * listing)  # refund the rest, sell allotted at listing
        conn.execute("UPDATE ipo_apps SET status=?, allotted_lots=?, listing_price_paise=?, result_paise=? WHERE app_id=?",
                     ("allotted & sold at listing" if allotted else "not allotted - refunded", allotted, listing, result, r["app_id"]))
    return {"message": (f"Allotted 1 lot (odds about 1 in {times}); sold at the synthetic listing price {format_inr(listing)}: "
                        f"{('+' if result >= 0 else '')}{format_inr(result)}") if allotted else
            f"Not allotted (odds about 1 in {times}); {format_inr(r['amount_paise'])} refunded"}


# ---------------------------------------------------------------- tax & fees
def tax(query) -> tuple[int, dict]:
    one = lambda k, d="": (query.get(k) or [d])[0]  # noqa: E731
    try:
        buy, sell = _rupees(one("buy"), "buy price"), _rupees(one("sell"), "sell price")
        qty, days = int(one("qty", "0")), int(one("days", "0"))
    except (WriteError, ValueError) as exc:
        return 400, {"error": str(exc) or "enter numbers"}
    if qty <= 0 or days < 0 or buy <= 0:
        return 400, {"error": "quantity and buy price must be above zero; days held cannot be negative"}
    cfg = tomllib.loads((ROOT / "config" / "tax_rates.toml").read_text(encoding="utf-8"))
    fcfg = load_config()
    bv, sv = buy * qty, sell * qty
    bf, sf = fees("buy", bv, fcfg), fees("sell", sv, fcfg)
    gain = sv - bv - bf["total"] - sf["total"]
    long_term = days > int(cfg["long_term_after_days"])
    rate = Decimal(cfg["ltcg_pct" if long_term else "stcg_pct"])
    taxable = max(0, gain - (int(Decimal(cfg["ltcg_exemption_rupees"]) * 100) if long_term else 0))
    tax_ = int((Decimal(taxable) * rate / 100 * (1 + Decimal(cfg["cess_pct"]) / 100)).quantize(Decimal(1), ROUND_HALF_UP)) if gain > 0 else 0
    return 200, {"buy_value": format_inr(bv), "sell_value": format_inr(sv), "buy_charges": format_inr(bf["total"]),
                 "sell_charges": format_inr(sf["total"]), "gain_after_charges": format_inr(gain),
                 "type": "long-term" if long_term else "short-term", "rate_pct": str(rate),
                 "exemption_used": long_term and gain > 0, "estimated_tax": format_inr(tax_), "net": format_inr(gain - tax_),
                 "charges_detail": {"buy": bf, "sell": sf},
                 "note": "ILLUSTRATIVE rates (config/tax_rates.toml, config/paper_fees.toml). Not tax advice - verify with a CA. "
                         "The yearly exemption is shared across all your long-term gains."}


# ---------------------------------------------------------------- indices, ETFs, calendar, replay, calculators
def indices(api) -> dict:
    return _json(api.lab.path("indices"))


def etfs(api) -> dict:
    d = _json(api.lab.path("etfs"))
    tech = {v.instrument.instrument_id: v for v in api.b.technical}
    for e in d["etfs"]:
        v = tech.get(e["instrument_id"])
        e["trend"] = v.trend.split(" ")[0] if v and v.close else "unknown"
        e["rsi"] = str(v.rsi) if v and v.rsi is not None else None
    return d


def calendar(api) -> dict:
    d = _json(api.lab.path("calendar"))
    with api.workspace._conn_ro() as conn:
        mine = {r[0] for r in conn.execute("SELECT instrument_id FROM lots UNION SELECT instrument_id FROM watchlist_items")}
    for e in d["events"]:
        e["mine"] = e["instrument_id"] in mine
    return d


def replay(api, query) -> tuple[int, dict]:
    """Step through the generated 15-minute candles of the last synthetic session. Deterministic; never live."""
    m = _json(api.lab.path("market"))
    steps = len(m["stocks"][0]["charts"]["1D"])
    try:
        step = int((query.get("step") or ["0"])[0]) % steps
    except ValueError:
        return 400, {"error": "step must be a whole number"}
    stocks = {}
    for x in m["stocks"]:
        c = x["charts"]["1D"][step]
        prev = x["price"]["previousClose"]
        stocks[x["symbol"]] = {"ltp": c["close"], "change": round(c["close"] - prev, 2),
                               "changePct": round((c["close"] / prev - 1) * 100, 2)}
    idx = []
    for i in _json(api.lab.path("indices"))["indices"]:
        if i.get("sparkline") and len(i["sparkline"]) == steps:
            v = i["sparkline"][step]
            idx.append({"symbol": i["symbol"], "name": i["name"], "value": v, "changePct": round((v / i["previousClose"] - 1) * 100, 2)})
    by_id = {x["instrument_id"]: x["symbol"] for x in m["stocks"]}
    with api.workspace._conn_ro() as conn:
        rows = conn.execute("SELECT * FROM price_alerts").fetchall()
    hits = []
    for a in rows:
        s = stocks.get(by_id.get(a["instrument_id"], ""))
        if s and ((a["direction"] == "above" and s["ltp"] * 100 >= a["price_paise"]) or
                  (a["direction"] == "below" and s["ltp"] * 100 <= a["price_paise"])):
            hits.append({"alert_id": a["alert_id"], "symbol": by_id[a["instrument_id"]],
                         "condition": f"{a['direction']} {format_inr(a['price_paise'])}", "replay_price": s["ltp"]})
    t = m["stocks"][0]["charts"]["1D"][step].get("time", "")
    return 200, {"step": step, "steps": steps, "time": t, "stocks": stocks, "indices": idx, "alerts_hit": hits,
                 "label": f"SYNTHETIC REPLAY of the generated {m['metadata']['asOfDate']} session - not live, not real prices",
                 "note": "Alerts shown here would trigger at this replay price; real alert status uses complete daily bars."}


def charges(query) -> tuple[int, dict]:
    one = lambda k, d="": (query.get(k) or [d])[0]  # noqa: E731
    side = one("side", "buy")
    if side not in ("buy", "sell"):
        return 400, {"error": "side must be buy or sell"}
    try:
        qty, price = int(one("qty", "0")), _rupees(one("price"), "price")
    except (WriteError, ValueError) as exc:
        return 400, {"error": str(exc) or "enter numbers"}
    if qty <= 0 or price <= 0:
        return 400, {"error": "quantity and price must be above zero"}
    value = qty * price
    f = fees(side, value, load_config())
    net = value + f["total"] if side == "buy" else value - f["total"]
    return 200, {"side": side, "value": format_inr(value), "charges": {k: format_inr(v) for k, v in f.items()},
                 "net": format_inr(net), "net_label": "you pay" if side == "buy" else "you receive",
                 "note": "Same ILLUSTRATIVE fee table the practice trades use (config/paper_fees.toml). Not a broker quote."}


def calc(query) -> tuple[int, dict]:
    """SIP / lump-sum projection at an ASSUMED yearly rate - arithmetic, not a forecast."""
    one = lambda k, d="": (query.get(k) or [d])[0]  # noqa: E731
    kind = one("kind", "sip")
    try:
        amount, rate, years = Decimal(one("amount", "0")), Decimal(one("rate", "0")), int(one("years", "0"))
    except (ValueError, ArithmeticError):
        return 400, {"error": "enter numbers"}
    periods = {"sip": 12, "quarterly": 4, "half_yearly": 2, "yearly": 1}
    if kind not in (*periods, "lumpsum") or amount <= 0 or not 1 <= years <= 40 or not Decimal(-20) <= rate <= Decimal(40):
        return 400, {"error": "amount above zero, 1-40 years, assumed rate between -20% and 40%"}
    if kind in periods:
        n, r = years * periods[kind], rate / 100 / periods[kind]
        invested = amount * n
        fv = invested if r == 0 else amount * (((1 + r) ** n - 1) / r) * (1 + r)
    else:
        invested = amount
        fv = amount * (1 + rate / 100) ** years
    q = lambda d: d.quantize(Decimal("0.01"), ROUND_HALF_UP)  # noqa: E731
    fv, invested = q(fv), q(invested)
    return 200, {"kind": kind, "invested": format_inr(int(invested * 100)), "value": format_inr(int(fv * 100)),
                 "gain": format_inr(int((fv - invested) * 100)), "gain_pct": str(q((fv / invested - 1) * 100)),
                 "note": f"Arithmetic at an ASSUMED {rate}% a year. Real returns vary and can be negative. Not a forecast or advice."}


# ---------------------------------------------------------------- dispatch
def get(api, path: str, query) -> tuple[int, object] | None:
    if api.lab is None:
        return None
    if path == "/api/market":
        return 200, market(api)
    if path.startswith("/api/market/"):
        return market_detail(api, path.removeprefix("/api/market/"))
    if path == "/api/tax":
        return tax(query)
    if path == "/api/charges":
        return charges(query)
    if path == "/api/calc":
        return calc(query)
    if path == "/api/indices":
        return 200, indices(api)
    if path == "/api/etfs":
        return 200, etfs(api)
    if path == "/api/lab":
        return 200, api.lab.info()
    if api.workspace is None:
        return None
    _seed_ipo_apps(api)
    if path == "/api/calendar":
        return 200, calendar(api)
    if path == "/api/replay":
        return replay(api, query)
    if path == "/api/funds":
        return 200, funds(api)
    if path == "/api/watchlists":
        return 200, watchlists(api)
    if path == "/api/alerts":
        return 200, alerts(api)
    if path == "/api/ipo/applications":
        return 200, ipo_apps(api)
    return None


POST = {
    "/api/funds/invest": fund_invest, "/api/funds/redeem": fund_redeem, "/api/funds/sip": sip_start, "/api/funds/sip/stop": sip_stop,
    "/api/watchlists": list_create, "/api/watchlists/rename": list_rename, "/api/watchlists/delete": list_delete,
    "/api/watchlists/add": list_add, "/api/watchlists/remove": list_remove,
    "/api/alerts": alert_add, "/api/alerts/delete": alert_delete,
    "/api/ipo/apply": ipo_apply, "/api/ipo/cancel": ipo_cancel, "/api/ipo/allot": ipo_allot,
}
