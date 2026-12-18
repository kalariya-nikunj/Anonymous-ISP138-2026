"""Agents 05-07 connected to the reviewer, the briefing, Agent 03's fund look-through and the assistant."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from decimal import Decimal

import pytest

from tests.assistant.test_assistant import AMOUNT, CITATION, DATE, PERCENT, translated_part
from tests.conftest import MANIFEST, ROOT
from zavix.agents.assistant import LANGUAGES
from zavix.agents.assistant.answer import build_answer
from zavix.agents.assistant.language import detect_intent
from zavix.agents.assistant.render import load_phrases, render
from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.evidence_review.models import Claim, Evidence, Verdict
from zavix.agents.evidence_review.registry import EvidenceRegistry
from zavix.agents.evidence_review.review import review_all
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.ipo import cli as ipo_cli
from zavix.agents.portfolio_risk.analyse import UNKNOWN
from zavix.agents.technical import cli as technical_cli
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.briefing.render import render as render_briefing
from zavix.core.timeutil import IST
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
SPECIALISTS = dict(fundamentals=fundamentals_cli.FIXTURE, bars=technical_cli.FIXTURE, ipos=ipo_cli.FIXTURE)


@pytest.fixture
def events_db(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    return tmp_path / "test.db"


@pytest.fixture
def portfolio_db(tmp_path):
    p = tmp_path / "portfolio.db"
    import_file(connect_portfolio(p), portfolio_cli.load_file(ROOT / "fixtures/portfolio/sample_portfolio.json"),
                origin="test")
    return p


def full(events_db, portfolio_db, **overrides):
    args = dict(as_of=MORNING, events_db=events_db, signal_files=[impact_cli.FIXTURES / "crude_shock.json"],
                portfolio_db=portfolio_db, book="MANUAL-1", prices=PRICES, **SPECIALISTS)
    args.update(overrides)
    return run(BriefingInputs(**args))


# ---------------------------------------------------------------- the reviewer sees every agent

def test_every_specialist_claim_is_reviewed_and_none_is_blocked(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    prefixes = {cid.split(":")[0] for cid in b.reviews}
    assert {"A01", "A02", "A05", "A05F", "A06", "A07"} <= prefixes
    blocked = [r.claim.text for r in b.reviews.values() if r.verdict >= Verdict.WITHHOLD]
    assert blocked == []


def test_raw_figures_are_released_and_computed_figures_are_qualified(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    assert b.verdict("A05:ZX-PAINTS:results") == Verdict.RELEASE  # growth and margin re-derived from the filings
    assert b.verdict("A07:ZX-IPO-ALPHA:terms") == Verdict.RELEASE
    assert b.verdict("A07:ZX-IPO-ALPHA:correction") == Verdict.RELEASE
    assert b.verdict("A06:ZX-PAINTS:summary") == Verdict.RELEASE  # close and range are actual bar values
    for cid in ("A05:ZX-PAINTS:valuation", "A07:ZX-IPO-ALPHA:valuation"):
        assert {f.code for f in b.reviews[cid].findings} == {"computed_not_rechecked"}


def test_grey_market_never_reaches_any_output(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    texts = [render_briefing(b)] + [render(build_answer(b, "summary"), lang, True) for lang in LANGUAGES]
    for t in texts:
        assert "messaging group" not in t and "social media" not in t and "premium" not in t.lower()
    assert "2 unverified grey-market quote(s) exist" in texts[0]
    assert not any("grey" in r.claim.text.lower() for r in b.reviews.values())


def test_chart_and_company_notes_are_limited_to_held_or_watched_stocks(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    charted = {cid.split(":")[1] for cid in b.reviews if cid.startswith("A06:")}
    assert charted == {"ZX-PAINTS", "ZX-UPSTREAM"}  # SPLITCO, TROUBLED and HALFCO are neither held nor watched
    companies = {cid.split(":")[1] for cid in b.reviews if cid.startswith("A05:")}
    assert "ZX-PEER-PAINT-A" not in companies


# ---------------------------------------------------------------- fund look-through into Agent 03

def test_fresh_factsheet_splits_the_fund_into_sectors(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    w = b.risk.sector_weights
    assert w["paints"] == Decimal("61.95")  # 61.48% direct + 8.50% of the fund
    assert w[UNKNOWN] < Decimal("20.69") and "banks" in w and "cash" in w
    assert abs(sum(w.values()) - 100) <= Decimal("0.05")  # each weight is rounded to 0.01%
    assert "Zavix Example Index Fund - Direct Growth (FICTIONAL)" not in b.risk.unmatched_unknown
    paints = next(m for m in b.risk.impact if m.sector == "paints")
    assert any("look-through: 8.50% of the fund" in name for name, _ in paints.held)
    assert b.run_record["fund_lookthrough"] == ["ZX-INDEXFUND"]


def test_stale_factsheet_keeps_the_fund_unknown_everywhere(events_db, portfolio_db, tmp_path):
    """Agent 05's acceptance test carried through the system: a stale factsheet establishes no current exposure."""
    data = json.loads(fundamentals_cli.FIXTURE.read_text(encoding="utf-8"))
    data["factsheets"] = [f for f in data["factsheets"] if f["portfolio_as_of"] != "2026-11-30"]  # only August left
    path = tmp_path / "stale.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    b = full(events_db, portfolio_db, fundamentals=path)
    assert b.run_record["fund_lookthrough"] == []
    assert b.risk.sector_weights[UNKNOWN] == Decimal("20.69")  # exactly as without Agent 05
    assert "Zavix Example Index Fund - Direct Growth (FICTIONAL)" in b.risk.unmatched_unknown
    for lang in LANGUAGES:
        text = render(build_answer(b, "company"), lang, detailed=True)
        stale = load_phrases()[lang]["item_fund_stale"].split("{")[0]
        assert "current exposure" not in text or lang != "en" or "unknown" in text
        assert text.count("2026-08-31") >= 1 and (stale == "" or stale in text)


