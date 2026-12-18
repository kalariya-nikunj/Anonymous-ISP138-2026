"""Build a language-neutral answer from a reviewed Briefing. Read-only: it only looks at objects in memory."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from zavix.core.money import format_inr
from zavix.core.timeutil import IST, parse_utc_iso

from zavix.agents.evidence_review.models import Verdict
from zavix.briefing.pipeline import Briefing

CAVEAT_CODES = {"untested_hypothesis", "media_only", "superseded_version", "self_reported", "contradiction",
                "computed_not_rechecked"}
INTENTS = ("summary", "changes", "portfolio", "impact", "risk", "uncertain", "company", "charts", "ipo")


def when(value: str | datetime | None) -> str:
    """One date-time format for every language: 2026-12-18 07:00 IST."""
    dt = parse_utc_iso(value) if isinstance(value, str) else value
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M IST")


@dataclass
class Item:
    key: str  # phrase key
    slots: dict[str, str] = field(default_factory=dict)  # language-neutral values, already formatted
    phrase_slots: dict[str, str] = field(default_factory=dict)  # slot -> phrase key, translated at render time
    caveats: list[str] = field(default_factory=list)  # caveat codes
    citations: list[str] = field(default_factory=list)


@dataclass
class Section:
    key: str
    count: int | None = None
    items: list[Item] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # phrase keys shown under the section
    english_lines: list[str] = field(default_factory=list)  # passed through untranslated, clearly labelled


@dataclass
class Answer:
    intent: str
    as_of: str
    test_data: bool
    held_back: int
    sections: list[Section] = field(default_factory=list)
    refused: bool = False


def _caveats(b: Briefing, claim_id: str) -> list[str]:
    r = b.reviews.get(claim_id)
    if r is None or r.verdict != Verdict.QUALIFY:
        return []
    out = []
    for f in r.findings:
        code = f.code if f.code in CAVEAT_CODES else "other"
        if code not in out:
            out.append(code)
    return out


def _shown(b: Briefing, claim_id: str) -> bool:
    v = b.verdict(claim_id)
    return v is not None and v <= Verdict.QUALIFY


def section_changes(b: Briefing) -> list[Section]:
    changes = Section("section_changes", notes=["titles_note"])
    for e in b.digest.new + b.digest.revised:
        cid = f"A01:{e.evidence_id}"
        if not _shown(b, cid):
            continue
        slots = {"title": e.title, "publisher": e.publisher, "link": e.link}
        key = "item_change_nodate"
        if e.published_at and "time_of_day_unknown" not in e.flags:
            key, slots["date"] = "item_change", when(e.published_at)
        changes.items.append(Item(key, slots, caveats=_caveats(b, cid), citations=[e.evidence_id]))
    changes.count = len(changes.items)

    drivers = Section("section_drivers")
    for n in b.impact.notes:
        cid = f"A02:{n.signal.signal_id}/v{n.signal.version}:fact"
        if not _shown(b, cid) or n.status in ("invalid", "unknown_driver"):
            continue
        driver = {"driver": f"driver_{n.signal.driver}"}
        caveats = _caveats(b, cid)
        if n.change_pct is not None:
            item = Item("item_driver_level",
                        {"pct": str(abs(n.change_pct)), "prev": str(n.signal.previous_value),
                         "cur": str(n.signal.current_value)},
                        {**driver, "move": "word_up" if n.change_pct >= 0 else "word_down"})
        else:
            item = Item("item_driver_policy", {}, {**driver, "decision": f"decision_{n.signal.decision}"})
            if n.signal.surprise == "unknown":
                caveats = caveats + ["surprise_unknown"]
        item.caveats, item.citations = caveats, list(n.signal.evidence_ids)
        drivers.items.append(item)
    drivers.count = len(drivers.items)
    return [changes, drivers]


def section_portfolio(b: Briefing) -> list[Section]:
    s = Section("section_portfolio")
    r = b.risk
    if r is None:
        s.notes.append("no_portfolio")
        return [s]
    total = str(len(r.holdings))
    s.items.append(Item("item_value", {"value": format_inr(r.total_value_paise), "priced": str(r.priced),
                                       "total": total, "mode": r.price_mode}))
    pnl = ("+" if r.pnl_paise > 0 else "") + format_inr(r.pnl_paise)
    s.items.append(Item("item_pnl", {"pnl": pnl, "known": str(r.pnl_count), "total": total}))
    return [s]


def section_impact(b: Briefing) -> list[Section]:
    s = Section("section_impact", notes=["sector_note"])
    if b.risk is None:
        s.notes = ["no_portfolio"]
        return [s]
    evidence = {n.driver_label: (n.signal.driver, n.signal.evidence_ids) for n in b.impact.analysed}
    for m in b.risk.impact:
        driver_id, ev = evidence.get(m.driver, (None, []))
        phrase = {"direction": f"dir_{m.direction}"}
        slots = {"sector": m.sector_label}
        if driver_id:
            phrase["driver"] = f"driver_{driver_id}"
        else:
            slots["driver"] = m.driver
        if m.held:
            held = ", ".join(f"{n} ({w}%)" if w is not None else f"{n} (-)" for n, w in m.held)
            s.items.append(Item("item_impact", {**slots, "holdings": held}, dict(phrase),
                                caveats=["untested_hypothesis"], citations=list(ev)))
        if m.watched:
            s.items.append(Item("item_impact_watched", {**slots, "watched": ", ".join(m.watched)}, dict(phrase),
                                caveats=["untested_hypothesis"], citations=list(ev)))
    s.count = len(s.items)
    if b.risk.unmatched_unknown:
        s.items.append(Item("unchecked_unknown", {"names": ", ".join(b.risk.unmatched_unknown)}))
    return [s]


def section_risk(b: Briefing) -> list[Section]:
    s = Section("section_risk")
    if b.risk is None:
        s.notes = ["no_portfolio"]
        return [s]
    for kind, subject, weight, limit in b.risk.breach_items:
        slots = {"weight": str(weight), "limit": str(limit)}
        if kind != "unknown":  # the unknown-sector sentence names no subject
            slots["name"] = subject
        s.items.append(Item(f"item_breach_{kind}", slots))
    s.count = len(s.items)
    if not s.items:
        s.notes.append("risk_none")
    return [s]


def section_uncertain(b: Briefing) -> list[Section]:
    gaps: list[str] = [f"Contradiction: {c}" for c in b.contradictions]
    gaps += b.extraction.gaps + b.digest.gaps + b.impact.gaps + (b.risk.gaps if b.risk else [])
    unique = list(dict.fromkeys(gaps))
    s = Section("section_uncertain", items=[Item("item_gap_summary", {"count": str(len(unique))})],
                english_lines=unique)
    return [s]


def section_company(b: Briefing) -> list[Section]:
    s = Section("section_company")
    if b.fundamentals is None:
        return []
    for c in b.fundamentals.companies:
        cid = f"A05:{c.company.instrument_id}:results"
        if c.latest is None or not _shown(b, cid):
            continue
        slots = {"company": c.company.name, "period": str(c.latest.period_end), "revenue": str(c.latest.revenue),
                 "margin": str(c.ebitda_margin) if c.ebitda_margin is not None else "-"}
        key = "item_company"
        if c.revenue_yoy is not None:
            key, slots["growth"] = "item_company_yoy", f"{c.revenue_yoy:+}"
        s.items.append(Item(key, slots, caveats=_caveats(b, cid), citations=[c.latest.evidence_id]))
        for r in b.shown(f"A05:{c.company.instrument_id}:"):
            if r.claim.claim_id != cid:  # flags and valuation: passed through in English, clearly labelled
                warn = f" [{'; '.join(f.message for f in r.findings)}]" if r.findings else ""
                s.english_lines.append(r.claim.text + warn)
    for f in b.fundamentals.funds:
        cid = f"A05F:{f.fund_id}:exposure"
        if f.factsheet is None or not _shown(b, cid):
            continue
        fs = f.factsheet
        if f.current_sectors is None:
            item = Item("item_fund_stale", {"fund": fs.fund_name, "date": str(fs.portfolio_as_of),
                                            "days": str(f.age_days)})
        else:
            item = Item("item_fund_fresh", {"fund": fs.fund_name, "date": str(fs.portfolio_as_of),
                                            "sectors": ", ".join(f"{k} {v}%" for k, v in f.current_sectors.items())})
        item.caveats, item.citations = _caveats(b, cid), [f"FS:{f.fund_id}:{fs.portfolio_as_of}"]
        s.items.append(item)
    s.count = len(s.items)
    if s.items:
        s.notes.append("sector_note")
    return [s]


TRENDS = ("uptrend", "downtrend", "mixed", "unknown")


def section_charts(b: Briefing) -> list[Section]:
    if not b.technical:
        return []
    s = Section("section_charts")
    for v in b.technical:
        iid = v.instrument.instrument_id
        cid = f"A06:{iid}:summary"
        if v.close is None or not _shown(b, cid):
            continue
        trend = v.trend.split(" ")[0]
        s.items.append(Item("item_chart", {"name": v.instrument.name, "close": f"₹{v.close}",
                                           "date": str(v.last_date), "low": f"₹{v.low_52w}", "high": f"₹{v.high_52w}"},
                            {"trend": f"trend_{trend if trend in TRENDS else 'unknown'}"},
                            caveats=_caveats(b, cid), citations=[f"BARS:{iid}"]))
        for g in v.series.gaps:
            gid = f"A06:{iid}:gap:{g.session_date}"
            if not _shown(b, gid):
                continue
            slots = {"name": v.instrument.name, "date": str(g.session_date), "raw": str(g.raw_change_pct)}
            if g.kind == "corporate_action":
                key = "item_gap_split"
                slots |= {"ratio": g.ratio or "?", "adj": str(g.adjusted_change_pct)}
            elif g.kind == "looks_like_split_unrecorded":
                key, slots["k"] = "item_gap_lookslike", str(g.like_ratio)
            else:
                key = "item_gap_unexplained"
            s.items.append(Item(key, slots, caveats=_caveats(b, gid), citations=[f"BARS:{iid}"]))
    s.count = len(s.items)
    return [s]


def section_ipo(b: Briefing) -> list[Section]:
    if not b.ipos:
        return []
    s = Section("section_ipo")
    for v in b.ipos:
        d = v.doc
        cid = f"A07:{d.issue_id}:terms"
        if not _shown(b, cid):
            continue
        doc_id = f"DOC:{d.issue_id}:v{d.version}"
        s.items.append(Item("item_ipo", {"company": d.company, "board": d.board, "low": f"₹{d.price_band_low}",
                                         "high": f"₹{d.price_band_high}", "lot": str(d.lot_size),
                                         "min": format_inr(v.min_application_paise), "open": str(d.open_date),
                                         "close": str(d.close_date)},
                            {"status": f"status_{v.status}"}, caveats=_caveats(b, cid), citations=[doc_id]))
        vid = f"A07:{d.issue_id}:valuation"
        if _shown(b, vid):
            slots = {"company": d.company, "price": f"₹{d.price_band_high}", "mcap": str(v.mcap_crore)}
            phrase = {}
            if v.pe is not None:
                slots["pe"] = str(v.pe)
            else:
                phrase["pe"] = "pe_not_meaningful"
            s.items.append(Item("item_ipo_valuation", slots, phrase, caveats=_caveats(b, vid), citations=[doc_id]))
        if _shown(b, f"A07:{d.issue_id}:correction"):
            s.items.append(Item("item_ipo_corrected", {"company": d.company, "version": str(d.version)},
                                citations=[doc_id]))
        for r in b.shown(f"A07:{d.issue_id}:flag:"):
            s.english_lines.append(r.claim.text)
    s.count = len([i for i in s.items if i.key == "item_ipo"])
    quotes = sum(v.grey_market_quotes for v in b.ipos)
    if quotes:
        s.items.append(Item("grey_market_note", {"count": str(quotes)}))
    return [s]


BUILDERS = {"changes": section_changes, "portfolio": section_portfolio, "impact": section_impact,
            "risk": section_risk, "uncertain": section_uncertain, "company": section_company,
            "charts": section_charts, "ipo": section_ipo}
SUMMARY_ORDER = ("changes", "portfolio", "impact", "risk", "company", "charts", "ipo", "uncertain")


def build_answer(b: Briefing, intent: str) -> Answer:
    held_back = sum(1 for r in b.reviews.values() if r.verdict >= Verdict.WITHHOLD)
    a = Answer(intent, when(b.inputs.as_of), bool({"FIXTURE", "SYNTHETIC"} & b.modes), held_back)
    if intent == "order":
        a.refused = True
        return a
    if intent == "summary":
        for name in SUMMARY_ORDER:
            a.sections += BUILDERS[name](b)
    elif intent in BUILDERS:
        a.sections = BUILDERS[intent](b)
    return a
