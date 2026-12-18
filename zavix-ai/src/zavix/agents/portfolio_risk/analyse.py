"""Agent 03 calculations. Pure functions over the portfolio database and inputs.

Rules that make the numbers trustworthy:
- money in whole paise; quantity x price rounded half-up to the nearest paisa, once per holding
- totals and weights only over holdings that HAVE a price; how many are missing is always stated
- profit/loss only where the cost basis is complete
- watchlist items are never part of any total or weight
- prices dated after the report date are invisible
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from zavix.core.timeutil import IST
from zavix.portfolio.store import Holding, holdings, watchlist_items

from zavix.agents.india_impact.models import ImpactReport

from .inputs import PriceFile, PricePoint, RiskProfile

UNKNOWN = "UNKNOWN"
PCT = Decimal("0.01")


def money(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def pct(part: int, whole: int) -> Decimal:
    return (Decimal(part) / Decimal(whole) * 100).quantize(PCT, rounding=ROUND_HALF_UP)


@dataclass
class HoldingView:
    holding: Holding
    instrument_type: str
    price: PricePoint | None
    value_paise: int | None = None
    pnl_paise: int | None = None
    weight_pct: Decimal | None = None
    stale: bool = False
    first_acquired: date | None = None
    last_acquired: date | None = None
    undated_lots: int = 0
    lookthrough: dict[str, Decimal] | None = None  # a fund's sector split from a FRESH factsheet (Agent 05)

    @property
    def sector(self) -> str:
        if self.lookthrough is not None:
            return "fund look-through"
        return self.holding.sector or UNKNOWN

    def sector_parts(self) -> dict[str, int]:
        """Value per sector in paise. A fund with look-through is split; the rounding remainder goes to UNKNOWN."""
        if self.value_paise is None:
            return {}
        if self.lookthrough is None:
            return {self.holding.sector or UNKNOWN: self.value_paise}
        parts = {s: money(Decimal(self.value_paise) * w / 100) for s, w in self.lookthrough.items()}
        parts[UNKNOWN] = parts.get(UNKNOWN, 0) + self.value_paise - sum(parts.values())
        return {s: v for s, v in parts.items() if v}


@dataclass
class WatchView:
    instrument_id: str
    name: str
    sector: str
    price: PricePoint | None
    list_name: str


@dataclass
class ImpactMatch:
    driver: str
    headline: str
    sector_label: str
    sector: str
    direction: str
    mechanism: str
    held: list[tuple[str, Decimal | None]]  # (name, weight %) - weight None if unpriced
    watched: list[str]


@dataclass
class ScenarioRow:
    name: str
    sell_now_paise: int
    outcomes: dict[str, int]  # assumption label -> value after holding


@dataclass
class RiskReport:
    as_of: datetime
    book_id: str
    book_name: str
    book_kind: str
    price_mode: str
    profile: RiskProfile
    holdings: list[HoldingView]
    watchlist: list[WatchView]
    total_value_paise: int
    priced: int
    pnl_paise: int
    pnl_count: int
    cost_complete_paise: int
    sector_weights: dict[str, Decimal]
    breaches: list[str]
    gaps: list[str]
    # the same warnings as data: (kind, subject, weight %, limit %) - kind is holding / sector / unknown
    breach_items: list[tuple[str, str, Decimal, Decimal]] = field(default_factory=list)
    impact: list[ImpactMatch] = field(default_factory=list)
    unmatched_unknown: list[str] = field(default_factory=list)
    impact_mode: str | None = None
    scenario_assumptions: list[Decimal] = field(default_factory=list)
    scenarios: list[ScenarioRow] = field(default_factory=list)


def _lot_dates(conn: sqlite3.Connection, book_id: str, instrument_id: str) -> tuple[date | None, date | None, int]:
    rows = [r[0] for r in conn.execute("SELECT acquired_on FROM lots WHERE book_id=? AND instrument_id=?",
                                       (book_id, instrument_id))]
    dated = sorted(date.fromisoformat(d) for d in rows if d)
    return (dated[0] if dated else None, dated[-1] if dated else None, sum(1 for d in rows if not d))


def analyse(conn: sqlite3.Connection, book_id: str, prices: PriceFile, profile: RiskProfile, as_of: datetime,
            impact: ImpactReport | None = None, assumptions: list[Decimal] | None = None,
            lookthrough: dict[str, dict[str, Decimal]] | None = None) -> RiskReport:
    """`lookthrough`: fund instrument id -> sector weights (%), ONLY from fresh factsheets. A fund without one stays
    in the UNKNOWN bucket - a stale factsheet must never be passed here."""
    lookthrough = lookthrough or {}
    book = conn.execute("SELECT * FROM books WHERE book_id=?", (book_id,)).fetchone()
    if book is None:
        raise ValueError(f"no book {book_id!r}")
    day = as_of.astimezone(IST).date()
    known = prices.known_at(day)
    types = {r[0]: r[1] for r in conn.execute("SELECT instrument_id, type FROM instruments")}

    views: list[HoldingView] = []
    gaps: list[str] = []
    for h in holdings(conn, book_id):
        p = known.get(h.instrument_id)
        first, last, undated = _lot_dates(conn, book_id, h.instrument_id)
        v = HoldingView(h, types[h.instrument_id], p, first_acquired=first, last_acquired=last, undated_lots=undated,
                        lookthrough=lookthrough.get(h.instrument_id))
        if p is None:
            gaps.append(f"{h.name}: no price on or before {day} - value and P&L unknown")
        else:
            v.value_paise = money(h.quantity * p.price * 100)
            v.stale = (day - p.as_of).days > profile.stale_price_days
            if v.stale:
                gaps.append(f"{h.name}: STALE price from {p.as_of} ({(day - p.as_of).days} days old)")
            if h.basis_complete:
                v.pnl_paise = v.value_paise - (h.cost_paise + h.fees_paise)
            else:
                gaps.append(f"{h.name}: cost basis incomplete (imported average) - P&L unknown")
        if h.sector is None and v.lookthrough is None:
            gaps.append(f"{h.name}: sector unknown - exposure cannot be judged")
        elif v.lookthrough is not None and v.lookthrough.get(UNKNOWN):
            gaps.append(f"{h.name}: {v.lookthrough[UNKNOWN]}% of the fund is in holdings with unknown sector")
        views.append(v)

    priced = [v for v in views if v.value_paise is not None]
    total = sum(v.value_paise for v in priced)
    sector_totals: dict[str, int] = {}
    for v in priced:
        v.weight_pct = pct(v.value_paise, total) if total else None
        for s, part in v.sector_parts().items():
            sector_totals[s] = sector_totals.get(s, 0) + part
    sector_weights = {s: pct(val, total) for s, val in sorted(sector_totals.items(), key=lambda x: -x[1])} if total else {}

    breaches, breach_items = [], []
    for v in priced:
        if v.weight_pct is not None and v.weight_pct > profile.max_single_holding_pct:
            breaches.append(f"{v.holding.name} is {v.weight_pct}% of the book "
                            f"(profile '{profile.name}' limit {profile.max_single_holding_pct}%)")
            breach_items.append(("holding", v.holding.name, v.weight_pct, profile.max_single_holding_pct))
    for s, w in sector_weights.items():
        limit = profile.max_unknown_pct if s == UNKNOWN else profile.max_sector_pct
        label = "Unknown-sector holdings are" if s == UNKNOWN else f"Sector '{s}' is"
        if w > limit:
            breaches.append(f"{label} {w}% of the book (profile '{profile.name}' limit {limit}%)")
            breach_items.append(("unknown" if s == UNKNOWN else "sector", s, w, limit))
    if len(priced) < len(views):
        gaps.insert(0, f"Only {len(priced)} of {len(views)} holdings have prices: totals and weights cover "
                       "priced holdings only")

    with_pnl = [v for v in views if v.pnl_paise is not None]
    watch = []
    for w in conn.execute("SELECT watchlist_id, name FROM watchlists ORDER BY name"):
        for r in watchlist_items(conn, w["watchlist_id"]):
            watch.append(WatchView(r["instrument_id"], r["name"], r["sector"] or UNKNOWN,
                                   known.get(r["instrument_id"]), w["name"]))

    report = RiskReport(
        as_of=as_of, book_id=book_id, book_name=book["name"], book_kind=book["kind"], price_mode=prices.mode,
        profile=profile, holdings=views, watchlist=watch, total_value_paise=total, priced=len(priced),
        pnl_paise=sum(v.pnl_paise for v in with_pnl), pnl_count=len(with_pnl),
        cost_complete_paise=sum(v.holding.cost_paise + v.holding.fees_paise for v in with_pnl),
        sector_weights=sector_weights, breaches=breaches, gaps=gaps, breach_items=breach_items,
    )
    if impact is not None:
        _join_impact(report, impact)
    if assumptions:
        _scenarios(report, assumptions)
    return report


def _join_impact(report: RiskReport, impact: ImpactReport) -> None:
    """Match Agent 02's sector notes to holdings and watched items by sector id. Unknown sectors never match."""
    report.impact_mode = impact.mode
    held_ids = {v.holding.instrument_id for v in report.holdings}
    for note in impact.analysed:
        for e in note.effects:
            held = [(v.holding.name, v.weight_pct) for v in report.holdings
                    if v.lookthrough is None and v.holding.sector == e.sector]
            for v in report.holdings:  # part of a fund, through a FRESH factsheet only
                share = (v.lookthrough or {}).get(e.sector)
                if share and v.value_paise is not None and report.total_value_paise:
                    part = money(Decimal(v.value_paise) * share / 100)
                    held.append((f"{v.holding.name} (look-through: {share}% of the fund)",
                                 pct(part, report.total_value_paise)))
            watched = sorted({w.name for w in report.watchlist
                              if w.sector == e.sector and w.instrument_id not in held_ids})
            if held or watched:
                report.impact.append(ImpactMatch(note.driver_label, note.headline, e.label, e.sector,
                                                 e.direction.value, e.mechanism, held, watched))
    if impact.analysed:  # say plainly which positions we could not check against the notes
        report.unmatched_unknown = [v.holding.name for v in report.holdings
                                    if v.holding.sector is None and v.lookthrough is None]
        report.unmatched_unknown += sorted({f"{w.name} (watched)" for w in report.watchlist if w.sector == UNKNOWN})


def _scenarios(report: RiskReport, assumptions: list[Decimal]) -> None:
    """Arithmetic on the user's own assumptions. Not forecasts. Fees, taxes and dividends excluded."""
    report.scenario_assumptions = assumptions
    for v in report.holdings:
        if v.value_paise is None:
            continue
        outcomes = {f"{a:+}%": money(Decimal(v.value_paise) * (1 + a / 100)) for a in assumptions}
        report.scenarios.append(ScenarioRow(v.holding.name, v.value_paise, outcomes))
