"""One showcase run: visitor input -> all eight agents -> human approval -> output, with every step recorded.

Only SYNTHETIC / FIXTURE data is used (fictional companies, test releases). Each run works in a fresh temporary
folder, so visitors never see each other's data and nothing persists. Inputs are checked against fixed lists.
"""

from __future__ import annotations

import tempfile
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from zavix.agents.assistant.cli import answer_text
from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect as connect_events
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.ipo import cli as ipo_cli
from zavix.agents.portfolio_risk import cli as risk_cli
from zavix.agents.technical import cli as technical_cli
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.core.money import format_inr
from zavix.core.timeutil import IST
from zavix.paper import engine as E
from zavix.paper.rules import load_config
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file

AS_OF = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
SCENARIOS = {
    "crude_shock": "Crude oil jumps 12% in a week",
    "crude_fall": "Crude oil falls sharply",
    "fed_hold": "US Fed holds interest rates",
    "false_rumour": "Unconfirmed rumour of an RBI rate cut",
    "revision": "A price signal is corrected after release",
    "quiet_day": "A quiet day - nothing important changed",
}
PROFILES = ("conservative", "balanced", "aggressive")
LANGS = ("en", "hi", "hinglish", "gu")
STOCKS = {"ZX-UPSTREAM": "Zavix Example Upstream (fictional)", "ZX-PAINTS": "Zavix Example Paints (fictional)"}
ORDER_TYPES = ("market", "limit")
PRACTICE_START = "2026-09-28"
AGENTS = {
    "01": "Global Event Intelligence", "02": "India Impact", "03": "Portfolio & Risk", "04": "Evidence Reviewer",
    "05": "Company & Fund", "06": "Technical Analyst", "07": "IPO Analyst", "08": "Multilingual Assistant",
    "H": "Human approval", "P": "Paper-trading simulator",
}
EDGES = [("01", "02"), ("01", "04"), ("02", "04"), ("05", "04"), ("06", "04"), ("07", "04"), ("04", "03"),
         ("05", "03"), ("03", "08"), ("04", "08"), ("08", "H"), ("H", "P")]


class InputError(ValueError):
    """A visitor input outside the allowed choices."""


def _choice(value, allowed, name):
    if value not in allowed:
        raise InputError(f"{name} must be one of: {', '.join(allowed)}")
    return value


def validate(body: dict) -> dict:
    order = body.get("order") or {}
    qty = str(order.get("qty", "10")).strip()
    if not qty.isdigit() or not 1 <= int(qty) <= 500:
        raise InputError("order quantity must be a whole number from 1 to 500")
    limit = str(order.get("limit", "") or "").strip()
    if limit:
        try:
            if not Decimal("1") <= Decimal(limit) <= Decimal("10000"):
                raise ValueError
        except Exception as exc:
            raise InputError("limit price must be a number from 1 to 10000 rupees") from exc
    question = str(body.get("question", "")).strip()[:200] or "Give me the morning summary"
    return {
        "scenario": _choice(body.get("scenario", "crude_shock"), tuple(SCENARIOS), "scenario"),
        "profile": _choice(body.get("profile", "balanced"), PROFILES, "profile"),
        "lang": _choice(body.get("lang", "en"), LANGS, "language"),
        "question": question,
        "order": {"instrument_id": _choice(order.get("instrument_id", "ZX-UPSTREAM"), tuple(STOCKS), "stock"),
                  "side": _choice(order.get("side", "buy"), ("buy", "sell"), "side"),
                  "type": _choice(order.get("type", "market"), ORDER_TYPES, "order type"), "qty": int(qty),
                  "limit": limit or None},
        "approve": bool(body.get("approve", False)),
    }


