"""Agent 02 tests: blueprint acceptance test, Milestone 1 gate cases, map rules, no future information."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

import pytest

from tests.conftest import ROOT, utc
from zavix.agents.india_impact import cli
from zavix.agents.india_impact.analyse import analyse, pct_change
from zavix.agents.india_impact.models import DriverSignal, Scenario, load_map
from zavix.agents.india_impact.report import render_markdown, to_agent_result
from zavix.core.timeutil import IST

FIX = ROOT / "fixtures" / "india_impact"


@pytest.fixture(scope="module")
def tmap():
    return load_map()


def run(name, tmap, as_of=None):
    return analyse(cli.load_scenario(FIX / f"{name}.json"), tmap, as_of)


def directions(report):
    return {e.sector: e.direction.value for n in report.analysed for e in n.effects}


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_crude_surge_distinguishes_producers_processors_and_consumers(tmap):
    """A crude surge distinguishes producers, processors and consumers. Do not assume every oil company benefits."""
    d = directions(run("crude_shock", tmap))
    assert d["upstream_oil_gas"] == "tailwind"      # producer
    assert d["refining"] == "mixed"                 # processor: margins depend on cracks
    assert d["oil_marketing"] == "headwind"         # processor with held retail prices
    for consumer in ("aviation", "paints", "tyres", "logistics"):
        assert d[consumer] == "headwind"
    oil_companies = {d[s] for s in ("upstream_oil_gas", "refining", "oil_marketing")}
    assert oil_companies != {"tailwind"} and len(oil_companies) == 3


def test_crude_fall_reverses_one_sided_effects_but_keeps_mixed_ones(tmap):
    d = directions(run("crude_fall", tmap))
    assert d["upstream_oil_gas"] == "headwind" and d["oil_marketing"] == "tailwind"
    assert d["refining"] == "mixed" and d["city_gas"] == "unclear"


# ---------------------------------------------------------------- Milestone 1 gate cases

def test_fed_hold_without_consensus_marks_surprise_unknown_and_claims_no_reaction(tmap):
    """Blueprint example: no timestamped consensus -> surprise unknown; no yield/FX data -> no market reaction claimed."""
    r = run("fed_hold", tmap)
    assert set(directions(r).values()) == {"unclear"}
    text = " ".join(r.gaps)
    assert "surprise is unknown" in text
    assert "US 10-year Treasury yield" in text and "USD/INR" in text


def test_surprise_label_without_consensus_evidence_is_ignored(tmap):
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z", checked_drivers=[],
                 signals=[DriverSignal(signal_id="x", driver="us_policy_rate", observed_at="2026-12-18T00:00:00Z",
                                       source_type="official", evidence_ids=["E1"], description="d",
                                       decision="hike", surprise="hawkish")])
    r = analyse(s, tmap)
    assert set(directions(r).values()) == {"unclear"}
    assert any("without a timestamped consensus" in g for g in r.gaps)


def test_hawkish_surprise_with_consensus_evidence_is_traced(tmap):
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z", checked_drivers=[],
                 signals=[DriverSignal(signal_id="x", driver="rbi_policy_rate", observed_at="2026-12-18T00:00:00Z",
                                       source_type="official", evidence_ids=["E1"], description="d",
                                       decision="hike", surprise="hawkish", consensus_evidence_id="POLL-1")])
    d = directions(analyse(s, tmap))
    assert d["nbfc"] == "headwind" and d["banks"] == "mixed"


def test_in_line_decision_gives_no_sector_notes(tmap):
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z", checked_drivers=[],
                 signals=[DriverSignal(signal_id="x", driver="rbi_policy_rate", observed_at="2026-12-18T00:00:00Z",
                                       source_type="official", evidence_ids=["E1"], description="d",
                                       decision="hold", surprise="in_line", consensus_evidence_id="POLL-1")])
    r = analyse(s, tmap)
    assert r.notes[0].status == "in_line" and r.analysed == []


def test_false_rumour_is_withheld(tmap):
    r = run("false_rumour", tmap)
    assert r.notes[0].status == "withheld_unconfirmed"
    assert to_agent_result(r).inferred_effects == []
    assert "official confirmation" in " ".join(r.gaps)


def test_revision_uses_the_corrected_value_once_known(tmap):
    r = run("revision", tmap)  # default as-of is after the correction
    n = r.notes[0]
    assert n.signal.version == 2 and n.replaced_versions == [1]
    assert n.status == "below_threshold" and n.change_pct == Decimal("3.00")
    assert "Revised:** version 2 replaces version(s) 1" in render_markdown(r)


def test_revision_before_correction_shows_only_the_first_value(tmap):
    """No future information: at 06:30 IST (01:00 UTC) the correction did not exist yet."""
    r = run("revision", tmap, datetime(2026, 12, 18, 6, 30, tzinfo=IST))
    n = r.notes[0]
    assert n.signal.version == 1 and n.replaced_versions == [] and n.status == "analysed"


def test_signals_observed_after_as_of_are_invisible(tmap):
    r = run("crude_shock", tmap, utc(2026, 12, 18, 0, 0))  # signal arrives 00:30 UTC
    assert r.notes == []


def test_quiet_day_has_no_alert_and_no_gaps(tmap):
    r = run("quiet_day", tmap)
    assert r.notes == [] and r.gaps == []
    assert to_agent_result(r).summary == "No material driver changes; no alert."
    assert "No material driver changes" in render_markdown(r)


def test_unchecked_drivers_are_reported_as_gaps_not_as_quiet(tmap):
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z",
                 checked_drivers=["crude_oil"], signals=[])
    gaps = analyse(s, tmap).gaps
    assert len(gaps) == 3 and all("not checked" in g for g in gaps)


def test_unknown_driver_and_invalid_values_are_not_analysed(tmap):
    sig = dict(observed_at="2026-12-18T00:00:00Z", source_type="market_data", evidence_ids=["E"], description="d")
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z", checked_drivers=[],
                 signals=[DriverSignal(signal_id="a", driver="copper", **sig),
                          DriverSignal(signal_id="b", driver="crude_oil", previous_value=Decimal("0"),
                                       current_value=Decimal("80"), **sig)])
    r = analyse(s, tmap)
    assert [n.status for n in r.notes] == ["unknown_driver", "invalid"]
    assert to_agent_result(r).status == "partial"


# ---------------------------------------------------------------- calculations and output rules

@pytest.mark.parametrize("prev, cur, expected", [
    ("78.00", "87.36", "12.00"), ("87.36", "78.00", "-10.71"), ("78.00", "80.34", "3.00"), ("100", "100", "0.00"),
])
def test_percentage_change_is_exact_decimal(prev, cur, expected):
    assert pct_change(Decimal(prev), Decimal(cur)) == Decimal(expected)


def test_threshold_boundary_counts_as_material(tmap):
    s = Scenario(mode="FIXTURE", description="t", default_as_of="2026-12-18T01:30:00Z", checked_drivers=[],
                 signals=[DriverSignal(signal_id="x", driver="crude_oil", observed_at="2026-12-18T00:00:00Z",
                                       source_type="market_data", evidence_ids=["E"], description="d",
                                       previous_value=Decimal("80"), current_value=Decimal("84"))])
    assert analyse(s, tmap).notes[0].status == "analysed"  # exactly 5.00%


def test_every_rule_has_conditions_checks_and_competing_explanations(tmap):
    for name, d in tmap.drivers.items():
        assert d.competing_explanations, name
        for e in d.effects:
            assert e.conditions and e.confirm_with, (name, e.sector)


def test_rule_map_contains_no_numbers_presented_as_confidence(tmap):
    text = (ROOT / "config" / "india_impact_map.toml").read_text(encoding="utf-8")
    body = "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))
    assert not re.search(r"\d+\s*%", body)
    assert not re.search(r"(?i)probab|confiden|likel(y|ihood)", body)


def test_output_never_contains_predictions_or_holdings(tmap):
    for name in cli.DEMO_SCENARIOS:
        result = to_agent_result(run(name, tmap))
        assert result.predictions == []
        md = render_markdown(run(name, tmap))
        assert "target price" not in md.lower() and "buy" not in md.lower().split()


def test_cli_demo_and_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPORTS", tmp_path)
    assert cli.main(["demo"]) == 0
    assert len(list(tmp_path.glob("impact_*.md"))) == len(cli.DEMO_SCENARIOS)
    capsys.readouterr()
    assert cli.main(["analyse", str(FIX / "crude_shock.json"), "--format", "json"]) == 0
    out = capsys.readouterr().out
    assert '"predictions": []' in out and "Hypothesis (rule map" in out
