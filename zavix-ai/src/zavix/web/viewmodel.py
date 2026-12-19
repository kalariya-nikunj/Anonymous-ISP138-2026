"""Turn a reviewed Briefing into plain JSON for the website. Every figure is already formatted here."""

from __future__ import annotations

import tomllib
from decimal import Decimal
from pathlib import Path

from zavix.core.money import format_inr
from zavix.core.timeutil import IST, fmt_ist

from zavix.agents.evidence_review.models import Verdict
from zavix.briefing.pipeline import Briefing

ROOT = Path(__file__).resolve().parents[3]
WEB_CONFIG = ROOT / "config" / "web.toml"
MARK = {Verdict.RELEASE: "released", Verdict.QUALIFY: "qualified"}
DIR_CLASS = {"tailwind": "up", "headwind": "down", "mixed": "neutral", "unclear": "neutral"}
CHART_BARS = 130  # roughly six months of daily bars on screen


def load_web_config(path: Path | None = None) -> dict:
    p = path or WEB_CONFIG
    return tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _signed(paise: int) -> str:
    return ("+" if paise > 0 else "") + format_inr(paise)


def _cls(x) -> str:
    return "neutral" if x is None or x == 0 else ("up" if x > 0 else "down")


def _caveat(b: Briefing, claim_id: str) -> str:
    r = b.reviews.get(claim_id)
    if r is None or r.verdict != Verdict.QUALIFY:
        return ""
    return "; ".join(f.message for f in r.findings)


def _mark(b: Briefing, claim_id: str) -> str | None:
    v = b.verdict(claim_id)
    return MARK.get(v) if v is not None else None


def overview(b: Briefing, config: dict) -> dict:
    local = b.inputs.as_of.astimezone(IST)
    hour = local.hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    name = (config.get("display_name") or "").strip()
    counts = b.run_record["counts"]
    out = {
        "greeting": f"{greeting}, {name}" if name else greeting,
        "as_of": fmt_ist(b.inputs.as_of),
        "modes": sorted(b.modes),
        "test_data": bool({"FIXTURE", "SYNTHETIC"} & b.modes),
        "review": {"released": counts["claims_release"], "qualified": counts["claims_qualify"],
                   "held_back": counts["claims_withhold"] + counts["claims_reject"]},
        "kpis": None,
        "ticker": [],
        "sources": [],
    }
    for n in b.impact.notes:  # drivers that passed review
        cid = f"A02:{n.signal.signal_id}/v{n.signal.version}:fact"
        if _mark(b, cid) is None:
            continue
        if n.change_pct is not None:
            out["ticker"].append({"label": n.driver_label.split(" (")[0], "value": f"{n.change_pct:+}%",
                                  "cls": _cls(n.change_pct), "note": n.signal.period or ""})
        elif n.signal.decision:
            out["ticker"].append({"label": n.driver_label.split(" decision")[0], "value": n.signal.decision,
                                  "cls": "neutral", "note": "surprise unknown"})
    if b.risk:
        r = b.risk
        out["kpis"] = {
            "book": r.book_name, "value": format_inr(r.total_value_paise), "priced": f"{r.priced} of {len(r.holdings)}",
            "pnl": _signed(r.pnl_paise), "pnl_cls": _cls(r.pnl_paise), "pnl_count": f"{r.pnl_count} of {len(r.holdings)}",
            "warnings": len(r.breaches), "price_mode": r.price_mode, "profile": r.profile.name,
        }
        for v in r.holdings:
            if v.price is not None:
                out["ticker"].append({"label": v.holding.name.replace(" (FICTIONAL)", ""), "value": f"₹{v.price.price}",
                                      "cls": "neutral", "note": f"{v.price.as_of} · {r.price_mode}"
                                      + (" · STALE" if v.stale else "")})
    for s in b.digest.sources:
        state = "ok" if s.last_attempt_status == "ok" else ("never" if s.last_attempt_at is None else "problem")
        out["sources"].append({"name": s.name, "state": state, "live": s.live_enabled,
                               "last_success": fmt_ist(s.last_success_at) if s.last_success_at else "never",
                               "problems": s.problems})
    return out


