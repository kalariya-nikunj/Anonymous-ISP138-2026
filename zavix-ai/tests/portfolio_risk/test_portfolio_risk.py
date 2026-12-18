"""Agent 03 tests: acceptance test, valuation rules, concentration, Agent 02 join, scenarios, safe import."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from tests.conftest import ROOT
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.india_impact.analyse import analyse as analyse_impact
from zavix.agents.india_impact.models import load_map
from zavix.agents.portfolio_risk import cli
from zavix.agents.portfolio_risk.analyse import UNKNOWN, analyse
from zavix.agents.portfolio_risk.inputs import PriceFile, load_prices, load_profiles
from zavix.agents.portfolio_risk.report import render_markdown, to_agent_result
from zavix.core.timeutil import IST
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect, import_file

AS_OF = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
SAMPLE = ROOT / "fixtures" / "portfolio" / "sample_portfolio.json"


@pytest.fixture
def db(tmp_path):
    conn = connect(tmp_path / "p.db")
    import_file(conn, portfolio_cli.load_file(SAMPLE), origin="test")
    yield conn
    conn.close()


@pytest.fixture
def balanced():
    return load_profiles()["balanced"]


def prices_with(changes: dict[str, str] | None = None, drop: set[str] | None = None) -> PriceFile:
    data = json.loads(PRICES.read_text(encoding="utf-8"))
    data["prices"] = [p for p in data["prices"] if p["instrument_id"] not in (drop or set())]
    for p in data["prices"]:
        if changes and p["instrument_id"] in changes:
            p["price"] = changes[p["instrument_id"]]
    return PriceFile(**data)


def crude_impact():
    return analyse_impact(impact_cli.load_scenario(impact_cli.FIXTURES / "crude_shock.json"), load_map(), AS_OF)


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_watched_stock_has_no_weight_in_portfolio_pnl(db, balanced):
    """A watched stock has no weight in portfolio P&L."""
    base = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    moved = analyse(db, "MANUAL-1", prices_with({"ZX-FUELRETAIL": "999.00"}), balanced, AS_OF)
    assert {w.instrument_id for w in base.watchlist} >= {"ZX-FUELRETAIL", "ZX-ITSERV"}
    for r in (base, moved):
        assert "ZX-FUELRETAIL" not in {v.holding.instrument_id for v in r.holdings}
    assert (base.total_value_paise, base.pnl_paise, base.sector_weights) == \
           (moved.total_value_paise, moved.pnl_paise, moved.sector_weights)
    assert sum(v.weight_pct for v in base.holdings) == Decimal("100.00")


def test_acceptance_unknown_exposure_stays_unknown(db, balanced):
    """Unknown exposure stays unknown: never matched to a sector note, reported in its own bucket."""
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF, impact=crude_impact())
    assert UNKNOWN in r.sector_weights
    matched = {n for m in r.impact for n, _ in m.held}
    assert "Zavix Example Holdings Ltd (FICTIONAL)" not in matched
    assert "Zavix Example Holdings Ltd (FICTIONAL)" in r.unmatched_unknown
    assert any("sector unknown" in g for g in r.gaps)


# ---------------------------------------------------------------- valuation

def test_values_and_pnl_are_exact(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    v = {x.holding.instrument_id: x for x in r.holdings}
    assert v["ZX-UPSTREAM"].value_paise == 1675000 and v["ZX-UPSTREAM"].pnl_paise == 126840
    assert v["ZX-INDEXFUND"].value_paise == 519884  # 152.347 x 34.1250 = 5198.8414 -> 5198.84
    assert r.total_value_paise == 9393884 and r.pnl_paise == 68924 and r.pnl_count == 3


def test_incomplete_cost_basis_gives_unknown_pnl_not_zero(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    paints = next(v for v in r.holdings if v.holding.instrument_id == "ZX-PAINTS")
    assert paints.value_paise == 5775000 and paints.pnl_paise is None


def test_missing_price_is_unknown_not_zero_and_totals_say_so(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(drop={"ZX-PAINTS"}), balanced, AS_OF)
    paints = next(v for v in r.holdings if v.holding.instrument_id == "ZX-PAINTS")
    assert paints.value_paise is None and paints.weight_pct is None
    assert r.priced == 3 and r.total_value_paise == 3618884
    assert r.gaps[0].startswith("Only 3 of 4 holdings have prices")


def test_prices_after_the_report_date_are_ignored(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    up = next(v for v in r.holdings if v.holding.instrument_id == "ZX-UPSTREAM")
    assert up.price.price == Decimal("335.00")  # the 19 Dec price is in the future


def test_stale_prices_are_flagged(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    hold = next(v for v in r.holdings if v.holding.instrument_id == "ZX-HOLDCO")
    assert hold.stale and any("STALE" in g for g in r.gaps)


def test_price_files_cannot_claim_to_be_live():
    with pytest.raises(ValidationError):
        PriceFile(mode="LIVE", description="x", prices=[])


def test_paper_book_with_no_positions_is_empty_not_an_error(db, balanced):
    r = analyse(db, "PAPER-1", prices_with(), balanced, AS_OF)
    assert r.holdings == [] and r.total_value_paise == 0 and r.sector_weights == {}


# ---------------------------------------------------------------- concentration

def test_concentration_limits_follow_the_profile(db):
    profiles = load_profiles()
    balanced = analyse(db, "MANUAL-1", prices_with(), profiles["balanced"], AS_OF)
    aggressive = analyse(db, "MANUAL-1", prices_with(), profiles["aggressive"], AS_OF)
    assert len(balanced.breaches) == 3  # single holding, paints sector, unknown share
    assert any("Paints" in b and "61.48%" in b for b in aggressive.breaches)  # still above 35% / 50%
    assert not any("Unknown" in b for b in aggressive.breaches)  # 20.69% is within 30%


def test_unknown_sector_has_its_own_limit(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF)
    assert r.sector_weights[UNKNOWN] == Decimal("20.69")
    assert any(b.startswith("Unknown-sector holdings are 20.69%") for b in r.breaches)


# ---------------------------------------------------------------- Agent 02 join

def test_crude_notes_match_holdings_and_watched_items_separately(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF, impact=crude_impact())
    by_sector = {m.sector: m for m in r.impact}
    assert by_sector["upstream_oil_gas"].direction == "tailwind"
    assert by_sector["upstream_oil_gas"].held == [("Zavix Example Upstream Ltd (FICTIONAL)", Decimal("17.83"))]
    assert by_sector["upstream_oil_gas"].watched == []  # held, so not repeated as "watched only"
    assert by_sector["oil_marketing"].held == [] and by_sector["oil_marketing"].watched == \
        ["Zavix Example Fuel Retail Ltd (FICTIONAL)"]
    assert by_sector["paints"].direction == "headwind"
    assert "refining" not in by_sector  # no holding or watched item there


def test_withheld_rumour_produces_no_matches(db, balanced):
    rumour = analyse_impact(impact_cli.load_scenario(impact_cli.FIXTURES / "false_rumour.json"), load_map(), AS_OF)
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF, impact=rumour)
    assert r.impact == [] and r.unmatched_unknown == []


# ---------------------------------------------------------------- sell vs hold

def test_sell_vs_hold_is_plain_arithmetic_on_user_assumptions(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF,
                assumptions=[Decimal("-15"), Decimal("0"), Decimal("15")])
    up = next(s for s in r.scenarios if s.name.startswith("Zavix Example Upstream"))
    assert up.sell_now_paise == 1675000
    assert up.outcomes == {"-15%": 1423750, "+0%": 1675000, "+15%": 1926250}
    md = render_markdown(r)
    assert "YOUR assumptions" in md and "not forecasts" in md
    assert to_agent_result(r).predictions == []


def test_unpriced_holdings_get_no_scenario(db, balanced):
    r = analyse(db, "MANUAL-1", prices_with(drop={"ZX-PAINTS"}), balanced, AS_OF, assumptions=[Decimal("10")])
    assert not any("Paints" in s.name for s in r.scenarios)


# ---------------------------------------------------------------- report and CLI

def test_report_is_labelled_private_and_synthetic(db, balanced):
    md = render_markdown(analyse(db, "MANUAL-1", prices_with(), balanced, AS_OF, impact=crude_impact()))
    assert "PRIVATE" in md and "SYNTHETIC prices" in md and "No forecasts" in md
    assert "Could not be checked (sector unknown)" in md


def test_cli_demo_runs_on_its_own_demo_database(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(portfolio_cli, "DEFAULT_DB", tmp_path / "demo.db")
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    assert cli.main(["demo"]) == 0
    assert (tmp_path / "reports" / "risk_demo.md").exists()
    assert "₹93,938.84" in capsys.readouterr().out


def test_cli_rejects_impossible_assumptions():
    with pytest.raises(SystemExit):
        cli.main(["report", "--book", "X", "--prices", str(PRICES), "--assume", "-100"])


# ---------------------------------------------------------------- safe import of real holdings

def test_import_previews_without_writing_and_writes_only_with_yes(tmp_path, capsys):
    template = ROOT / "docs" / "templates" / "my_holdings_template.json"
    real = tmp_path / "real.db"
    assert portfolio_cli.main(["--db", str(real), "import", str(template)]) == 0
    assert "Nothing written" in capsys.readouterr().out and not real.exists()
    assert portfolio_cli.main(["--db", str(real), "import", str(template), "--yes"]) == 0
    assert connect(real).execute("SELECT COUNT(*) FROM lots").fetchone()[0] == 1
    assert portfolio_cli.main(["--db", str(real), "import", str(template), "--yes"]) == 1  # duplicate refused
    assert "nothing written" in capsys.readouterr().out


def test_synthetic_files_cannot_be_imported_as_real_records(tmp_path, capsys):
    assert portfolio_cli.main(["--db", str(tmp_path / "real.db"), "import", str(SAMPLE), "--yes"]) == 1
    assert "Only MANUAL files" in capsys.readouterr().out


def test_import_defaults_to_the_real_database_not_the_demo(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(portfolio_cli, "REAL_DB", tmp_path / "real.db")
    monkeypatch.setattr(portfolio_cli, "cmd_import", lambda a: seen.setdefault("db", a.db) and 0)
    portfolio_cli.main(["import", "whatever.json"])
    assert seen["db"] == tmp_path / "real.db"
