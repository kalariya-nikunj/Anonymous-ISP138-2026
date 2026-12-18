"""Shared helpers: money and clocks."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from tests.conftest import utc
from zavix.core.clock import FixedClock, ReplayClock
from zavix.core.money import format_inr, to_paise


@pytest.mark.parametrize("text, paise", [
    ("1234.50", 123450), ("0.01", 1), ("₹1,23,456.78", 12345678), (Decimal("10"), 1000), (7, 700), ("-5.25", -525),
])
def test_to_paise_is_exact(text, paise):
    assert to_paise(text) == paise


def test_to_paise_refuses_floats_and_fractions_of_a_paisa():
    with pytest.raises(TypeError):
        to_paise(0.1)
    with pytest.raises(ValueError):
        to_paise("1.005")
    with pytest.raises(ValueError):
        to_paise("abc")


@pytest.mark.parametrize("paise, text", [
    (0, "₹0.00"), (5, "₹0.05"), (99999, "₹999.99"), (100000, "₹1,000.00"), (12345678, "₹1,23,456.78"),
    (100000000, "₹10,00,000.00"), (123456789012, "₹1,23,45,67,890.12"), (-150, "-₹1.50"),
])
def test_indian_number_formatting(paise, text):
    assert format_inr(paise) == text


def test_money_round_trip_has_no_float_error():
    assert to_paise("0.10") + to_paise("0.20") == to_paise("0.30")


def test_replay_clock_only_moves_forward_and_stops_at_its_end():
    start, end = utc(2026, 12, 18, 3, 45), utc(2026, 12, 18, 10, 0)
    c = ReplayClock(start, end)
    assert c.mode == "REPLAY" and c.now() == start
    c.advance(timedelta(minutes=15))
    assert c.now() == utc(2026, 12, 18, 4, 0)
    with pytest.raises(ValueError):
        c.advance_to(start)  # no going back
    with pytest.raises(ValueError):
        c.advance(timedelta(0))
    with pytest.raises(ValueError):
        c.advance_to(end + timedelta(seconds=1))  # no peeking past the end
    c.advance(timedelta(days=1))  # a big step stops exactly at the end
    assert c.now() == end and c.finished


def test_clocks_reject_times_without_a_zone():
    with pytest.raises(ValueError):
        FixedClock(datetime(2026, 12, 18, 7, 0))
    with pytest.raises(ValueError):
        ReplayClock(datetime(2026, 12, 18), datetime(2026, 12, 19))
