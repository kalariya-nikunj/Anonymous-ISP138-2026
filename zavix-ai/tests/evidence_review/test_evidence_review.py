"""Agent 04 tests: blueprint acceptance test, each review rule, adapters for Agents 01-02, regressions."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests.conftest import MANIFEST
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.digest import build_digest
from zavix.agents.evidence_review import cli
from zavix.agents.evidence_review.adapters import claims_from_digest, claims_from_impact, evidence_from_scenario
from zavix.agents.evidence_review.models import Claim, Evidence, Verdict
from zavix.agents.evidence_review.registry import EvidenceRegistry
from zavix.agents.evidence_review.report import render_markdown, to_agent_result
from zavix.agents.evidence_review.review import numbers_in, review_all
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.india_impact.analyse import analyse as analyse_impact
from zavix.agents.india_impact.models import load_map
from zavix.core.timeutil import IST

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)


@pytest.fixture
def events(conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    return conn


@pytest.fixture
def bundle_reviews(events, registry):
    bundle = cli.load_bundle(cli.BUNDLE)
    reg = EvidenceRegistry(bundle.evidence, events_db=events, sources=registry)
    reviews, contradictions = review_all(bundle.claims, reg)
    return {r.claim.claim_id: r for r in reviews}, contradictions


def codes(review):
    return {f.code for f in review.findings}


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_rejects_fabricated_citation_future_filing_and_unsupported_confidence(bundle_reviews):
    """Reject a fabricated citation, a future filing and an unsupported confidence percentage."""
    r, _ = bundle_reviews
    assert r["B02"].verdict == Verdict.REJECT and "citation_not_found" in codes(r["B02"])
    assert r["B03"].verdict == Verdict.REJECT and "future_information" in codes(r["B03"])
    assert r["B04"].verdict == Verdict.REJECT and "future_dated_evidence" in codes(r["B04"])
    assert r["B05"].verdict == Verdict.REJECT and "unsupported_confidence" in codes(r["B05"])
    assert r["B15"].verdict == Verdict.REJECT and "unsupported_confidence" in codes(r["B15"])


# ---------------------------------------------------------------- each rule

def test_well_supported_facts_are_released(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B01"].verdict == Verdict.RELEASE  # "12 members" is in the corrected statement
    assert r["B06"].verdict == Verdict.RELEASE  # 12.00% is the real change from 78.00 to 87.36


def test_wrong_arithmetic_is_caught(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B07"].verdict == Verdict.WITHHOLD and "unsupported_number" in codes(r["B07"])


def test_citing_a_superseded_version_is_qualified(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B08"].verdict == Verdict.QUALIFY and "superseded_version" in codes(r["B08"])


def test_wire_copies_count_as_one_source_and_media_only_is_qualified(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B09"].verdict == Verdict.QUALIFY and "media_only" in codes(r["B09"])
    assert r["B09"].independent_sources == 1  # two outlets, one wire story


def test_predictions_and_uncited_claims_are_withheld(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B10"].verdict == Verdict.WITHHOLD and "unevaluated_prediction" in codes(r["B10"])
    assert r["B11"].verdict == Verdict.WITHHOLD and "no_citation" in codes(r["B11"])


def test_agreement_between_agents_is_not_evidence(bundle_reviews):
    r, _ = bundle_reviews
    assert r["B12"].verdict == Verdict.WITHHOLD and "agent_output_only" in codes(r["B12"])
    assert r["B12"].independent_sources == 0


def test_contradicting_claims_are_both_qualified(bundle_reviews):
    r, contradictions = bundle_reviews
    for cid in ("B13", "B14"):
        assert r[cid].verdict == Verdict.QUALIFY and "contradiction" in codes(r[cid])
    assert contradictions == ["crude_oil|paints: claims B13, B14 disagree (headwind vs tailwind)"]


def test_inferred_effects_are_never_plainly_released(bundle_reviews):
    r, _ = bundle_reviews
    for review in r.values():
        if review.claim.kind == "inferred_effect":
            assert review.verdict >= Verdict.QUALIFY


@pytest.mark.parametrize("text, expected", [
    ("Crude rose 12.00% over 5 trading days (78.00 → 87.36)", ["12.00%", "5", "78.00", "87.36"]),
    ("published at 18 Dec 2026, 00:30 IST", []),
    ("EV-000003/v2 and FIXTURE-PRICE-0001 in 2026", []),
    ("Value ₹2,050.00 on 2026-12-17", ["₹2,050.00"]),
])
def test_dates_times_and_ids_are_not_treated_as_amounts(text, expected):
    assert numbers_in(text) == expected


def test_confidence_check_does_not_flag_ordinary_percentages(events, registry):
    reg = EvidenceRegistry([Evidence(evidence_id="P", source_kind="official", observed_at="2026-12-18T00:00:00Z",
                                     text="ECB wage tracker at 2.7% in 2027", root="P")], sources=registry)
    c = Claim(claim_id="c", produced_by="t", kind="fact", text="ECB wage tracker at 2.7% in 2027",
              evidence_ids=["P"], as_of="2026-12-18T01:00:00Z")
    assert review_all([c], reg)[0][0].verdict == Verdict.RELEASE


# ---------------------------------------------------------------- adapters: real agent outputs

def test_agent01_digest_claims_are_released(events, registry):
    d = build_digest(events, registry, MORNING)
    reg = EvidenceRegistry(events_db=events, sources=registry)
    reviews, _ = review_all(claims_from_digest(d), reg)
    assert reviews and all(r.verdict == Verdict.RELEASE for r in reviews)


def test_agent02_crude_report_fact_released_and_effects_qualified(registry):
    s = impact_cli.load_scenario(impact_cli.FIXTURES / "crude_shock.json")
    reg = EvidenceRegistry(evidence_from_scenario(s), sources=registry)
    reviews, contradictions = review_all(claims_from_impact(analyse_impact(s, load_map())), reg)
    facts = [r for r in reviews if r.claim.kind == "fact"]
    effects = [r for r in reviews if r.claim.kind == "inferred_effect"]
    assert [r.verdict for r in facts] == [Verdict.RELEASE]
    assert len(effects) == 9 and {r.verdict for r in effects} == {Verdict.QUALIFY}
    assert contradictions == []


def test_agent02_rumour_is_qualified_as_media_only(registry):
    s = impact_cli.load_scenario(impact_cli.FIXTURES / "false_rumour.json")
    reg = EvidenceRegistry(evidence_from_scenario(s), sources=registry)
    reviews, _ = review_all(claims_from_impact(analyse_impact(s, load_map())), reg)
    assert len(reviews) == 1 and "media_only" in codes(reviews[0])


def test_regression_another_agents_description_cannot_replace_real_evidence(events, registry):
    """Bug found in the first demo: Agent 02's description of EV-000003/v2 overwrote the real release."""
    fake = Evidence(evidence_id="EV-000003/v2", source_kind="official", observed_at="2026-12-17T19:05:00Z",
                    text="a summary that does not mention any vote count", root="x")
    reg = EvidenceRegistry([fake], events_db=events, sources=registry)
    c = Claim(claim_id="c", produced_by="t", kind="fact", text="12 members voted for the action",
              evidence_ids=["EV-000003/v2"], as_of="2026-12-18T01:30:00Z")
    assert review_all([c], reg)[0][0].verdict == Verdict.RELEASE


