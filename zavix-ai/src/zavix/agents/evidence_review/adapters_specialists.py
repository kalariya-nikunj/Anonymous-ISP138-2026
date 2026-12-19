"""Claims and evidence for the specialist agents 05 (company & fund), 06 (technical) and 07 (IPO).

Raw inputs become ordinary evidence (filings, factsheets, price bars, corporate actions, offer documents,
subscription figures). Each agent's computed numbers become a separate calculation record (derived=True)
that names its inputs. Grey-market quotes are never turned into evidence or claims.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from zavix.core.timeutil import IST, to_utc_iso

from zavix.agents.company_fund import AGENT_NAME as A05
from zavix.agents.company_fund.company import known_results
from zavix.agents.company_fund.models import FundamentalsFile
from zavix.agents.company_fund.report import Fundamentals
from zavix.agents.ipo import AGENT_NAME as A07
from zavix.agents.ipo.analyse import IssueView
from zavix.agents.ipo.models import IpoFile
from zavix.agents.ipo.models import load_settings as ipo_settings
from zavix.agents.portfolio_risk.inputs import PriceFile
from zavix.agents.technical import AGENT_NAME as A06
from zavix.agents.technical.analyse import TechView
from zavix.agents.technical.models import Settings as TechSettings

from .models import Claim, Evidence


def _num(*xs) -> list[Decimal]:
    return [Decimal(str(x)) for x in xs if x is not None]


def _calc(eid: str, values: list[Decimal], inputs: list[str], observed: str, mode: str) -> Evidence:
    return Evidence(evidence_id=eid, source_kind="official", observed_at=observed, values=values, root=eid,
                    mode=mode, derived=True, inputs=list(dict.fromkeys(inputs)))


# ---------------------------------------------------------------- prices (used by Agent 05's P/E)

def price_id(iid: str, day) -> str:
    return f"PRICE:{iid}:{day}"


def evidence_from_prices(p: PriceFile) -> list[Evidence]:
    return [Evidence(evidence_id=price_id(x.instrument_id, x.as_of), source_kind="market_data",
                     observed_at=f"{x.as_of}T10:30:00Z", text=f"{x.instrument_id} price {x.price} ({x.source})",
                     values=[x.price], root=price_id(x.instrument_id, x.as_of), mode=p.mode,
                     self_reported=p.mode == "MANUAL") for x in p.prices]


# ---------------------------------------------------------------- Agent 05

def evidence_from_fundamentals(d: FundamentalsFile) -> list[Evidence]:
    names = {c.instrument_id: c.name for c in d.companies}
    manual = d.mode == "MANUAL"
    out = [Evidence(evidence_id=r.evidence_id, source_kind="official", observed_at=r.filed_at,
                    text=f"{names.get(r.instrument_id, r.instrument_id)} results for the quarter ending {r.period_end}",
                    values=_num(r.revenue, r.ebitda, r.net_profit, r.eps), root=r.evidence_id, mode=d.mode,
                    self_reported=manual) for r in d.results]
    out += [Evidence(evidence_id=f"SH:{s.instrument_id}:{s.quarter_end}", source_kind="official",
                     observed_at=s.filed_at, text=f"shareholding pattern {s.quarter_end}",
                     values=_num(s.promoter_pct, s.pledged_pct, s.fii_pct, s.dii_pct, s.public_pct),
                     root=f"SH:{s.instrument_id}:{s.quarter_end}", mode=d.mode, self_reported=manual)
            for s in d.shareholding]
    out += [Evidence(evidence_id=f"FS:{f.fund_id}:{f.portfolio_as_of}", source_kind="official",
                     observed_at=f.published_at, text=f"{f.fund_name} portfolio as of {f.portfolio_as_of}",
                     values=[h.weight_pct for h in f.holdings] + [f.cash_pct, f.disclosed_pct],
                     root=f"FS:{f.fund_id}:{f.portfolio_as_of}", mode=d.mode, self_reported=manual)
            for f in d.factsheets]
    return out


def specialist_05(d: FundamentalsFile, r: Fundamentals, prices: PriceFile | None = None,
                  only: set[str] | None = None) -> tuple[list[Claim], list[Evidence]]:
    as_of = to_utc_iso(r.as_of)
    claims, calcs = [], []
    known_prices = prices.known_at(r.as_of.astimezone(IST).date()) if prices else {}
    for c in r.companies:
        iid = c.company.instrument_id
        if c.latest is None or (only is not None and iid not in only):
            continue
        L, Y = c.latest, c.yoy_base
        res = [L.evidence_id] + ([Y.evidence_id] if Y else [])
        sh = [f"SH:{x.instrument_id}:{x.quarter_end}" for x in (c.shareholding or ())]
        inputs = res + sh
        peers = []
        for other in d.companies:
            if other.sector == c.company.sector and other.instrument_id != iid:
                pr, _ = known_results(d, other.instrument_id, r.as_of)
                if pr:
                    peers.append(pr[max(pr)].evidence_id)
        ttm_ids = []
        for q in c.ttm_quarters:
            latest, _ = known_results(d, iid, r.as_of)
            ttm_ids.append(latest[q].evidence_id)
        p = known_prices.get(iid)
        price_ev = [price_id(iid, p.as_of)] if (p and c.pe is not None) else []
        calc_id = f"CALC:A05:{iid}"
        values = _num(c.revenue_yoy, c.profit_yoy, c.revenue_qoq, c.ebitda_margin, c.ttm_eps, c.pe,
                      c.peer_median_margin, c.peer_count)
        if c.margin_change_bps is not None:
            values += _num(abs(c.margin_change_bps))
        if c.shareholding:
            a, b = c.shareholding
            values += _num(abs(b.promoter_pct - a.promoter_pct), b.pledged_pct - a.pledged_pct)
        calcs.append(_calc(calc_id, values, inputs + peers + ttm_ids + price_ev, L.filed_at, d.mode))

        text = f"{c.company.name} quarter ending {L.period_end}: revenue {L.revenue} crore"
        if Y:
            text += f" vs {Y.revenue} a year earlier ({c.revenue_yoy:+}%)"
        if c.ebitda_margin is not None:
            text += f"; EBITDA margin {c.ebitda_margin}%"
        claims.append(Claim(claim_id=f"A05:{iid}:results", produced_by=A05, kind="fact", text=text,
                            evidence_ids=res, as_of=as_of))
        for i, flag in enumerate(c.flags):
            claims.append(Claim(claim_id=f"A05:{iid}:flag:{i}", produced_by=A05, kind="fact",
                                text=f"{c.company.name}: {flag}", evidence_ids=inputs + [calc_id], as_of=as_of))
        if c.pe is not None:
            claims.append(Claim(claim_id=f"A05:{iid}:valuation", produced_by=A05, kind="fact",
                                text=f"{c.company.name}: P/E {c.pe} at price ₹{p.price} and trailing EPS ₹{c.ttm_eps}",
                                evidence_ids=price_ev + ttm_ids + [calc_id], as_of=as_of))
    for f in r.funds:
        fs = f.factsheet
        if fs is None:
            continue
        fs_id = f"FS:{f.fund_id}:{fs.portfolio_as_of}"
        calc_id = f"CALC:A05F:{f.fund_id}"
        values = _num(f.age_days) + list((f.current_sectors or f.historical_sectors or {}).values())
        values += [w for _, w in f.overlap_with_direct] + _num(sum((w for _, w in f.overlap_with_direct), Decimal(0)),
                                                                len(f.overlap_with_direct))
        calcs.append(_calc(calc_id, values, [fs_id], fs.published_at, d.mode))
        if f.current_sectors is None:
            text = (f"{fs.fund_name}: latest portfolio is as of {fs.portfolio_as_of}, {f.age_days} days old; "
                    "current exposure unknown")
        else:
            text = f"{fs.fund_name}: portfolio as of {fs.portfolio_as_of} by sector: " + ", ".join(
                f"{k} {v}%" for k, v in f.current_sectors.items())
        claims.append(Claim(claim_id=f"A05F:{f.fund_id}:exposure", produced_by=A05, kind="fact", text=text,
                            evidence_ids=[fs_id, calc_id], as_of=as_of))
        if f.current_sectors is not None and f.overlap_with_direct:
            total = sum((w for _, w in f.overlap_with_direct), Decimal(0))
            claims.append(Claim(claim_id=f"A05F:{f.fund_id}:overlap", produced_by=A05, kind="fact",
                                text=f"{len(f.overlap_with_direct)} of your direct holdings are inside {fs.fund_name} "
                                     f"({total}% of the fund)", evidence_ids=[fs_id, calc_id], as_of=as_of))
    return claims, calcs


# ---------------------------------------------------------------- Agent 06

def specialist_06(views: list[TechView], as_of: datetime, s: TechSettings, mode: str,
                  only: set[str] | None = None) -> tuple[list[Claim], list[Evidence]]:
    t = to_utc_iso(as_of)
    claims, evidence = [], []
    for v in views:
        iid = v.instrument.instrument_id
        if v.close is None or (only is not None and iid not in only):
            continue
        bars = v.series.bars
        bars_id = f"BARS:{iid}"
        observed = max(b.raw.received_at for b in bars)
        evidence.append(Evidence(evidence_id=bars_id, source_kind="market_data", observed_at=observed,
                                 text=f"{v.instrument.name} daily bars {bars[0].session_date} to {bars[-1].session_date}",
                                 values=[x for b in bars for x in (b.raw.open, b.raw.high, b.raw.low, b.raw.close)],
                                 root=bars_id, mode=mode, self_reported=mode == "MANUAL"))
        ca_ids = []
        for a in v.series.actions_applied:
            cid = f"CA:{iid}:{a.ex_date}"
            ca_ids.append(cid)
            evidence.append(Evidence(evidence_id=cid, source_kind="official", observed_at=a.announced_at,
                                     text=f"{a.kind} {a.shares_before}:{a.shares_after} ex {a.ex_date}",
                                     values=_num(a.shares_before, a.shares_after), root=cid, mode=mode))
        calc_id = f"CALC:A06:{iid}"
        values = _num(v.close, v.day_change_pct, v.sma20, v.sma50, v.sma200, v.volatility_pct, v.atr, v.rsi,
                      v.high_52w, v.low_52w, v.from_high_pct, v.volume_ratio, v.instrument.price_band_pct,
                      s.volatility_window, s.atr_window, s.rsi_window, s.year_bars, 20, 50, 200)
        values += v.support + v.resistance
        values += [x for g in v.series.gaps for x in (g.raw_change_pct, g.adjusted_change_pct)]
        values += _num(*(g.like_ratio for g in v.series.gaps if g.like_ratio), 1)  # "looks like a 1:k split"
        evidence.append(_calc(calc_id, values, [bars_id] + ca_ids, observed, mode))
        cite = [bars_id] + ca_ids + [calc_id]
        trend = v.trend.split(" ")[0]
        claims.append(Claim(claim_id=f"A06:{iid}:summary", produced_by=A06, kind="fact", as_of=t, evidence_ids=cite,
                            # wording without bare numbers ("52-week") so every figure in the claim is checkable
                            text=f"{v.instrument.name}: close ₹{v.close} on {v.last_date}; trend {trend}; "
                                 f"range over the last year ₹{v.low_52w}-₹{v.high_52w}"))
        notes = {g.note for g in v.series.gaps}
        for g in v.series.gaps:
            claims.append(Claim(claim_id=f"A06:{iid}:gap:{g.session_date}", produced_by=A06, kind="fact", as_of=t,
                                evidence_ids=cite, text=f"{v.instrument.name}: {g.session_date}: {g.note}"))
        for i, f in enumerate(x for x in v.flags if not any(x.endswith(n) for n in notes)):
            claims.append(Claim(claim_id=f"A06:{iid}:flag:{i}", produced_by=A06, kind="fact", as_of=t,
                                evidence_ids=cite, text=f"{v.instrument.name}: {f}"))
    return claims, evidence


# ---------------------------------------------------------------- Agent 07

def evidence_from_ipo(d: IpoFile) -> list[Evidence]:
    out = []
    for doc in d.documents:
        eid = f"DOC:{doc.issue_id}:v{doc.version}"
        values = _num(doc.price_band_low, doc.price_band_high, doc.lot_size, doc.fresh_issue_crore, doc.ofs_crore,
                      doc.post_issue_shares, doc.net_profit_crore, doc.revenue_crore, doc.promoter_post_issue_pct)
        values += [u.crore for u in doc.uses_of_fresh_issue] + [p.pe for p in doc.peers] + list(doc.reservation.values())
        out.append(Evidence(evidence_id=eid, source_kind="official", observed_at=doc.filed_at,
                            text=f"{doc.company} {doc.doc_type} v{doc.version}", values=values, root=eid,
                            mode=d.mode, self_reported=d.mode == "MANUAL"))
    for s in d.subscriptions:
        eid = f"SUB:{s.issue_id}:{s.taken_at}"
        out.append(Evidence(evidence_id=eid, source_kind="official", observed_at=s.taken_at,
                            text=f"subscription {s.issue_id}", values=list(s.times_subscribed.values()), root=eid,
                            mode=d.mode, self_reported=d.mode == "MANUAL"))
    return out


def specialist_07(views: list[IssueView], as_of: datetime, mode: str) -> tuple[list[Claim], list[Evidence]]:
    t = to_utc_iso(as_of)
    claims, calcs = [], []
    for v in views:
        d = v.doc
        doc_id = f"DOC:{d.issue_id}:v{d.version}"
        sub_id = f"SUB:{d.issue_id}:{v.subscription.taken_at}" if v.subscription else None
        calc_id = f"CALC:A07:{d.issue_id}"
        cfg = ipo_settings()  # the thresholds Agent 07 quotes in its warnings ("at least 1.5x", "below 51%")
        calcs.append(_calc(calc_id, _num(cfg.pe_vs_peer_ratio, cfg.ofs_share_flag_pct, cfg.promoter_post_issue_flag_pct,
                                         v.total_crore, v.ofs_share_pct, v.uses_total_crore, v.mcap_crore, v.pe,
                                         v.price_to_sales, v.peer_median_pe, Decimal(v.min_application_paise) / 100,
                                         v.subscription_age_hours, *(x for x in (d.promoter_post_issue_pct,) if x)),
                           [doc_id] + ([sub_id] if sub_id else []), d.filed_at, mode))
        claims.append(Claim(claim_id=f"A07:{d.issue_id}:terms", produced_by=A07, kind="fact", as_of=t,
                            evidence_ids=[doc_id],
                            text=f"{d.company} ({d.board}): {v.status}; price band ₹{d.price_band_low}-₹"
                                 f"{d.price_band_high}, lot {d.lot_size}, fresh issue ₹{d.fresh_issue_crore} crore, "
                                 f"offer for sale ₹{d.ofs_crore} crore, opens {d.open_date}, closes {d.close_date}"))
        pe = f"P/E {v.pe}" if v.pe is not None else "P/E not meaningful (loss)"
        claims.append(Claim(claim_id=f"A07:{d.issue_id}:valuation", produced_by=A07, kind="fact", as_of=t,
                            evidence_ids=[doc_id, calc_id],
                            text=f"{d.company}: at ₹{d.price_band_high}, market value ₹{v.mcap_crore} crore, {pe}"))
        if v.changes:
            old = [f"DOC:{d.issue_id}:v{n}" for n in v.replaced_versions]
            claims.append(Claim(claim_id=f"A07:{d.issue_id}:correction", produced_by=A07, kind="fact", as_of=t,
                                evidence_ids=old + [doc_id],
                                text=f"{d.company}: terms corrected by {d.doc_type} v{d.version}: " + "; ".join(v.changes)))
        if v.subscription:
            subs = ", ".join(f"{k.upper()} {x}x" for k, x in v.subscription.times_subscribed.items())
            claims.append(Claim(claim_id=f"A07:{d.issue_id}:subscription", produced_by=A07, kind="fact", as_of=t,
                                evidence_ids=[sub_id], text=f"{d.company}: subscription {subs}"))
        for i, f in enumerate(x for x in v.flags if not x.startswith("Terms corrected")):
            claims.append(Claim(claim_id=f"A07:{d.issue_id}:flag:{i}", produced_by=A07, kind="fact", as_of=t,
                                evidence_ids=[doc_id, calc_id], text=f"{d.company}: {f}"))
    return claims, calcs
