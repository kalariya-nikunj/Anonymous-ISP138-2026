"""Fund look-through, freshness, mandate checks and overlap.

The rule this file exists for: a factsheet older than the freshness limit cannot
establish CURRENT exposure. Its holdings are shown only as history, clearly
labelled, and every current-exposure answer is 'unknown'.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from zavix.core.timeutil import IST, parse_utc_iso

from .models import Factsheet, FundamentalsFile, Thresholds

UNKNOWN = "UNKNOWN"


@dataclass
class FundView:
    fund_id: str
    factsheet: Factsheet | None
    age_days: int | None = None
    fresh: bool = False
    complete: bool = False
    current_sectors: dict[str, Decimal] | None = None  # None = current exposure unknown
    historical_sectors: dict[str, Decimal] | None = None  # from a stale factsheet: history only
    mandate_issues: list[str] = field(default_factory=list)
    overlap_with_direct: list[tuple[str, Decimal]] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)


def latest_factsheet(data: FundamentalsFile, fund_id: str, as_of: datetime) -> Factsheet | None:
    known = [f for f in data.factsheets if f.fund_id == fund_id and parse_utc_iso(f.published_at) <= as_of]
    return max(known, key=lambda f: (f.portfolio_as_of, f.published_at)) if known else None


def sector_weights(f: Factsheet) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for h in f.holdings:
        key = h.sector or UNKNOWN
        out[key] = out.get(key, Decimal(0)) + h.weight_pct
    if f.cash_pct:
        out["cash"] = f.cash_pct
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def analyse_fund(data: FundamentalsFile, fund_id: str, as_of: datetime, t: Thresholds,
                 direct_isins: dict[str, str] | None = None) -> FundView:
    f = latest_factsheet(data, fund_id, as_of)
    if f is None:
        return FundView(fund_id, None, gaps=[f"{fund_id}: no factsheet known by this date - exposure unknown"])
    day = as_of.astimezone(IST).date()
    v = FundView(fund_id, f, age_days=(day - f.portfolio_as_of).days)
    v.fresh = v.age_days <= t.max_factsheet_age_days
    v.complete = abs(f.disclosed_pct - 100) <= t.complete_tolerance_pct

    if not v.complete:
        v.gaps.append(f"{f.fund_name}: factsheet discloses {f.disclosed_pct}% of the portfolio "
                      "(holdings + cash); the rest is unknown")
    if not v.fresh:
        v.historical_sectors = sector_weights(f)
        v.gaps.append(f"{f.fund_name}: STALE factsheet - portfolio as of {f.portfolio_as_of} is {v.age_days} days "
                      f"old (limit {t.max_factsheet_age_days}); current exposure unknown")
        return v  # nothing below may treat old holdings as current

    v.current_sectors = sector_weights(f)
    if UNKNOWN in v.current_sectors:
        v.gaps.append(f"{f.fund_name}: {v.current_sectors[UNKNOWN]}% of the fund is in holdings with unknown sector")

    equity = sum((h.weight_pct for h in f.holdings), Decimal(0))
    m = f.mandate
    if m.min_equity_pct is not None and v.complete and equity < m.min_equity_pct:
        v.mandate_issues.append(f"equity {equity}% is below the stated minimum {m.min_equity_pct}%")
    if m.max_single_stock_pct is not None:
        for h in f.holdings:
            if h.weight_pct > m.max_single_stock_pct:
                v.mandate_issues.append(f"{h.name} is {h.weight_pct}%, above the stated maximum "
                                        f"{m.max_single_stock_pct}%")
    v.flags += [f"Mandate check: {x}" for x in v.mandate_issues]

    if direct_isins:
        v.overlap_with_direct = [(direct_isins[h.isin], h.weight_pct) for h in f.holdings if h.isin in direct_isins]
        if v.overlap_with_direct:
            total = sum((w for _, w in v.overlap_with_direct), Decimal(0))
            v.flags.append(f"{len(v.overlap_with_direct)} of your direct holdings are also inside this fund "
                           f"({total}% of the fund)")
    return v


def fund_overlap(a: FundView, b: FundView) -> Decimal | None:
    """Common-holdings overlap = sum of the smaller weight for each shared stock. Unknown unless both are fresh
    and fully disclosed."""
    if not (a.fresh and b.fresh and a.complete and b.complete):
        return None
    wa = {h.isin: h.weight_pct for h in a.factsheet.holdings}
    wb = {h.isin: h.weight_pct for h in b.factsheet.holdings}
    return sum((min(wa[i], wb[i]) for i in wa.keys() & wb.keys()), Decimal(0))
