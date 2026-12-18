"""Company results, shareholding, valuation inputs and peer comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

from zavix.core.timeutil import parse_utc_iso

from .models import Company, FundamentalsFile, QuarterResult, Shareholding, Thresholds

PCT = Decimal("0.01")


def growth_pct(new: Decimal, old: Decimal) -> Decimal | None:
    """Percentage change; None when the base is zero or negative (growth from a loss is not meaningful)."""
    if old <= 0:
        return None
    return ((new - old) / old * 100).quantize(PCT, rounding=ROUND_HALF_UP)


def margin_pct(part: Decimal, revenue: Decimal) -> Decimal | None:
    if revenue <= 0:
        return None
    return (part / revenue * 100).quantize(PCT, rounding=ROUND_HALF_UP)


def bps(new: Decimal, old: Decimal) -> int:
    return int(((new - old) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _year_ago(d: date) -> date:
    return d.replace(year=d.year - 1)


def _previous_quarter_end(d: date) -> date:
    month = d.month - 3 if d.month > 3 else d.month + 9
    year = d.year if d.month > 3 else d.year - 1
    last_day = {3: 31, 6: 30, 9: 30, 12: 31}[month]
    return date(year, month, last_day)


def known_results(data: FundamentalsFile, instrument_id: str, as_of: datetime) -> tuple[dict[date, QuarterResult],
                                                                                       dict[date, QuarterResult]]:
    """Latest filing per quarter known at as_of, plus the earlier filing it replaced (restatements)."""
    latest: dict[date, QuarterResult] = {}
    replaced: dict[date, QuarterResult] = {}
    rows = sorted((r for r in data.results if r.instrument_id == instrument_id and parse_utc_iso(r.filed_at) <= as_of),
                  key=lambda r: parse_utc_iso(r.filed_at))
    for r in rows:
        if r.period_end in latest:
            replaced[r.period_end] = latest[r.period_end]
        latest[r.period_end] = r
    return latest, replaced


@dataclass
class CompanyView:
    company: Company
    latest: QuarterResult | None
    yoy_base: QuarterResult | None = None
    qoq_base: QuarterResult | None = None
    revenue_yoy: Decimal | None = None
    profit_yoy: Decimal | None = None
    revenue_qoq: Decimal | None = None
    ebitda_margin: Decimal | None = None
    margin_change_bps: int | None = None
    ttm_eps: Decimal | None = None
    ttm_quarters: list[date] = field(default_factory=list)
    pe: Decimal | None = None
    pe_note: str = ""
    peer_median_margin: Decimal | None = None
    peer_count: int = 0
    shareholding: tuple[Shareholding, Shareholding] | None = None
    restated: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)


def analyse_company(data: FundamentalsFile, company: Company, as_of: datetime, t: Thresholds,
                    price: Decimal | None = None, price_note: str = "") -> CompanyView:
    results, replaced = known_results(data, company.instrument_id, as_of)
    if not results:
        return CompanyView(company, None, gaps=[f"{company.name}: no results known by this date"])
    last_period = max(results)
    v = CompanyView(company, results[last_period])
    L = v.latest
    v.evidence_ids.append(L.evidence_id)
    v.ebitda_margin = margin_pct(L.ebitda, L.revenue)

    for period, old in sorted(replaced.items()):
        new = results[period]
        changes = [f"{name} {getattr(old, name)} → {getattr(new, name)}"
                   for name in ("revenue", "ebitda", "net_profit", "eps") if getattr(old, name) != getattr(new, name)]
        v.restated.append(f"quarter ending {period} restated on {new.filed_at[:10]}: " + ", ".join(changes))
        v.flags.append(f"Restated figures for the quarter ending {period}")

    yo = results.get(_year_ago(last_period))
    if yo is None:
        v.gaps.append(f"{company.name}: no result for the quarter a year earlier - year-on-year change unknown")
    else:
        v.yoy_base = yo
        v.revenue_yoy = growth_pct(L.revenue, yo.revenue)
        v.profit_yoy = growth_pct(L.net_profit, yo.net_profit)
        old_margin = margin_pct(yo.ebitda, yo.revenue)
        if v.ebitda_margin is not None and old_margin is not None:
            v.margin_change_bps = bps(v.ebitda_margin, old_margin)
        if v.revenue_yoy is not None and abs(v.revenue_yoy) >= t.revenue_yoy_pct:
            v.flags.append(f"Revenue {v.revenue_yoy:+}% year on year")
        if v.profit_yoy is not None and abs(v.profit_yoy) >= t.net_profit_yoy_pct:
            v.flags.append(f"Net profit {v.profit_yoy:+}% year on year")
        if v.margin_change_bps is not None and abs(v.margin_change_bps) >= t.margin_change_bps:
            v.flags.append(f"EBITDA margin {v.margin_change_bps:+} bps year on year "
                           f"({old_margin}% → {v.ebitda_margin}%)")
        v.evidence_ids.append(yo.evidence_id)

    qo = results.get(_previous_quarter_end(last_period))
    if qo is not None:
        v.qoq_base = qo
        v.revenue_qoq = growth_pct(L.revenue, qo.revenue)
        if (qo.net_profit < 0) != (L.net_profit < 0):
            v.flags.append("Returned to profit after a loss quarter" if L.net_profit >= 0
                           else "Swung to a loss after a profitable quarter")

    # Valuation: only from four consecutive known quarters and a stated price
    quarters, d = [], last_period
    for _ in range(4):
        if d not in results:
            break
        quarters.append(d)
        d = _previous_quarter_end(d)
    if len(quarters) == 4:
        v.ttm_quarters = quarters
        v.ttm_eps = sum((results[q].eps for q in quarters), Decimal(0))
        v.assumptions.append(f"Trailing EPS ₹{v.ttm_eps} = sum of quarters ending {', '.join(map(str, quarters))}"
                             f" ({'consolidated' if L.consolidated else 'standalone'} figures)")
        if price is None:
            v.pe_note = "P/E unknown: no price"
        elif v.ttm_eps <= 0:
            v.pe_note = "P/E not meaningful: trailing EPS is zero or negative"
        else:
            v.pe = (price / v.ttm_eps).quantize(PCT, rounding=ROUND_HALF_UP)
            v.assumptions.append(f"Price ₹{price} {price_note}".strip())
    else:
        v.pe_note = f"P/E unknown: only {len(quarters)} consecutive quarter(s) known, 4 needed"
        v.gaps.append(f"{company.name}: {v.pe_note}")

    # Peers: same sector, latest margins, needs enough peers
    if company.sector:
        peer_margins = []
        for other in data.companies:
            if other.instrument_id == company.instrument_id or other.sector != company.sector:
                continue
            pr, _ = known_results(data, other.instrument_id, as_of)
            if pr:
                m = margin_pct(pr[max(pr)].ebitda, pr[max(pr)].revenue)
                if m is not None:
                    peer_margins.append(m)
        v.peer_count = len(peer_margins)
        if v.peer_count >= t.min_peers:
            v.peer_median_margin = Decimal(str(median(peer_margins))).quantize(PCT, rounding=ROUND_HALF_UP)
        else:
            v.gaps.append(f"{company.name}: {v.peer_count} peer(s) with results - too few for a comparison")
    else:
        v.gaps.append(f"{company.name}: sector unknown - no peer comparison")

    # Shareholding: latest two filings known at as_of
    sh = sorted((s for s in data.shareholding
                 if s.instrument_id == company.instrument_id and parse_utc_iso(s.filed_at) <= as_of),
                key=lambda s: s.quarter_end)
    if len(sh) >= 2:
        prev, cur = sh[-2], sh[-1]
        v.shareholding = (prev, cur)
        promoter = cur.promoter_pct - prev.promoter_pct
        pledge = cur.pledged_pct - prev.pledged_pct
        if abs(promoter) >= t.promoter_change_pp:
            v.flags.append(f"Promoter stake {promoter:+} percentage points ({prev.promoter_pct}% → {cur.promoter_pct}%)")
        if pledge >= t.pledge_increase_pp:
            v.flags.append(f"Pledged promoter shares up {pledge} pp to {cur.pledged_pct}% of total shares")
    else:
        v.gaps.append(f"{company.name}: fewer than two shareholding filings known - no change measured")
    return v
