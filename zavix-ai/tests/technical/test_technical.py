"""Agent 06 tests: blueprint acceptance test, cleaning, indicators by hand, patterns, fixture reproducibility."""

from __future__ import annotations

import importlib.util
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from tests.conftest import ROOT
from zavix.agents.technical import cli
from zavix.agents.technical import indicators as ind
from zavix.agents.technical.analyse import analyse_instrument
from zavix.agents.technical.models import Bar, BarsFile, CorporateAction, TechInstrument, load_file, load_settings
from zavix.agents.technical.patterns import LIBRARY
from zavix.agents.technical.report import render_markdown, to_agent_result
from zavix.agents.technical.series import AdjBar, build_series
from zavix.core.timeutil import IST

MIDDAY = datetime(2026, 12, 18, 12, 0, tzinfo=IST)
D = Decimal


@pytest.fixture(scope="module")
def data():
    return load_file(cli.FIXTURE)


@pytest.fixture(scope="module")
def s():
    return load_settings()


def view(data, s, iid, as_of=MIDDAY):
    return analyse_instrument(data, next(i for i in data.instruments if i.instrument_id == iid), as_of, s)


def bar(o, h, l, c, d=date(2026, 1, 1), v=100):
    b = Bar(instrument_id="X", session_date=d, open=D(o), high=D(h), low=D(l), close=D(c), volume=v,
            received_at="2026-01-01T12:00:00Z")
    return AdjBar(d, b, D(1), b.open, b.high, b.low, b.close, D(v))


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_recorded_split_is_not_a_collapse(data, s):
    """Distinguish a split from a collapse (part 1: the split)."""
    v = view(data, s, "ZX-SPLITCO")
    gap = v.series.gaps[0]
    assert gap.kind == "corporate_action" and gap.raw_change_pct < -75 and abs(gap.adjusted_change_pct) < 5
    assert "not a collapse" in gap.note and v.series.unexplained_gaps == []
    assert v.high_52w < D("160")  # adjusted: no pre-split ₹700+ prices leak into the range


def test_acceptance_unrecorded_crash_is_not_treated_as_a_split(data, s):
    """Distinguish a split from a collapse (part 2: the collapse)."""
    v = view(data, s, "ZX-TROUBLED")
    gap = v.series.gaps[0]
    assert gap.kind == "unexplained" and gap.raw_change_pct < -75
    assert all(b.factor == 1 for b in v.series.bars)  # nothing was silently adjusted
    assert any("may be misleading" in g for g in v.gaps)


def test_acceptance_split_sized_drop_without_a_record_is_flagged_not_adjusted(data, s):
    v = view(data, s, "ZX-MISSINGCA")
    gap = v.series.gaps[0]
    assert gap.kind == "looks_like_split_unrecorded" and gap.raw_change_pct == D("-50.00")
    assert "NOT adjusted" in gap.note and all(b.factor == 1 for b in v.series.bars)


def test_acceptance_incomplete_bars_are_ignored(data, s):
    """Ignore incomplete bars."""
    v = view(data, s, "ZX-PAINTS")
    assert [b.session_date for b in v.series.ignored_incomplete] == [date(2026, 12, 18)]
    assert v.last_date == date(2026, 12, 17)
    assert all(b.raw.complete for b in v.series.bars)


def test_split_announced_after_as_of_is_not_applied(data, s):
    early = datetime(2026, 9, 1, tzinfo=IST)  # before the announcement and the ex-date
    v = view(data, s, "ZX-SPLITCO", early)
    assert v.series.actions_applied == [] and v.series.gaps == []


# ---------------------------------------------------------------- cleaning

def test_bad_bar_rejected_and_corrected_bar_uses_later_version(data, s):
    v = view(data, s, "ZX-UPSTREAM")
    assert [(b.session_date, why) for b, why in v.series.rejected] == \
        [(date(2026, 6, 10), "high is below open, close or low")]
    assert v.series.corrected == [date(2026, 7, 1)]
    used = next(b for b in v.series.bars if b.session_date == date(2026, 7, 1))
    assert used.raw.received_at == "2026-07-02T04:00:00Z"


def test_bars_received_after_as_of_are_invisible(data, s):
    v = view(data, s, "ZX-PAINTS", datetime(2026, 12, 17, 12, 0, tzinfo=IST))  # 17 Dec bar arrives at 16:00 IST
    assert v.last_date == date(2026, 12, 16)


def test_upper_circuit_and_unusual_volume(data, s):
    v = view(data, s, "ZX-UPSTREAM")
    assert "Closed at the upper circuit (10% band)" in v.flags
    assert v.volume_ratio >= D("3") and any(f.startswith("Unusual volume") for f in v.flags)


def test_adjustment_divides_prices_and_multiplies_volume(s):
    bars = [Bar(instrument_id="X", session_date=date(2026, 1, d), open=D(o), high=D(o), low=D(o), close=D(o),
                volume=100, received_at="2026-01-10T00:00:00Z") for d, o in ((5, "500"), (6, "100"))]
    act = CorporateAction(instrument_id="X", kind="bonus", ex_date=date(2026, 1, 6), shares_before=1,
                          shares_after=5, announced_at="2026-01-01T00:00:00Z", source="t")
    f = BarsFile(mode="SYNTHETIC", description="t", instruments=[], bars=bars, actions=[act])
    ser = build_series(f, "X", datetime(2026, 1, 11, tzinfo=IST), s)  # after the bars were received
    assert (ser.bars[0].close, ser.bars[0].volume, ser.bars[0].raw.close) == (D("100"), D("500"), D("500"))
    assert ser.gaps[0].kind == "corporate_action" and ser.gaps[0].adjusted_change_pct == D("0.00")


