"""Fees and fill rules. Pure functions: same inputs, same answer. All money in whole paise.

Fill rules (daily bars only, so every fill is MODELLED and deliberately cautious):
- market: fills at the session open, made worse by slippage; buys round up to the 5-paise tick, sells round down
- limit buy L: open <= L -> fills at the open; low strictly below L -> fills at L; low == L (only touched) -> no fill
  (queue position is unknown); limit sell mirrors this
- stop (stop-loss) sell T: TRIGGERS when low <= T. Triggering is not filling: it then behaves as a market sell at
  the open if the open is already below T (a gap through the stop), else at T, minus slippage
- a stock locked at its lower circuit (high == low, down by the band) has no buyers: sells do not fill;
  locked at the upper circuit: buys do not fill. A triggered stop stays triggered and tries again next session
- trailing stop: the trigger trails the highest high seen; the bar is first checked against the OLD trigger,
  then the high updates it (pessimistic order of events inside a day)
- at most participation_pct of the day's volume fills; the rest stays open
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "config" / "paper_fees.toml"
TICK = 5  # paise


def load_config(path: Path | None = None) -> dict:
    return tomllib.loads((path or CONFIG).read_text(encoding="utf-8"))


def _p(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def fees(side: str, value_paise: int, cfg: dict) -> dict[str, int]:
    f = {k: Decimal(str(v)) for k, v in cfg["fees"].items()}
    v = Decimal(value_paise)
    brokerage = min(_p(v * f["brokerage_pct"] / 100), _p(f["brokerage_max_rupees"] * 100))
    stt = _p(v * (f["stt_pct_buy"] if side == "buy" else f["stt_pct_sell"]) / 100)
    exchange = _p(v * f["exchange_txn_pct"] / 100)
    sebi = _p(v / 1_000_000_000 * f["sebi_fee_per_crore_rupees"] * 100)  # 1 crore rupees = 1e9 paise
    stamp = _p(v * f["stamp_duty_pct_buy"] / 100) if side == "buy" else 0
    gst = _p(Decimal(brokerage + exchange + sebi) * f["gst_pct"] / 100)
    out = {"brokerage": brokerage, "stt": stt, "exchange": exchange, "sebi": sebi, "stamp": stamp, "gst": gst}
    out["total"] = sum(out.values())
    return out


def to_paise(rupees: Decimal) -> int:
    return _p(Decimal(rupees) * 100)


def tick_up(paise: Decimal | int) -> int:
    return int((Decimal(paise) / TICK).to_integral_value(rounding=ROUND_CEILING)) * TICK


def tick_down(paise: Decimal | int) -> int:
    return int((Decimal(paise) / TICK).to_integral_value(rounding=ROUND_FLOOR)) * TICK


def on_tick(paise: int) -> bool:
    return paise % TICK == 0


@dataclass
class Bar:
    date: str
    open: int
    high: int
    low: int
    close: int
    volume: int
    prev_close: int | None = None
    band_pct: Decimal | None = None

    def locked(self, direction: str) -> bool:
        """Locked at a circuit: no range at all and moved by (almost) the whole band."""
        if self.band_pct is None or self.prev_close is None or self.high != self.low:
            return False
        move = (Decimal(self.close) - self.prev_close) / self.prev_close * 100
        edge = self.band_pct - Decimal("0.1")
        return move <= -edge if direction == "lower" else move >= edge


@dataclass
class OrderView:
    side: str  # buy / sell
    type: str  # market / limit / stop / stop_limit / trailing
    remaining: int
    limit: int | None = None
    trigger: int | None = None
    trail_pct: Decimal | None = None
    trail_ref: int | None = None  # highest high (sell) seen since placement
    triggered: bool = False


@dataclass
class Outcome:
    fill_qty: int = 0
    price: int | None = None
    triggered_now: bool = False
    trail_ref: int | None = None
    note: str = ""


def trailing_trigger(o: OrderView) -> int | None:
    if o.trail_ref is None or o.trail_pct is None:
        return None
    return tick_down(Decimal(o.trail_ref) * (1 - o.trail_pct / 100))


def match(o: OrderView, b: Bar, slippage_bps: int, participation_pct: Decimal) -> Outcome:
    out = Outcome(trail_ref=o.trail_ref)
    slip = Decimal(slippage_bps) / 10_000
    sell = o.side == "sell"
    triggered_today = False
    trigger = trailing_trigger(o) if o.type == "trailing" else o.trigger

    if o.type in ("stop", "stop_limit", "trailing") and not o.triggered:
        hit = (b.low <= trigger) if sell else (b.high >= trigger)
        if o.type == "trailing":  # update AFTER checking: pessimistic within-day order
            out.trail_ref = max(o.trail_ref or b.high, b.high) if sell else out.trail_ref
        if not hit:
            out.note = f"not triggered (trigger ₹{trigger / 100:.2f})"
            return out
        out.triggered_now = triggered_today = True

    if sell and b.locked("lower"):
        out.note = "no buyers: locked at the lower circuit" + (" (stop triggered, still unfilled)" if
                                                                o.type != "limit" and o.type != "market" else "")
        return out
    if not sell and b.locked("upper"):
        out.note = "no sellers: locked at the upper circuit"
        return out

    acts_as_limit = o.type == "limit" or o.type == "stop_limit"
    if acts_as_limit:
        L = o.limit
        if sell:
            if b.open >= L:
                price = b.open
            elif b.high > L:
                price = L
            else:
                out.note = "limit only touched or not reached - queue position unknown, no fill" if b.high == L \
                    else "limit not reached"
                return out
            price = tick_down(price)
        else:
            if b.open <= L:
                price = b.open
            elif b.low < L:
                price = L
            else:
                out.note = "limit only touched or not reached - queue position unknown, no fill" if b.low == L \
                    else "limit not reached"
                return out
            price = tick_up(price)
    else:
        ref = b.open
        if triggered_today and trigger is not None:  # gap through the stop -> the (worse) open, else the trigger
            ref = min(b.open, trigger) if sell else max(b.open, trigger)
        price = tick_down(Decimal(ref) * (1 - slip)) if sell else tick_up(Decimal(ref) * (1 + slip))
        if triggered_today and sell and b.open < trigger:
            out.note = "gapped below the stop: filled at the open, worse than the trigger"

    cap = int(Decimal(b.volume) * participation_pct / 100)
    qty = min(o.remaining, cap)
    if qty <= 0:
        out.note = "volume too thin for any fill"
        return out
    out.fill_qty, out.price = qty, price
    if qty < o.remaining:
        out.note = (out.note + "; " if out.note else "") + f"partial: volume cap {cap}"
    return out