def briefing(b: Briefing) -> dict:
    changes = []
    for e in b.digest.new + b.digest.revised:
        cid = f"A01:{e.evidence_id}"
        mark = _mark(b, cid)
        if mark is None:
            continue
        changes.append({"title": e.title, "publisher": e.publisher, "link": e.link, "mark": mark,
                        "when": fmt_ist(e.published_at) if e.published_at else "time unknown",
                        "revised": e.version_no > 1, "caveat": _caveat(b, cid), "evidence": e.evidence_id})
    drivers = []
    for n in b.impact.notes:
        cid = f"A02:{n.signal.signal_id}/v{n.signal.version}:fact"
        mark = _mark(b, cid)
        if mark:
            drivers.append({"text": n.headline, "mark": mark, "caveat": _caveat(b, cid),
                            "auto": n.signal.signal_id.startswith("AUTO-")})
    impact = []
    if b.risk:
        for m in b.risk.impact:
            impact.append({"driver": m.driver, "sector": m.sector_label, "direction": m.direction,
                           "cls": DIR_CLASS[m.direction],
                           "held": [f"{n} ({w}%)" if w is not None else f"{n} (unpriced)" for n, w in m.held],
                           "watched": m.watched})
    held_back = [{"verdict": r.verdict.word, "text": r.claim.text, "reasons": [f.message for f in r.findings]}
                 for r in b.reviews.values() if r.verdict >= Verdict.WITHHOLD]
    news = []
    for n in b.news:
        r = b.reviews.get(f"A01N:{n['id']}")
        if r is None:
            continue
        news.append({"headline": n["headline"], "summary": n["summary"], "category": n["category"], "sentiment": n["sentiment"],
                     "source": n["source"], "when": fmt_ist(n["publishedAt"]), "related": n.get("relatedEntities", []),
                     "verdict": r.verdict.word, "shown": r.verdict <= Verdict.QUALIFY,
                     "reasons": [f.message for f in r.findings]})
    return {"news": news, "changes": changes, "older_first_seen": len(b.digest.backlog), "drivers": drivers, "impact": impact,
            "unmatched": b.risk.unmatched_unknown if b.risk else [], "has_portfolio": b.risk is not None,
            "held_back": held_back, "contradictions": b.contradictions}


def portfolio(b: Briefing) -> dict:
    r = b.risk
    if r is None:
        return {"has_portfolio": False}
    rows = []
    for v in r.holdings:
        h = v.holding
        rows.append({
            "name": h.name, "sector": v.sector, "qty": str(h.quantity),
            "price": f"₹{v.price.price}" if v.price else "no price",
            "price_date": str(v.price.as_of) if v.price else "", "stale": v.stale,
            "value": format_inr(v.value_paise) if v.value_paise is not None else "unknown",
            "weight": f"{v.weight_pct}%" if v.weight_pct is not None else "-",
            "cost": format_inr(h.cost_paise + h.fees_paise), "basis_complete": h.basis_complete,
            "pnl": _signed(v.pnl_paise) if v.pnl_paise is not None else "unknown", "pnl_cls": _cls(v.pnl_paise),
            "lookthrough": ", ".join(f"{k} {w}%" for k, w in v.lookthrough.items()) if v.lookthrough else "",
        })
    return {
        "has_portfolio": True, "book": r.book_name, "mode": r.price_mode, "profile": r.profile.name,
        "profile_description": r.profile.description, "rows": rows,
        "sectors": [{"sector": "Unknown" if s == "UNKNOWN" else s, "weight": f"{w}%", "width": str(w)}
                    for s, w in r.sector_weights.items()],
        "breaches": r.breaches, "watchlist": [{"name": w.name, "sector": w.sector, "id": w.instrument_id} for w in r.watchlist],
        "gaps": r.gaps,
    }


def claims(b: Briefing, *prefixes: str) -> list[dict]:
    return [{"text": r.claim.text, "mark": MARK[r.verdict], "caveat": _caveat(b, r.claim.claim_id)}
            for p in prefixes for r in b.shown(p)]