def execute(body: dict, workdir: Path | None = None) -> dict:
    """Run everything once. Returns input, the step timeline, pipeline edges and the output."""
    inp = validate(body)
    steps: list[dict] = []
    t0 = time.perf_counter()

    def add(agent: str, title: str, seconds: float, facts: dict, status: str = "done") -> None:
        steps.append({"agent": agent, "name": AGENTS[agent], "title": title, "ms": round(seconds * 1000, 1),
                      "facts": facts, "status": status})

    with tempfile.TemporaryDirectory(prefix="zavix-show-", dir=workdir) as tmp:
        tmp = Path(tmp)
        events_db, portfolio_db = tmp / "events.db", tmp / "portfolio.db"
        s = time.perf_counter()
        ec = connect_events(events_db)
        collect_fixtures(ec, load_registry())
        ec.close()
        pc = connect_portfolio(portfolio_db)
        import_file(pc, portfolio_cli.load_file(portfolio_cli.SAMPLE), origin="showcase")
        pc.close()
        setup_ms = round((time.perf_counter() - s) * 1000, 1)

        b = run(BriefingInputs(as_of=AS_OF, events_db=events_db,
                               signal_files=[impact_cli.FIXTURES / f"{inp['scenario']}.json"],
                               portfolio_db=portfolio_db, book="MANUAL-1", prices=risk_cli.SAMPLE_PRICES,
                               profile=inp["profile"], fundamentals=fundamentals_cli.FIXTURE,
                               bars=technical_cli.FIXTURE, ipos=ipo_cli.FIXTURE),
                on_step=add)

        s = time.perf_counter()
        answer = answer_text(b, inp["question"], inp["lang"])
        add("08", "Answered the question from reviewed facts only", time.perf_counter() - s,
            {"language": inp["lang"], "refused_order": answer.startswith(("I can't", "मुझसे", "Mujhse", "મારાથી"))})

        order_out = _practice_order(portfolio_db, inp, add)

    r = b.risk
    counts = b.run_record["counts"]
    return {
        "data_label": "SYNTHETIC DATA - fictional companies and test releases, not real markets",
        "input": {**inp, "scenario_text": SCENARIOS[inp["scenario"]], "stock_name": STOCKS[inp["order"]["instrument_id"]]},
        "steps": steps,
        "edges": EDGES,
        "agents": AGENTS,
        "output": {
            "portfolio_value": format_inr(r.total_value_paise), "pnl": ("+" if r.pnl_paise > 0 else "") + format_inr(r.pnl_paise),
            "risk_warnings": r.breaches,
            "impact": [{"driver": m.driver, "sector": m.sector_label, "direction": m.direction,
                        "holdings": [f"{n} ({w}%)" for n, w in m.held], "watched": m.watched} for m in r.impact],
            "reviewed": {"released": counts["claims_release"], "qualified": counts["claims_qualify"],
                         "held_back": counts["claims_withhold"] + counts["claims_reject"]},
            "held_back": [{"text": x.claim.text, "why": "; ".join(f.message for f in x.findings)}
                          for x in b.reviews.values() if x.verdict >= 2][:6],
            "answer": answer,
            "order": order_out,
        },
        "timing": {"setup_ms": setup_ms, "total_ms": round((time.perf_counter() - t0) * 1000, 1), "cost_inr": "0.00"},
    }


def _practice_order(db: Path, inp: dict, add) -> dict:
    """Virtual order in APPROVAL mode: it stops and waits for a person, then fills on the next synthetic day."""
    cfg = load_config()
    market = E.market_from(technical_cli.load_file(technical_cli.FIXTURE))
    conn = connect_portfolio(db)
    E.init(conn)
    try:
        s = time.perf_counter()
        E.ensure_paper_book(conn, "PAPER-1", cfg, PRACTICE_START)
        E.set_mode(conn, "PAPER-1", "approval")
        o = inp["order"]
        if o["side"] == "sell":  # a practice book starts empty: buy first so there is something to sell
            E.set_mode(conn, "PAPER-1", "manual")
            E.place(conn, "PAPER-1", E.OrderRequest("show-seed", o["instrument_id"], "buy", "market", o["qty"],
                                                    validity="gtc"), market, cfg)
            E.step(conn, "PAPER-1", "2026-09-29", market, cfg)
            E.set_mode(conn, "PAPER-1", "approval")
        limit = int(Decimal(o["limit"]) * 100) // 5 * 5 if o["limit"] else None
        try:
            placed = E.place(conn, "PAPER-1", E.OrderRequest("show-order", o["instrument_id"], o["side"], o["type"],
                                                             o["qty"], limit, validity="gtc"), market, cfg)
        except E.PaperError as exc:
            add("P", "Order refused by the safety rules", time.perf_counter() - s, {"reason": str(exc)}, "refused")
            return {"status": "refused", "message": str(exc)}
        add("H", "Order stopped: waiting for a person to approve", time.perf_counter() - s,
            {"order": f"{o['side']} {o['qty']} {o['instrument_id']} ({o['type']})", "status": placed["status"]},
            "approved" if inp["approve"] else "waiting")
        if not inp["approve"]:
            return {"status": "pending_approval", "message": "Waiting for human approval - nothing happens until a "
                                                              "person presses Approve."}
        s = time.perf_counter()
        E.approve(conn, "PAPER-1", placed["order_id"], market, cfg)
        day = E.settings(conn, "PAPER-1")["sim_date"]
        nxt = next(d for d in market.sessions if d > day)
        log = E.step(conn, "PAPER-1", nxt, market, cfg)
        free, reserved = E.cash(conn, "PAPER-1")
        problems = E.reconcile(conn, "PAPER-1")
        fill = conn.execute("SELECT * FROM fills WHERE order_id=?", (placed["order_id"],)).fetchone()
        facts = {"day": nxt, "filled": bool(fill), "books_balance": not problems}
        if fill:
            facts |= {"price": f"₹{fill['price_paise'] / 100:,.2f}", "fees": format_inr(fill["fees_paise"])}
        add("P", "Virtual order processed on the next synthetic trading day", time.perf_counter() - s, facts)
        return {"status": "filled" if fill else "not_filled", "day": nxt, "log": log,
                "message": (f"Filled {fill['qty']} at ₹{fill['price_paise'] / 100:,.2f} (modelled from daily bars)"
                            if fill else "Not filled that day (for a limit order the price was not reached)"),
                "free_cash": format_inr(free), "books_balance": not problems}
    finally:
        conn.close()
