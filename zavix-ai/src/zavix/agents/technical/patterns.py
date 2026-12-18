"""A small, documented candlestick pattern library.

Each pattern has a written definition, a lookback, and positive and negative
examples in the tests. The report shows where a pattern appears and how often
it appeared in the visible history. It never says what happens next: no
pattern here has been shown to be profitable, and frequency is not usefulness.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Callable

from .series import AdjBar


def _body(b: AdjBar) -> Decimal:
    return abs(b.close - b.open)


def _range(b: AdjBar) -> Decimal:
    return b.high - b.low


def _upper(b: AdjBar) -> Decimal:
    return b.high - max(b.open, b.close)


def _lower(b: AdjBar) -> Decimal:
    return min(b.open, b.close) - b.low


def doji(bars: list[AdjBar]) -> bool:
    b = bars[-1]
    return _range(b) > 0 and _body(b) <= _range(b) / 10


def hammer(bars: list[AdjBar]) -> bool:
    b = bars[-1]
    return _body(b) > 0 and _lower(b) >= 2 * _body(b) and _upper(b) <= _body(b) / 2


def shooting_star(bars: list[AdjBar]) -> bool:
    b = bars[-1]
    return _body(b) > 0 and _upper(b) >= 2 * _body(b) and _lower(b) <= _body(b) / 2


def bullish_engulfing(bars: list[AdjBar]) -> bool:
    p, c = bars[-2], bars[-1]
    return p.close < p.open and c.close > c.open and c.open <= p.close and c.close >= p.open and _body(c) > _body(p)


def bearish_engulfing(bars: list[AdjBar]) -> bool:
    p, c = bars[-2], bars[-1]
    return p.close > p.open and c.close < c.open and c.open >= p.close and c.close <= p.open and _body(c) > _body(p)


@dataclass(frozen=True)
class Pattern:
    name: str
    bars_needed: int
    definition: str
    test: Callable[[list[AdjBar]], bool]


LIBRARY = [
    Pattern("doji", 1, "body is at most 10% of the day's range", doji),
    Pattern("hammer", 1, "lower shadow at least 2x the body, upper shadow at most half the body", hammer),
    Pattern("shooting star", 1, "upper shadow at least 2x the body, lower shadow at most half the body", shooting_star),
    Pattern("bullish engulfing", 2, "a down day followed by an up day whose body covers the previous body",
            bullish_engulfing),
    Pattern("bearish engulfing", 2, "an up day followed by a down day whose body covers the previous body",
            bearish_engulfing),
]


def scan(bars: list[AdjBar]) -> tuple[list[str], dict[str, int]]:
    """Patterns on the last bar, and how many times each appeared in the whole visible history."""
    today = [p.name for p in LIBRARY if len(bars) >= p.bars_needed and p.test(bars)]
    counts = {p.name: sum(p.test(bars[:i + 1]) for i in range(p.bars_needed - 1, len(bars))) for p in LIBRARY}
    return today, counts