def test_actions_must_increase_shares():
    with pytest.raises(ValueError):
        CorporateAction(instrument_id="X", kind="split", ex_date=date(2026, 1, 1), shares_before=5, shares_after=1,
                        announced_at="2026-01-01T00:00:00Z", source="t")


# ---------------------------------------------------------------- indicators, checked by hand

def test_sma_and_short_history():
    assert ind.sma([D(1), D(2), D(3), D(4)], 2) == D("3.50")
    assert ind.sma([D(1)], 2) is None


def test_rsi_by_hand():
    closes = [D(x) for x in (10, 11, 10, 12)]  # changes +1, -1, +2: avg gain 1, avg loss 1/3
    assert ind.rsi(closes, 3) == D("75.00")    # 100 - 100 / (1 + 3)
    assert ind.rsi([D(1), D(2), D(3)], 2) == D("100.00")


def test_atr_by_hand():
    bars = [bar(10, 11, 9, 10), bar(10, 12, 10, 11), bar(11, 11, 8, 9)]  # TRs: max(2,2,0)=2, max(3,0,3)=3
    assert ind.atr(bars, 2) == D("2.50")


def test_volatility_by_hand():
    closes = [D(100), D(110), D(99)]  # returns +10%, -10%: sample sd = 0.141421..., x sqrt(252)
    assert ind.volatility_pct(closes, 2) == D("224.50")
    assert ind.volatility_pct([D(1), D(1), D(1)], 2) == D("0.00")


def test_trend_state_wording():
    assert ind.trend_state(D(3), D(2), D(1)).startswith("uptrend")
    assert ind.trend_state(D(1), D(2), D(3)).startswith("downtrend")
    assert ind.trend_state(D(2), D(3), D(1)).startswith("mixed")
    assert ind.trend_state(D(2), None, None).startswith("unknown")


def test_pivots_and_levels():
    highs = [10, 11, 15, 11, 10, 9, 10, 11, 10]
    bars = [bar(h - 1, h, h - 2, h - 1, date(2026, 1, 1) + timedelta(days=i)) for i, h in enumerate(highs)]
    hi, lo = ind.pivots(bars, 2)
    assert hi == [D(15)] and lo == [D(7)]
    support, resistance = ind.levels(bars, 2, 100, D(12))
    assert support == [D("7.00")] and resistance == [D("15.00")]


# ---------------------------------------------------------------- patterns: positive and negative examples

EXAMPLES = {
    "doji": ([bar(100, 105, 95, 100.5)], [bar(100, 105, 95, 104)]),
    "hammer": ([bar(100, 101.5, 90, 101)], [bar(100, 110, 90, 101)]),
    "shooting star": ([bar(100, 110, 99.5, 99)], [bar(100, 101, 90, 99)]),
    "bullish engulfing": ([bar(105, 106, 99, 100), bar(99, 107, 98, 106)],
                          [bar(105, 106, 99, 100), bar(101, 104, 100, 103)]),
    "bearish engulfing": ([bar(100, 106, 99, 105), bar(106, 107, 98, 99)],
                          [bar(100, 106, 99, 105), bar(104, 105, 101, 102)]),
}


@pytest.mark.parametrize("pattern", LIBRARY, ids=lambda p: p.name)
def test_each_pattern_has_a_positive_and_a_negative_example(pattern):
    positive, negative = EXAMPLES[pattern.name]
    assert pattern.test(positive) is True
    assert pattern.test(negative) is False


# ---------------------------------------------------------------- fundamentals comparison and output

def test_fundamentals_comparison_is_side_by_side_not_a_forecast(data):
    views = cli.build(data, MIDDAY, ROOT / "fixtures" / "company_fund" / "fundamentals.json")
    paints = next(v for v in views if v.instrument.instrument_id == "ZX-PAINTS")
    assert "look weaker" in paints.fundamental_comparison and "point the same way" in paints.fundamental_comparison
    assert "Neither is a forecast" in paints.fundamental_comparison
    splitco = next(v for v in views if v.instrument.instrument_id == "ZX-SPLITCO")
    assert splitco.fundamental_comparison.startswith("No fundamental data")


def test_report_and_contract(data, s):
    views = [view(data, s, i.instrument_id) for i in data.instruments]
    md = render_markdown(views, MIDDAY, data.mode)
    assert "SYNTHETIC price history" in md and "not how well they worked" in md and "Pattern definitions" in md
    result = to_agent_result(views, MIDDAY, data.mode)
    assert result.predictions == [] and result.inferred_effects == [] and result.status == "partial"


def test_fixture_is_exactly_what_the_generator_produces(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("gen", ROOT / "scripts" / "make_technical_fixture.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    monkeypatch.setattr(gen, "OUT", tmp_path / "bars.json")
    gen.main()
    assert (tmp_path / "bars.json").read_bytes() == cli.FIXTURE.read_bytes()


def test_cli_demo(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPORTS", tmp_path)
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "not a collapse" in out and "NOT adjusted" in out and "incomplete" in out
