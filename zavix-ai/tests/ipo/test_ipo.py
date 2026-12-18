"""Agent 07 tests: blueprint acceptance test, status, proceeds, valuation, flags, scenarios, quarantine."""

from __future__ import annotations

import inspect
import json
from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from zavix.agents.ipo import analyse as analyse_module
from zavix.agents.ipo import cli
from zavix.agents.ipo.analyse import analyse_all, analyse_issue, listing_scenarios, status_on
from zavix.agents.ipo.models import IpoFile, OfferDocument, load_file, load_settings
from zavix.agents.ipo.report import render_markdown, to_agent_result
from zavix.core.timeutil import IST

NOON = datetime(2026, 12, 18, 12, 0, tzinfo=IST)
BEFORE_ADDENDUM = datetime(2026, 12, 5, 12, 0, tzinfo=IST)
ASSUME = [Decimal(-10), Decimal(0), Decimal(10)]


@pytest.fixture(scope="module")
def data():
    return load_file(cli.FIXTURE)


@pytest.fixture(scope="module")
def s():
    return load_settings()


def raw():
    return json.loads(cli.FIXTURE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_corrected_offer_document_replaces_old_terms(data, s):
    """A corrected offer document replaces old terms."""
    before = analyse_issue(data, "ZX-IPO-ALPHA", BEFORE_ADDENDUM, s, ASSUME)
    after = analyse_issue(data, "ZX-IPO-ALPHA", NOON, s, ASSUME)
    assert (before.doc.version, before.doc.price_band_high, before.doc.lot_size) == (1, Decimal("320"), 46)
    assert (after.doc.version, after.doc.price_band_high, after.doc.lot_size) == (2, Decimal("305"), 49)
    assert after.replaced_versions == [1]
    assert "price band high ₹: 320 → 305" in after.changes and "lot size: 46 → 49" in after.changes
    # every figure uses the corrected terms
    assert after.min_application_paise == 1494500 and after.mcap_crore == Decimal("3050.00")
    assert after.pe == Decimal("38.13") and before.pe == Decimal("40.00")
    assert after.scenarios[0] == ("-10%", 27450, -149450)


def test_acceptance_grey_market_quotes_never_drive_anything(data, s):
    """Unverified grey market quotes never drive an action: changing them changes no figure."""
    wild = raw()
    for g in wild["grey_market"]:
        g["premium_rupees"] = "-999"
    wild["grey_market"].append({"issue_id": "ZX-IPO-GAMMA", "observed_at": "2026-11-21T00:00:00Z",
                                "premium_rupees": "5000", "source": "rumour"})
    base = analyse_all(data, NOON, s, ASSUME)
    changed = analyse_all(IpoFile(**wild), NOON, s, ASSUME)
    for a, b in zip(base, changed):
        assert (a.status, a.flags, a.scenarios, a.pe, a.min_application_paise) == \
            (b.status, b.flags, b.scenarios, b.pe, b.min_application_paise)
    md = render_markdown(changed, NOON, "SYNTHETIC")
    assert "999" not in md and "5000" not in md and "not shown and not used" in md


def test_quarantine_is_structural():
    """No analysis code reads a premium; scenarios cannot even accept one."""
    source = inspect.getsource(analyse_module)
    assert source.count("premium_rupees") == 0
    assert list(inspect.signature(listing_scenarios).parameters) == ["issue_price", "lot_size", "assumptions"]


def test_grey_market_count_is_reported_but_not_as_a_fact(data, s):
    result = to_agent_result(analyse_all(data, NOON, s), NOON, "SYNTHETIC")
    assert not any("grey" in f.lower() for f in result.facts)
    assert any("deliberately not used" in m for m in result.missing_information)


# ---------------------------------------------------------------- status from dates (no random states)

@pytest.mark.parametrize("day, expected", [
    ("2026-12-15", "upcoming"), ("2026-12-16", "open"), ("2026-12-18", "open"), ("2026-12-21", "closed"),
    ("2026-12-23", "listed"),
])
def test_status_follows_the_dates(data, day, expected):
    doc = next(d for d in data.documents if d.issue_id == "ZX-IPO-ALPHA" and d.version == 2)
    assert status_on(doc, datetime.fromisoformat(day + "T12:00:00+05:30")) == expected


def test_report_groups_issues_like_the_sketch_tabs(data, s):
    md = render_markdown(analyse_all(data, NOON, s), NOON, "SYNTHETIC")
    assert md.index("## Open now (1)") < md.index("## Upcoming (1)") < md.index("## Listed (1)")


def test_documents_filed_later_are_invisible(data, s):
    assert {v.doc.issue_id for v in analyse_all(data, datetime(2026, 12, 1, 12, 0, tzinfo=IST), s)} == \
        {"ZX-IPO-GAMMA"}  # Alpha's RHP is filed at 15:30 IST that day
    views = analyse_all(data, datetime(2026, 12, 2, 12, 0, tzinfo=IST), s)
    assert {v.doc.issue_id for v in views} == {"ZX-IPO-ALPHA", "ZX-IPO-GAMMA"}  # Beta's RHP comes on 12 Dec


# ---------------------------------------------------------------- proceeds, valuation, flags

def test_offer_for_sale_share_is_flagged(data, s):
    alpha = analyse_issue(data, "ZX-IPO-ALPHA", NOON, s)
    gamma = analyse_issue(data, "ZX-IPO-GAMMA", NOON, s)
    assert alpha.ofs_share_pct == Decimal("60.00") and gamma.ofs_share_pct == Decimal("90.00")
    assert all(any("offer-for-sale" in f for f in v.flags) for v in (alpha, gamma))


def test_sme_issue_flags(data, s):
    beta = analyse_issue(data, "ZX-IPO-BETA", NOON, s)
    text = " ".join(beta.flags)
    assert "Stated uses add up to ₹38 crore, not the fresh issue of ₹40 crore" in text
    assert "Loss-making" in text and "48.5%" in text and "SME issue" in text
    assert beta.pe is None and "loss" in beta.pe_note
    assert beta.min_application_paise == 12600000  # ₹1,26,000


def test_expensive_issue_vs_peers_is_flagged(s):
    d = raw()
    d["documents"][3]["peers"] = [{"name": "p", "pe": "10"}, {"name": "q", "pe": "12"}]  # Gamma P/E 25.33 vs 11
    gamma = analyse_issue(IpoFile(**d), "ZX-IPO-GAMMA", NOON, s)
    assert any("peer median 11.00" in f for f in gamma.flags)


def test_latest_subscription_known_at_the_time_is_used(data, s):
    alpha = analyse_issue(data, "ZX-IPO-ALPHA", NOON, s)
    assert alpha.subscription.times_subscribed["total"] == Decimal("2.05")  # final figures arrive at 17:00 IST
    assert alpha.subscription_age_hours == Decimal("19.00")


def test_stale_subscription_while_open_is_a_gap(data, s):
    late = datetime(2026, 12, 18, 16, 59, tzinfo=IST)
    d = raw()
    d["subscriptions"] = [x for x in d["subscriptions"] if not x["taken_at"].startswith("2026-12-17")]
    alpha = analyse_issue(IpoFile(**d), "ZX-IPO-ALPHA", late, s)
    assert any("hours old" in g for g in alpha.gaps)


def test_no_scenarios_after_listing(data, s):
    gamma = analyse_issue(data, "ZX-IPO-GAMMA", NOON, s, ASSUME)
    assert gamma.status == "listed" and gamma.scenarios == []


@pytest.mark.parametrize("change", [
    {"price_band_low": "330"},                      # band upside down
    {"close_date": "2026-12-01"},                   # closes before it opens
    {"reservation": {"qib": "50", "retail": "40"}},  # does not add to 100
])
def test_impossible_documents_are_rejected(change):
    doc = raw()["documents"][1] | change
    with pytest.raises(ValidationError):
        OfferDocument(**doc)


# ---------------------------------------------------------------- output

def test_contract_and_cli(tmp_path, monkeypatch, capsys, data, s):
    result = to_agent_result(analyse_all(data, NOON, s), NOON, "SYNTHETIC")
    assert result.predictions == [] and result.inferred_effects == []
    monkeypatch.setattr(cli, "REPORTS", tmp_path)
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "Corrected terms" in out and "investor.sebi.gov.in" in out and "YOUR assumption" in out