def charts_index(b: Briefing) -> list[dict]:
    out = []
    for v in b.technical:
        iid = v.instrument.instrument_id
        if v.close is None or (b.focus is not None and iid not in b.focus):
            continue
        out.append({"id": iid, "name": v.instrument.name, "close": f"₹{v.close}", "trend": v.trend.split(" ")[0],
                    "day": f"{v.day_change_pct:+}%" if v.day_change_pct is not None else "", "cls": _cls(v.day_change_pct)})
    return out


def chart(b: Briefing, iid: str) -> dict | None:
    v = next((x for x in b.technical if x.instrument.instrument_id == iid and x.close is not None), None)
    if v is None or (b.focus is not None and iid not in b.focus):
        return None
    bars = v.series.bars[-CHART_BARS:]
    closes = [x.close for x in v.series.bars]
    sma50 = []
    for i in range(len(v.series.bars) - len(bars), len(v.series.bars)):
        window = closes[max(0, i - 49): i + 1]
        sma50.append(str((sum(window, Decimal(0)) / len(window)).quantize(Decimal("0.01"))) if len(window) == 50 else None)
    gaps = []
    for g in v.series.gaps:
        cid = f"A06:{iid}:gap:{g.session_date}"
        mark = _mark(b, cid)
        if mark:
            gaps.append({"date": str(g.session_date), "kind": g.kind, "note": g.note, "mark": mark,
                         "caveat": _caveat(b, cid)})
    return {
        "id": iid, "name": v.instrument.name, "last_date": str(v.last_date), "close": f"₹{v.close}",
        "raw_close": f"₹{v.raw_close}", "adjusted": bool(v.series.actions_applied), "trend": v.trend,
        "weekly": v.weekly_trend, "range": f"₹{v.low_52w} - ₹{v.high_52w}", "rsi": str(v.rsi), "atr": f"₹{v.atr}",
        "volatility": f"{v.volatility_pct}%", "volume_ratio": f"{v.volume_ratio}x" if v.volume_ratio else "-",
        "support": [f"₹{x}" for x in v.support], "resistance": [f"₹{x}" for x in v.resistance],
        "patterns_today": v.patterns_today, "flags": claims(b, f"A06:{iid}:flag:"), "gaps": gaps,
        "data_gaps": v.gaps,
        "bars": [{"d": str(x.session_date), "o": str(x.open.quantize(Decimal('0.01'))),
                  "h": str(x.high.quantize(Decimal('0.01'))), "l": str(x.low.quantize(Decimal('0.01'))),
                  "c": str(x.close.quantize(Decimal('0.01')))} for x in bars],
        "sma50": sma50,
    }


def ipos(b: Briefing) -> dict:
    cards = []
    for v in b.ipos:
        d = v.doc
        if _mark(b, f"A07:{d.issue_id}:terms") is None:
            continue
        sub = (", ".join(f"{k.upper()} {x}x" for k, x in v.subscription.times_subscribed.items())
               + f" · {fmt_ist(v.subscription.taken_at)}") if v.subscription else "no figures yet"
        cards.append({
            "id": d.issue_id, "company": d.company, "board": d.board, "status": v.status,
            "band": f"₹{d.price_band_low} - ₹{d.price_band_high}", "lot": str(d.lot_size),
            "min_application": format_inr(v.min_application_paise),
            "dates": f"{d.open_date} → {d.close_date}" + (f" · lists {d.listing_date}" if d.listing_date else ""),
            "size": f"₹{v.total_crore} cr", "ofs_share": f"{v.ofs_share_pct}%",
            "pe": str(v.pe) if v.pe is not None else "n/m (loss)", "subscription": sub,
            "document": f"{d.doc_type} v{d.version}", "changes": v.changes,
            "notes": [dict(n, text=n["text"].removeprefix(f"{d.company}: "))
                      for n in claims(b, f"A07:{d.issue_id}:flag:", f"A07:{d.issue_id}:valuation")],
            "risks": d.risk_factors, "grey_market_quotes": v.grey_market_quotes,
        })
    return {"cards": cards, "asba_guide": "https://investor.sebi.gov.in/ipo_through_asba.html"}


