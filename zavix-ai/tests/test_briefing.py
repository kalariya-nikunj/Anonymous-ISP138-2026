"""Milestone 3: the integrated morning briefing (Agents 01 -> 02 -> 03 -> 04)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tests.conftest import MANIFEST, ROOT
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.digest import build_digest
from zavix.agents.evidence_review.models import Verdict
from zavix.agents.india_impact import cli as impact_cli
from zavix.briefing import cli
from zavix.briefing.extract import signals_from_digest
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.briefing.render import render
from zavix.core.timeutil import IST
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
CRUDE = impact_cli.FIXTURES / "crude_shock.json"


@pytest.fixture
def events_db(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    return tmp_path / "test.db"  # the conftest `conn` lives at this path


@pytest.fixture
def portfolio_db(tmp_path):
    path = tmp_path / "portfolio.db"
    import_file(connect_portfolio(path), portfolio_cli.load_file(ROOT / "fixtures/portfolio/sample_portfolio.json"),
                origin="test")
    return path


def full(events_db, portfolio_db, signals=(CRUDE,), as_of=MORNING):
    return run(BriefingInputs(as_of=as_of, events_db=events_db, signal_files=list(signals),
                              portfolio_db=portfolio_db, book="MANUAL-1", prices=PRICES))


# ---------------------------------------------------------------- Agent 01 -> 02 extraction

def test_fed_hold_is_read_from_the_fomc_statement(conn, registry, events_db):
    ex = signals_from_digest(conn, build_digest(conn, registry, MORNING))
    assert [(s.driver, s.decision, s.surprise, s.evidence_ids) for s in ex.signals] == \
        [("us_policy_rate", "hold", "unknown", ["EV-000003/v2"])]
    assert "us_policy_rate" in ex.checked_drivers and "rbi_policy_rate" in ex.checked_drivers


def test_rbi_repo_auction_is_not_mistaken_for_a_rate_decision(conn, registry, events_db):
    ex = signals_from_digest(conn, build_digest(conn, registry, MORNING))
    assert not any(s.driver == "rbi_policy_rate" for s in ex.signals)


def test_ambiguous_decision_text_gives_a_gap_not_a_guess(conn, registry, events_db):
    conn.execute("UPDATE event_versions SET summary = summary || ' Some members wanted to raise the target range.' "
                 "WHERE event_id = 3")
    ex = signals_from_digest(conn, build_digest(conn, registry, MORNING))
    assert not any(s.driver == "us_policy_rate" for s in ex.signals)
    assert any("could not be read reliably" in g for g in ex.gaps)


# ---------------------------------------------------------------- the whole pipeline

def test_briefing_answers_the_four_blueprint_questions(events_db, portfolio_db):
    md = render(full(events_db, portfolio_db))
    for section in ("## 1. What changed overnight", "## 3. Why it may matter to your holdings",
                    "## 5. What is uncertain", "## 6. Where to verify"):
        assert section in md
    assert "FOMC statement (corrected)" in md and "rose 12.00%" in md
    assert "Paint makers | ▼ headwind | Zavix Example Paints Ltd (FICTIONAL) (61.48%)" in md
    assert "IT services exporters | ? unclear | - | Zavix Example IT Services Ltd (FICTIONAL)" in md


def test_briefing_is_reproducible(events_db, portfolio_db):
    a, b = full(events_db, portfolio_db), full(events_db, portfolio_db)
    assert render(a) == render(b) and a.run_record == b.run_record


def test_run_record_has_versions_input_hashes_and_counts(events_db, portfolio_db):
    rec = full(events_db, portfolio_db).run_record
    assert rec["as_of_utc"] == "2026-12-18T01:30:00Z" and rec["rule_map_version"]
    core = ("01-global-event-intelligence", "02-india-impact", "03-portfolio-risk", "04-evidence-review")
    assert all(rec["agents"][a] for a in core)
    assert rec["agents"]["05-company-fund"] is None  # not supplied in this run, and recorded as not run
    assert {f["path"] for f in rec["inputs"]["files"]} == {str(CRUDE), str(PRICES)}
    assert all(len(f["sha256"]) == 64 for f in rec["inputs"]["files"])
    assert rec["counts"]["auto_signals"] == 1 and rec["counts"]["claims_withhold"] == 0


def test_review_gate_blocks_effects_of_a_rejected_driver_claim(events_db, portfolio_db, tmp_path):
    """A signal citing a release that does not exist is rejected, and none of its effects reach Agent 03."""
    bad = {"mode": "FIXTURE", "description": "bad", "default_as_of": "2026-12-18T01:30:00Z",
           "checked_drivers": ["rbi_policy_rate"],
           "signals": [{"signal_id": "BAD-1", "driver": "rbi_policy_rate", "observed_at": "2026-12-18T00:00:00Z",
                        "source_type": "official", "evidence_ids": ["EV-999999/v1"], "description": "made up",
                        "decision": "hike", "surprise": "hawkish", "consensus_evidence_id": "POLL-X"}]}
    path = tmp_path / "bad_signals.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    b = full(events_db, portfolio_db, signals=[path])
    assert b.verdict("A02:BAD-1/v1:fact") == Verdict.REJECT
    assert not any(m.driver.startswith("RBI") for m in b.risk.impact)  # nothing reached Agent 03
    md = render(b)
    main, held = md.split("## 7. Held back by the reviewer")
    assert "RBI repo rate decision: hike" not in main and "**reject**" in held


def test_hand_entered_signals_are_qualified_as_self_reported(events_db, portfolio_db, tmp_path):
    manual = json.loads(CRUDE.read_text(encoding="utf-8"))
    manual["mode"] = "MANUAL"
    path = tmp_path / "manual_signals.json"
    path.write_text(json.dumps(manual), encoding="utf-8")
    b = full(events_db, portfolio_db, signals=[path])
    review = b.reviews["A02:FX-CRUDE-1/v1:fact"]
    assert review.verdict == Verdict.QUALIFY and "self_reported" in {f.code for f in review.findings}


def test_no_future_information_in_an_earlier_briefing(events_db, portfolio_db):
    early = datetime(2026, 12, 18, 0, 0, tzinfo=IST)  # before any Fed batch arrived
    b = full(events_db, portfolio_db, signals=[], as_of=early)
    assert b.extraction.signals == [] and "FOMC" not in render(b)


def test_without_a_portfolio_the_briefing_still_works(events_db):
    b = run(BriefingInputs(as_of=MORNING, events_db=events_db, signal_files=[CRUDE]))
    md = render(b)
    assert b.risk is None and "No portfolio supplied" in md and "PRIVATE" not in md


def test_watched_stocks_still_carry_no_weight_in_the_briefing(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    held = {v.holding.instrument_id for v in b.risk.holdings}
    assert "ZX-FUELRETAIL" not in held and "ZX-ITSERV" not in held


def test_missing_events_database_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="collect events first"):
        run(BriefingInputs(as_of=MORNING, events_db=tmp_path / "nope.db"))


def test_portfolio_options_must_come_together(events_db, portfolio_db):
    with pytest.raises(ValueError):
        run(BriefingInputs(as_of=MORNING, events_db=events_db, portfolio_db=portfolio_db))


def test_cli_demo_writes_report_and_run_record(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DEMO_EVENTS_DB", tmp_path / "ev.db")
    monkeypatch.setattr(portfolio_cli, "DEFAULT_DB", tmp_path / "p.db")
    assert cli.main(["--out-dir", str(tmp_path / "out"), "demo"]) == 0
    assert (tmp_path / "out" / "briefing_2026-12-18_0700_IST.md").exists()
    assert json.loads((tmp_path / "out" / "briefing_2026-12-18_0700_IST.run.json").read_text())["counts"]


def test_regression_demo_briefing_can_rebuild_while_the_website_holds_it_open(tmp_path, monkeypatch):
    """Found by scripts/e2e_check.py: the demo briefing deleted its events file, which Windows refuses while the
    running website has it open - so adding a holding on the demo site crashed its refresh."""
    from zavix.agents.event_intel.store import connect as connect_events
    monkeypatch.setattr(cli, "DEMO_EVENTS_DB", tmp_path / "ev.db")
    monkeypatch.setattr(portfolio_cli, "DEFAULT_DB", tmp_path / "p.db")
    first = cli.build_demo_briefing()
    held = connect_events(tmp_path / "ev.db")  # like the website
    try:
        second = cli.build_demo_briefing()
    finally:
        held.close()
    assert render(first) == render(second)
