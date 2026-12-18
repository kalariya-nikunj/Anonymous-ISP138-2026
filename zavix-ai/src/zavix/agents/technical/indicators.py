"""Indicators in exact Decimal arithmetic. Each formula is written out so it can be checked by hand.

SMA(n)      mean of the last n closes
Volatility  sample standard deviation of the last n daily simple returns, x sqrt(252), in %
ATR(n)      mean of the last n true ranges; TR = max(high-low, |high-prev close|, |low-prev close|)
RSI(n)      Cutler's RSI: 100 - 100/(1 + avg gain/avg loss) over the last n changes, simple averages
            (Wilder's smoothed RSI gives slightly different numbers; this choice is deliberate and fixed)
Pivots      a swing high is a high strictly above the highs of `w` bars on each side (lows mirror it)
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .series import AdjBar

PCT = Decimal("0.01")


def q(x: Decimal) -> Decimal:
    return x.quantize(PCT, rounding=ROUND_HALF_UP)


def sma(values: list[Decimal], n: int) -> Decimal | None:
    if len(values) < n:
        return None
    return q(sum(values[-n:], Decimal(0)) / n)


def volatility_pct(closes: list[Decimal], n: int) -> Decimal | None:
    if len(closes) < n + 1:
        return None
    rets = [(b - a) / a for a, b in zip(closes[-n - 1:-1], closes[-n:])]
    mean = sum(rets, Decimal(0)) / n
    var = sum(((r - mean) ** 2 for r in rets), Decimal(0)) / (n - 1)
    return q(var.sqrt() * Decimal(252).sqrt() * 100)


def atr(bars: list[AdjBar], n: int) -> Decimal | None:
    if len(bars) < n + 1:
        return None
    trs = [max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)) for p, c in zip(bars[-n - 1:-1], bars[-n:])]
    return q(sum(trs, Decimal(0)) / n)


def rsi(closes: list[Decimal], n: int) -> Decimal | None:
    if len(closes) < n + 1:
        return None
    diffs = [b - a for a, b in zip(closes[-n - 1:-1], closes[-n:])]
    gain = sum((d for d in diffs if d > 0), Decimal(0)) / n
    loss = sum((-d for d in diffs if d < 0), Decimal(0)) / n
    if loss == 0:
        return Decimal("100.00") if gain > 0 else Decimal("50.00")
    return q(100 - 100 / (1 + gain / loss))


def pivots(bars: list[AdjBar], w: int) -> tuple[list[Decimal], list[Decimal]]:
    highs, lows = [], []
    for i in range(w, len(bars) - w):
        around = bars[i - w:i] + bars[i + 1:i + w + 1]
        if all(bars[i].high > b.high for b in around):
            highs.append(bars[i].high)
        if all(bars[i].low < b.low for b in around):
            lows.append(bars[i].low)
    return highs, lows


def levels(bars: list[AdjBar], w: int, lookback: int, close: Decimal) -> tuple[list[Decimal], list[Decimal]]:
    """Up to three nearest swing levels above (resistance) and below (support) the last close."""
    highs, lows = pivots(bars[-lookback:], w)
    candidates = {q(x) for x in highs + lows}
    above = sorted(x for x in candidates if x > close)[:3]
    below = sorted((x for x in candidates if x < close), reverse=True)[:3]
    return below, above


def trend_state(close: Decimal, s50: Decimal | None, s200: Decimal | None) -> str:
    """Describes the current arrangement of price and averages. Says nothing about what comes next."""
    if s50 is None:
        return "unknown (fewer than 50 bars)"
    if s200 is None:
        return ("above its 50-day average" if close > s50 else "below its 50-day average") + " (no 200-day yet)"
    if close > s50 > s200:
        return "uptrend (close > 50-day > 200-day average)"
    if close < s50 < s200:
        return "downtrend (close < 50-day < 200-day average)"
    return "mixed (averages not lined up)"