# ---------------------------------------------------------------- reviewer rules for calculations

def _review(claim_text: str, evidence: list[Evidence], cite: list[str]):
    reg = EvidenceRegistry(evidence)
    return review_all([Claim(claim_id="c", produced_by="t", kind="fact", text=claim_text, evidence_ids=cite,
                             as_of="2026-12-18T01:30:00Z")], reg)[0][0]


def test_calculation_with_a_missing_input_is_rejected():
    calc = Evidence(evidence_id="CALC", source_kind="official", observed_at="2026-12-18T00:00:00Z", values=[D("43")],
                    root="CALC", derived=True, inputs=["DOES-NOT-EXIST"])
    r = _review("P/E 43", [calc], ["CALC"])
    assert r.verdict == Verdict.REJECT and "input of calculation" in r.findings[0].message


def test_calculation_with_a_future_input_is_rejected():
    inp = Evidence(evidence_id="IN", source_kind="official", observed_at="2026-12-19T00:00:00Z", values=[D("1")],
                   root="IN")
    calc = Evidence(evidence_id="CALC", source_kind="official", observed_at="2026-12-18T00:00:00Z", values=[D("43")],
                    root="CALC", derived=True, inputs=["IN"])
    assert _review("P/E 43", [inp, calc], ["CALC"]).verdict == Verdict.REJECT


def test_calculation_alone_never_counts_as_an_independent_source():
    inp = Evidence(evidence_id="IN", source_kind="official", observed_at="2026-12-17T00:00:00Z", values=[D("10")],
                   root="IN")
    calc = Evidence(evidence_id="CALC", source_kind="official", observed_at="2026-12-17T00:00:00Z", values=[D("43")],
                    root="CALC", derived=True, inputs=["IN"])
    r = _review("P/E 43", [inp, calc], ["CALC"])
    assert r.verdict == Verdict.QUALIFY and r.independent_sources == 1  # the input, not the calculation


