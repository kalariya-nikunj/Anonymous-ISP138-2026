"""Agent 05 tests: blueprint acceptance test, results arithmetic, restatements, valuation, peers, funds."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from tests.conftest import ROOT
from zavix.agents.company_fund import cli
from zavix.agents.company_fund.company import analyse_company, bps, growth_pct, margin_pct
from zavix.agents.company_fund.fund import UNKNOWN, analyse_fund, fund_overlap
from zavix.agents.company_fund.models import FundamentalsFile, Shareholding, load_file, load_thresholds
from zavix.agents.company_fund.report import render_markdown, to_agent_result
from zavix.agents.portfolio_risk.inputs import load_prices
from zavix.core.timeutil import IST

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
BEFORE_NEW_FACTSHEET = datetime(2026, 12, 5, 7, 0, tzinfo=IST)


@pytest.fixture(scope="module")
def data():
    return load_file(cli.FIXTURE)


@pytest.fixture(scope="module")
def t():
    return load_thresholds()


def company(data, iid):
    return next(c for c in data.companies if c.instrument_id == iid)


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_stale_factsheet_cannot_establish_current_exposure(data, t):
    """A stale fund factsheet cannot establish current exposure."""
    v = analyse_fund(data, "ZX-INDEXFUND", BEFORE_NEW_FACTSHEET, t)  # only the August factsheet is known
    assert v.factsheet.portfolio_as_of.isoformat() == "2026-08-31" and v.age_days == 96
    assert v.fresh is False and v.current_sectors is None
    assert v.historical_sectors is not None  # kept, but only as labelled history
    assert any("STALE" in g and "current exposure unknown" in g for g in v.gaps)
    md = render_markdown(cli.build(data, BEFORE_NEW_FACTSHEET))
    assert "Current exposure: unknown" in md and "NOT current" in md


def test_stale_factsheet_gives_no_overlap_and_no_direct_holding_matches(data, t):
    direct = {"ZZZAVX000033": "Paints"}
    stale = analyse_fund(data, "ZX-FLEXIFUND", MORNING, t, direct)
    fresh = analyse_fund(data, "ZX-INDEXFUND", MORNING, t, direct)
    assert stale.overlap_with_direct == [] and fund_overlap(fresh, stale) is None


def test_fresh_factsheet_gives_look_through_and_overlap(data, t):
    v = analyse_fund(data, "ZX-INDEXFUND", MORNING, t, {"ZZZAVX000033": "Paints", "ZZZAVX000017": "Upstream"})
    assert v.fresh and v.complete and v.age_days == 18
    assert v.current_sectors["banks"] == Decimal("30.00") and v.current_sectors[UNKNOWN] == Decimal("17.00")
    assert sum(v.current_sectors.values()) == Decimal("100.00")
    assert v.overlap_with_direct == [("Paints", Decimal("8.50")), ("Upstream", Decimal("6.00"))]


def test_factsheet_published_after_as_of_is_invisible(data, t):
    v = analyse_fund(data, "ZX-INDEXFUND", datetime(2026, 9, 1, tzinfo=IST), t)
    assert v.factsheet is None and "no factsheet known" in v.gaps[0]


def test_partial_disclosure_is_flagged(data, t):
    v = analyse_fund(data, "ZX-FLEXIFUND", datetime(2026, 7, 15, tzinfo=IST), t)  # fresh then, but 66% disclosed
    assert v.fresh and not v.complete
    assert any("discloses 66.00%" in g for g in v.gaps)


def test_mandate_breach_is_reported(data, t):
    raw = json.loads(cli.FIXTURE.read_text(encoding="utf-8"))
    raw["factsheets"][1]["mandate"]["max_single_stock_pct"] = "25"
    v = analyse_fund(FundamentalsFile(**raw), "ZX-INDEXFUND", MORNING, t)
    assert v.mandate_issues == ["Zavix Example Bank Ltd (FICTIONAL) is 30.00%, above the stated maximum 25%"]


def test_fund_overlap_arithmetic(data, t):
    raw = json.loads(cli.FIXTURE.read_text(encoding="utf-8"))
    twin = dict(raw["factsheets"][1], fund_id="ZX-TWIN", fund_name="Twin")
    twin["holdings"] = [{"name": "Bank", "isin": "ZZZAVX000090", "sector": "banks", "weight_pct": "50.00"},
                        {"name": "Paints", "isin": "ZZZAVX000033", "sector": "paints", "weight_pct": "48.50"}]
    raw["factsheets"].append(twin)
    d = FundamentalsFile(**raw)
    a, b = analyse_fund(d, "ZX-INDEXFUND", MORNING, t), analyse_fund(d, "ZX-TWIN", MORNING, t)
    assert fund_overlap(a, b) == Decimal("38.50")  # min(30, 50) + min(8.5, 48.5)


# ---------------------------------------------------------------- company results

def test_paints_results_arithmetic(data, t):
    v = analyse_company(data, company(data, "ZX-PAINTS"), MORNING, t, Decimal("2310.00"), "test")
    assert (v.revenue_yoy, v.profit_yoy, v.ebitda_margin, v.margin_change_bps) == \
        (Decimal("10.00"), Decimal("-21.33"), Decimal("16.00"), -400)
    assert v.peer_median_margin == Decimal("18.75") and v.peer_count == 2
    assert v.ttm_eps == Decimal("53.70") and v.pe == Decimal("43.02")
    assert any("Net profit -21.33%" in f for f in v.flags) and any("-400 bps" in f for f in v.flags)
    assert not any("Revenue" in f for f in v.flags)  # +10% is below the 15% threshold


def test_restatement_replaces_figures_and_is_reported(data, t):
    before = analyse_company(data, company(data, "ZX-PAINTS"), datetime(2026, 11, 15, tzinfo=IST), t, Decimal("2310"))
    after = analyse_company(data, company(data, "ZX-PAINTS"), MORNING, t, Decimal("2310"))
    assert before.ttm_eps == Decimal("54.50") and before.restated == []  # restatement not yet filed
    assert after.ttm_eps == Decimal("53.70")
    assert after.restated == ["quarter ending 2026-06-30 restated on 2026-11-20: net_profit 140 → 132, eps 14.00 → 13.20"]


def test_results_filed_after_as_of_are_invisible(data, t):
    v = analyse_company(data, company(data, "ZX-ITSERV"), MORNING, t)
    assert v.latest.period_end.isoformat() == "2026-09-30"  # the Dec quarter is filed in Jan 2027


def test_valuation_needs_four_quarters_and_a_price(data, t):
    up = analyse_company(data, company(data, "ZX-UPSTREAM"), MORNING, t, Decimal("335"))
    it = analyse_company(data, company(data, "ZX-ITSERV"), MORNING, t, None)
    assert up.pe is None and "only 3 consecutive" in up.pe_note
    assert it.pe is None and it.ttm_eps == Decimal("29.10") and it.pe_note == "P/E unknown: no price"


def test_negative_trailing_eps_gives_no_pe(data, t):
    raw = json.loads(cli.FIXTURE.read_text(encoding="utf-8"))
    for r in raw["results"]:
        if r["instrument_id"] == "ZX-ITSERV":
            r["eps"] = "-1.00"
    v = analyse_company(FundamentalsFile(**raw), company(data, "ZX-ITSERV"), MORNING, t, Decimal("100"))
    assert v.pe is None and "not meaningful" in v.pe_note


def test_loss_to_profit_swing_is_flagged_and_growth_from_a_loss_is_not_computed(data, t):
    v = analyse_company(data, company(data, "ZX-UPSTREAM"), MORNING, t)
    assert "Returned to profit after a loss quarter" in v.flags
    assert growth_pct(Decimal("45"), Decimal("-12")) is None


def test_too_few_peers_means_no_comparison(data, t):
    v = analyse_company(data, company(data, "ZX-ITSERV"), MORNING, t)
    assert v.peer_median_margin is None and any("too few" in g for g in v.gaps)


def test_shareholding_changes_are_flagged(data, t):
    v = analyse_company(data, company(data, "ZX-PAINTS"), MORNING, t)
    assert "Promoter stake -2.10 percentage points (52.40% → 50.30%)" in v.flags
    assert "Pledged promoter shares up 3.50 pp to 3.50% of total shares" in v.flags
    it = analyse_company(data, company(data, "ZX-ITSERV"), MORNING, t)
    assert not any("Promoter" in f or "Pledged" in f for f in it.flags)


@pytest.mark.parametrize("bad", [
    dict(promoter_pct="50", pledged_pct="0", fii_pct="20", dii_pct="20", public_pct="20"),  # adds to 110
    dict(promoter_pct="10", pledged_pct="20", fii_pct="30", dii_pct="30", public_pct="30"),  # pledge > promoter
])
def test_impossible_shareholding_is_rejected(bad):
    with pytest.raises(ValidationError):
        Shareholding(instrument_id="x", quarter_end="2026-09-30", filed_at="2026-10-01T00:00:00Z", source="t", **bad)


def test_helpers_are_exact():
    assert margin_pct(Decimal("211.2"), Decimal("1320")) == Decimal("16.00")
    assert bps(Decimal("16.00"), Decimal("20.00")) == -400
    assert growth_pct(Decimal("1320"), Decimal("1200")) == Decimal("10.00")
    assert margin_pct(Decimal("1"), Decimal("0")) is None


# ---------------------------------------------------------------- output

def test_contract_has_no_predictions_or_inferences(data):
    r = cli.build(data, MORNING, load_prices(ROOT / "fixtures/portfolio/sample_prices.json"))
    result = to_agent_result(r)
    assert result.predictions == [] and result.inferred_effects == []
    assert "RES:ZX-PAINTS:2026-09-30:2026-11-07" in result.evidence_ids
    assert result.status == "partial"


def test_cli_demo(tmp_path, monkeypatch, capsys):
    from zavix.portfolio import cli as portfolio_cli
    monkeypatch.setattr(portfolio_cli, "DEFAULT_DB", tmp_path / "p.db")
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "r")
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "43.02" in out and "you also hold it directly" in out and "STALE" in out
