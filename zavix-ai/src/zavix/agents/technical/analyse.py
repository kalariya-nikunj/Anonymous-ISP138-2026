"""Agent 06: one instrument's technical picture, from a cleaned, adjusted series."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from zavix.agents.company_fund.company import CompanyView
from zavix.agents.company_fund.models import Thresholds

from . import indicators as ind
from .models import BarsFile, Settings, TechInstrument
from .patterns import scan
from .series import Series, build_series, change_pct


@dataclass
class TechView:
    instrument: TechInstrument
    series: Series
    last_date: date | None = None
    close: Decimal | None = None
    raw_close: Decimal | None = None
    day_change_pct: Decimal | None = None
    sma20: Decimal | None = None
    sma50: Decimal | None = None
    sma200: Decimal | None = None
    trend: str = "unknown"
    weekly_trend: str = "unknown"
    complete_weeks: int = 0
    volatility_pct: Decimal | None = None
    atr: Decimal | None = None
    rsi: Decimal | None = None
    high_52w: Decimal | None = None
    low_52w: Decimal | None = None
    range_bars: int = 0
    from_high_pct: Decimal | None = None
    volume_ratio: Decimal | None = None
    support: list[Decimal] = field(default_factory=list)
    resistance: list[Decimal] = field(default_factory=list)
    patterns_today: list[str] = field(default_factory=list)
    pattern_counts: dict[str, int] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    fundamental_comparison: str | None = None


def _weekly(series: Series) -> tuple[list[Decimal], int]:
    """Weekly closes from COMPLETE weeks: a week counts only once a later week has started."""
    weeks: dict[tuple[int, int], Decimal] = {}
    for b in series.bars:
        weeks[b.session_date.isocalendar()[:2]] = b.close
    keys = sorted(weeks)
    complete = keys[:-1] if keys else []
    if keys and series.bars[-1].session_date.weekday() == 4:  # last bar is a Friday: that week is done too
        complete = keys
    return [weeks[k] for k in complete], len(complete)


def analyse_instrument(data: BarsFile, inst: TechInstrument, as_of: datetime, s: Settings) -> TechView:
    series = build_series(data, inst.instrument_id, as_of, s)
    v = TechView(inst, series)
    for b in series.ignored_incomplete:
        v.gaps.append(f"{inst.name}: bar for {b.session_date} is incomplete (session still trading) - ignored")
    for b, why in series.rejected:
        v.gaps.append(f"{inst.name}: bar for {b.session_date} rejected - {why}")
    for d in series.corrected:
        v.flags.append(f"Bar for {d} was corrected by a later version; the later version is used")
    if not series.bars:
        v.gaps.append(f"{inst.name}: no complete bars known by this date")
        return v

    bars = series.bars
    closes = [b.close for b in bars]
    last = bars[-1]
    v.last_date, v.close, v.raw_close = last.session_date, ind.q(last.close), last.raw.close
    if len(bars) >= 2:
        v.day_change_pct = change_pct(last.close, bars[-2].close)

    v.sma20, v.sma50, v.sma200 = ind.sma(closes, 20), ind.sma(closes, 50), ind.sma(closes, 200)
    v.trend = ind.trend_state(last.close, v.sma50, v.sma200)
    weekly, v.complete_weeks = _weekly(series)
    w10 = ind.sma(weekly, 10)
    if w10 is not None:
        v.weekly_trend = ("above" if weekly[-1] > w10 else "below") + f" its 10-week average ({v.complete_weeks} complete weeks)"
    v.volatility_pct = ind.volatility_pct(closes, s.volatility_window)
    v.atr = ind.atr(bars, s.atr_window)
    v.rsi = ind.rsi(closes, s.rsi_window)

    year = bars[-s.year_bars:]
    v.range_bars = len(year)
    v.high_52w, v.low_52w = ind.q(max(b.high for b in year)), ind.q(min(b.low for b in year))
    v.from_high_pct = change_pct(last.close, max(b.high for b in year))
    if v.range_bars < s.year_bars:
        v.gaps.append(f"{inst.name}: 52-week range uses only {v.range_bars} bars (less than a year of history)")

    prior = bars[-21:-1]
    if len(prior) == 20:
        avg = sum((b.volume for b in prior), Decimal(0)) / 20
        if avg > 0:
            v.volume_ratio = ind.q(last.volume / avg)
            if v.volume_ratio >= s.unusual_volume_ratio:
                v.flags.append(f"Unusual volume: {v.volume_ratio}x the prior 20-day average")

    if inst.price_band_pct is not None and v.day_change_pct is not None:
        band = inst.price_band_pct
        if v.day_change_pct >= band - Decimal("0.05") and last.raw.close == last.raw.high:
            v.flags.append(f"Closed at the upper circuit ({band}% band)")
        elif v.day_change_pct <= -(band - Decimal("0.05")) and last.raw.close == last.raw.low:
            v.flags.append(f"Closed at the lower circuit ({band}% band)")

    v.support, v.resistance = ind.levels(bars, s.pivot_window, s.level_lookback, last.close)
    v.patterns_today, v.pattern_counts = scan(bars)

    for g in series.gaps:
        v.flags.append(f"{g.session_date}: {g.note}")
    for g in series.unexplained_gaps:
        v.gaps.append(f"{inst.name}: unexplained {g.raw_change_pct}% move on {g.session_date} - averages, range and "
                      "volatility that span it may be misleading")
    if series.actions_applied:
        v.flags.append("Adjusted for " + ", ".join(f"{a.kind} ({a.shares_before}→{a.shares_after} shares, ex {a.ex_date})"
                                                   for a in series.actions_applied)
                       + f"; raw last close ₹{last.raw.close}")
    return v


def fundamental_tone(c: CompanyView, t: Thresholds) -> tuple[str, list[str]]:
    """A plain count of Agent 05's computed changes; not a thesis, not a rating."""
    neg, pos = [], []
    if c.margin_change_bps is not None:
        (neg if c.margin_change_bps <= -t.margin_change_bps else pos if c.margin_change_bps >= t.margin_change_bps
         else []).append(f"margin {c.margin_change_bps:+} bps")
    if c.profit_yoy is not None:
        (neg if c.profit_yoy <= -t.net_profit_yoy_pct else pos if c.profit_yoy >= t.net_profit_yoy_pct
         else []).append(f"net profit {c.profit_yoy:+}%")
    if c.revenue_yoy is not None:
        (neg if c.revenue_yoy <= -t.revenue_yoy_pct else pos if c.revenue_yoy >= t.revenue_yoy_pct
         else []).append(f"revenue {c.revenue_yoy:+}%")
    if c.shareholding:
        p, n = c.shareholding
        if n.promoter_pct - p.promoter_pct <= -t.promoter_change_pp:
            neg.append("promoter stake down")
        if n.pledged_pct - p.pledged_pct >= t.pledge_increase_pp:
            neg.append("pledges up")
    if not neg and not pos:
        return "no material changes", []
    tone = "weaker" if len(neg) > len(pos) else "stronger" if len(pos) > len(neg) else "mixed"
    return tone, [f"- {x}" for x in neg] + [f"+ {x}" for x in pos]


def compare(v: TechView, c: CompanyView | None, t: Thresholds) -> None:
    if c is None or c.latest is None:
        v.fundamental_comparison = "No fundamental data from Agent 05 to compare with."
        return
    tone, items = fundamental_tone(c, t)
    price = "up" if v.trend.startswith("uptrend") else "down" if v.trend.startswith("downtrend") else "mixed"
    if tone in ("weaker", "stronger") and price != "mixed":
        same = (tone == "stronger") == (price == "up")
        verdict = "point the same way" if same else "point different ways"
    else:
        verdict = "do not give a clear picture together"
    results = ("show no material changes" if tone == "no material changes"
               else f"look {tone} ({', '.join(items)})")
    v.fundamental_comparison = (f"Latest filed results {results} and the price trend is {price}: they {verdict}. "
                                "Neither is a forecast, and agreement is not evidence.")