def uncertain(b: Briefing) -> dict:
    gaps = [f"Contradiction: {c}" for c in b.contradictions]
    gaps += b.extraction.gaps + b.digest.gaps + b.impact.gaps + (b.risk.gaps if b.risk else [])
    if b.fundamentals:
        gaps += b.fundamentals.gaps
    gaps += [g for v in b.technical if b.focus is None or v.instrument.instrument_id in b.focus for g in v.gaps]
    gaps += [g for v in b.ipos for g in v.gaps]
    return {"gaps": list(dict.fromkeys(gaps)), "not_monitored": b.digest.not_covered, "run": b.run_record}


def paper(paper_db: Path | None, bars_file: Path | None) -> dict:
    """Practice books (virtual money) - read-only view of the paper-trading ledger."""
    if not paper_db or not Path(paper_db).exists() or not bars_file:
        return {"available": False}
    from zavix.agents.technical.models import load_file as load_bars
    from zavix.paper import engine as E
    from zavix.portfolio.store import connect

    conn = connect(paper_db)
    try:
        E.init(conn)
        market = E.market_from(load_bars(bars_file))
        books = []
        for s in conn.execute("SELECT * FROM paper_settings ORDER BY book_id").fetchall():
            book, day = s["book_id"], s["sim_date"]
            free, res = E.cash(conn, book)
            rows = []
            for iid, (f, r) in sorted(E.positions(conn, book).items()):
                last = market.last_bar(iid, day) if day else None
                rows.append({"instrument": iid, "units": str(f + r), "reserved": str(r),
                             "price": f"₹{last.close / 100:,.2f} ({last.date})" if last else "no price",
                             "value": format_inr(last.close * (f + r)) if last else "unknown"})
            orders = [{"id": o["order_id"], "text": f"{o['side']} {o['qty']} {o['instrument_id']} {o['type']}",
                       "status": o["status"], "filled": o["filled_qty"], "reason": o["reason"]}
                      for o in conn.execute("SELECT * FROM orders WHERE book_id=? AND epoch=? ORDER BY order_id DESC "
                                            "LIMIT 10", (book, s["epoch"]))]
            fills = [{"date": f["sim_date"], "text": f"order {f['order_id']}: {f['qty']} @ ₹{f['price_paise'] / 100:,.2f}"
                      f" (fees ₹{f['fees_paise'] / 100:,.2f})", "note": f["note"]}
                     for f in conn.execute("SELECT f.* FROM fills f JOIN orders o ON o.order_id=f.order_id WHERE "
                                           "o.book_id=? AND o.epoch=? ORDER BY f.fill_id DESC LIMIT 6", (book, s["epoch"]))]
            problems = E.reconcile(conn, book)
            books.append({"book": book, "kind": E.book_kind(conn, book), "replay_date": day or "not started",
                          "mode": s["mode"], "kill_switch": bool(s["kill_switch"]), "cash": format_inr(free),
                          "reserved": format_inr(res), "value": format_inr(E.equity(conn, book, market, day)) if day else "-",
                          "positions": rows, "orders": orders, "fills": fills, "snapshot": s["snapshot_note"] or "",
                          "reconciled": not problems, "problems": problems})
        return {"available": True, "books": books, "prices": market.mode}
    finally:
        conn.close()


def search_index(b: Briefing) -> list[dict]:
    """What the search box can find: holdings, watched stocks, charted stocks, IPOs (all local)."""
    items = []
    if b.risk:
        items += [{"name": v.holding.name, "kind": "holding", "page": "portfolio"} for v in b.risk.holdings]
        items += [{"name": w.name, "kind": "watched", "page": "portfolio"} for w in b.risk.watchlist]
    items += [{"name": c["name"], "kind": "chart", "page": "charts", "id": c["id"]} for c in charts_index(b)]
    items += [{"name": c["company"], "kind": "IPO", "page": "ipos"} for c in ipos(b)["cards"]]
    return items
