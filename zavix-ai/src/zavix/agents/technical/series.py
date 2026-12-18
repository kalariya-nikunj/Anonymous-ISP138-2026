"""Bar cleaning, split adjustment and gap classification.

Order of work, each step reported:
1. invisible: bars received after the as-of time
2. ignored: incomplete bars (session still trading) - never used in any calculation
3. rejected: impossible bars (e.g. high below close)
4. corrected: two versions of the same session - the later one wins
5. adjusted: prices before a recorded split/bonus divided by its factor, volumes multiplied
6. gaps: every one-day raw move of at least big_move_pct is classified
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from zavix.core.timeutil import parse_utc_iso

from .models import Bar, BarsFile, CorporateAction, Settings

PCT = Decimal("0.01")
SPLIT_RATIOS = (2, 3, 4, 5, 10)


@dataclass
class AdjBar:
    """A cleaned bar with both raw and adjusted values."""
    session_date: date
    raw: Bar
    factor: Decimal  # cumulative adjustment factor applied (1 = none)
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


@dataclass
class Gap:
    session_date: date
    raw_change_pct: Decimal
    adjusted_change_pct: Decimal
    kind: str  # "corporate_action", "looks_like_split_unrecorded", "unexplained"
    note: str
    ratio: str | None = None  # "1:5" for a recorded action
    like_ratio: int | None = None  # k for "looks like a 1:k split"


@dataclass
class Series:
    instrument_id: str
    bars: list[AdjBar]
    actions_applied: list[CorporateAction]
    ignored_incomplete: list[Bar] = field(default_factory=list)
    rejected: list[tuple[Bar, str]] = field(default_factory=list)
    corrected: list[date] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)

    @property
    def unexplained_gaps(self) -> list[Gap]:
        return [g for g in self.gaps if g.kind != "corporate_action"]


def change_pct(new: Decimal, old: Decimal) -> Decimal:
    return ((new - old) / old * 100).quantize(PCT, rounding=ROUND_HALF_UP)


def build_series(data: BarsFile, instrument_id: str, as_of: datetime, s: Settings) -> Series:
    visible = [b for b in data.bars if b.instrument_id == instrument_id and parse_utc_iso(b.received_at) <= as_of]
    ignored = [b for b in visible if not b.complete]
    rejected, by_date, corrected = [], {}, []
    for b in sorted((b for b in visible if b.complete), key=lambda b: parse_utc_iso(b.received_at)):
        problem = b.shape_problem()
        if problem:
            rejected.append((b, problem))
            continue
        if b.session_date in by_date:
            corrected.append(b.session_date)
        by_date[b.session_date] = b
    raws = [by_date[d] for d in sorted(by_date)]
    last = raws[-1].session_date if raws else None

    actions = sorted((a for a in data.actions if a.instrument_id == instrument_id
                      and parse_utc_iso(a.announced_at) <= as_of and last and a.ex_date <= last),
                     key=lambda a: a.ex_date)
    adj = []
    for b in raws:
        f = Decimal(1)
        for a in actions:
            if b.session_date < a.ex_date:
                f *= a.factor
        adj.append(AdjBar(b.session_date, b, f, b.open / f, b.high / f, b.low / f, b.close / f, b.volume * f))

    series = Series(instrument_id, adj, actions, ignored, rejected, corrected)
    for prev, cur in zip(adj, adj[1:]):
        raw = change_pct(cur.raw.close, prev.raw.close)
        if abs(raw) < s.big_move_pct:
            continue
        adjusted = change_pct(cur.close, prev.close)
        action = next((a for a in actions if a.ex_date == cur.session_date), None)
        if action:
            ratio = f"{action.shares_before}→{action.shares_after}"  # share counts, e.g. a 1:1 bonus is 1→2
            note = (f"recorded {action.kind} ({ratio} shares) - raw {raw}% but adjusted {adjusted}%: "
                    + ("not a collapse" if abs(adjusted) < s.big_move_pct else "a large real move as well"))
            series.gaps.append(Gap(cur.session_date, raw, adjusted, "corporate_action", note, ratio=ratio))
            continue
        ratio_now = cur.raw.close / prev.raw.close
        like = next((k for k in SPLIT_RATIOS
                     if abs(ratio_now * k - 1) * 100 <= s.split_ratio_tolerance_pct), None)
        if like:
            series.gaps.append(Gap(cur.session_date, raw, raw, "looks_like_split_unrecorded",
                                   f"raw {raw}% is close to a 1:{like} split, but no corporate action is recorded - "
                                   "check exchange filings; NOT adjusted", like_ratio=like))
        else:
            series.gaps.append(Gap(cur.session_date, raw, raw, "unexplained",
                                   f"raw {raw}% in one day with no recorded corporate action - a real collapse or "
                                   "surge, or a missing record; check exchange filings"))
    return series