def test_margins_are_re_derived_as_ratios():
    filing = Evidence(evidence_id="RES", source_kind="official", observed_at="2026-12-17T00:00:00Z",
                      values=[D("1320"), D("211.2")], root="RES")
    assert _review("EBITDA margin 16.00%", [filing], ["RES"]).verdict == Verdict.RELEASE
    assert _review("EBITDA margin 17.00%", [filing], ["RES"]).verdict == Verdict.WITHHOLD


def test_long_price_series_do_not_explain_arbitrary_percentages():
    """With hundreds of values some pair matches almost any %, so pairwise re-derivation is switched off."""
    series = Evidence(evidence_id="BARS", source_kind="market_data", observed_at="2026-12-17T00:00:00Z",
                      values=[D(2200) + D(i) for i in range(300)], root="BARS")
    assert _review("the price rose 7.77%", [series], ["BARS"]).verdict == Verdict.WITHHOLD
    assert _review("close ₹2250", [series], ["BARS"]).verdict == Verdict.RELEASE  # a stated value still counts


D = Decimal


# ---------------------------------------------------------------- briefing and assistant

def test_briefing_has_the_specialist_sections_and_records_the_agents(events_db, portfolio_db):
    b = full(events_db, portfolio_db)
    md = render_briefing(b)
    for title in ("Company results and funds (Agent 05)", "Chart notes (Agent 06)", "IPOs (Agent 07)",
                  "What is uncertain", "Held back by the reviewer"):
        assert title in md
    assert all(b.run_record["agents"].values())
    assert {f["path"] for f in b.run_record["inputs"]["files"]} >= {str(p) for p in SPECIALISTS.values()}
    assert render_briefing(full(events_db, portfolio_db)) == md  # reproducible


def _tokens(text):
    t = translated_part(text)
    return (Counter(AMOUNT.findall(t)), Counter(PERCENT.findall(t)), Counter(DATE.findall(t)),
            Counter(CITATION.findall(t)), t.count("⚠"))


@pytest.mark.parametrize("with_portfolio", [True, False])
def test_assistant_preserves_figures_across_languages_for_all_agents(events_db, portfolio_db, with_portfolio):
    """Agent 08's acceptance test, now covering Agents 05-07 (without a portfolio all charts and gaps appear)."""
    b = full(events_db, portfolio_db) if with_portfolio else \
        run(BriefingInputs(as_of=MORNING, events_db=events_db, **SPECIALISTS))
    answer = build_answer(b, "summary")
    texts = {lang: render(answer, lang, detailed=True) for lang in LANGUAGES}
    for lang in LANGUAGES:
        assert _tokens(texts[lang]) == _tokens(texts["en"]), lang
    if not with_portfolio:
        keys = {it.key for s in answer.sections for it in s.items}
        assert {"item_gap_split", "item_gap_unexplained", "item_gap_lookslike", "item_ipo", "item_chart"} <= keys
        for lang in LANGUAGES:
            p = load_phrases()[lang]
            for key in ("trend_uptrend", "status_open", "caveat_computed_not_rechecked"):
                assert p[key] in texts[lang], (lang, key)


@pytest.mark.parametrize("text, intent", [
    ("Which IPOs are open?", "ipo"), ("IPO kab khulega?", "ipo"), ("आईपीओ बताइए", "ipo"),
    ("Show the chart notes", "charts"), ("ચાર્ટ બતાવો", "charts"),
    ("How were the company results?", "company"), ("कंपनी के नतीजे", "company"), ("ફંડ વિશે કહો", "company"),
    ("Apply for the Alpha IPO", "order"), ("IPO mein apply karo", "order"), ("આઈપીઓમાં અરજી કરો", "order"),
])
def test_new_topics_and_ipo_applications_are_refused(text, intent):
    assert detect_intent(text) == intent