def test_ev_ids_without_the_events_database_are_not_found(registry):
    c = Claim(claim_id="c", produced_by="t", kind="fact", text="x", evidence_ids=["EV-000003/v2"],
              as_of="2026-12-18T01:30:00Z")
    assert review_all([c], EvidenceRegistry(sources=registry))[0][0].verdict == Verdict.REJECT


# ---------------------------------------------------------------- output

def test_agent_result_shows_only_released_and_qualified_claims(bundle_reviews):
    r, contradictions = bundle_reviews
    result = to_agent_result(list(r.values()), contradictions, MORNING, {"FIXTURE"})
    shown = " ".join(result.facts + result.inferred_effects)
    assert "emergency meeting" not in shown and "80% probability" not in shown
    assert "[qualified:" in shown and result.predictions == []
    assert any(m.startswith("B02 reject") for m in result.missing_information)


def test_cli_demo_writes_a_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPORTS", tmp_path)
    assert cli.main(["demo", "--events-db", str(tmp_path / "ev.db")]) == 0
    md = (tmp_path / "review_demo.md").read_text(encoding="utf-8")
    assert "Adversarial fixture bundle" in md and "❌ reject" in md
    assert render_markdown([], [], MORNING, "empty", set()).startswith("# Zavix AI · Evidence review")
