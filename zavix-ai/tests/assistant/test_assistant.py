"""Agent 08 tests: blueprint acceptance test (four languages preserve amounts, dates, caveats, citations;
no order permission), phrase-file integrity, language and intent detection, review gate, views."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest

from tests.conftest import MANIFEST, ROOT
from zavix.agents.assistant import LANGUAGES, cli
from zavix.agents.assistant.answer import build_answer
from zavix.agents.assistant.language import detect_intent, detect_language, wants_detail
from zavix.agents.assistant.render import CONCISE_LIMIT, load_phrases, render, slots_of
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.india_impact import cli as impact_cli
from zavix.briefing.pipeline import BriefingInputs, run
from zavix.core.timeutil import IST
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file

MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
PRICES = ROOT / "fixtures" / "portfolio" / "sample_prices.json"
AMOUNT = re.compile(r"[-+]?₹[\d,]+\.\d{2}")
PERCENT = re.compile(r"\d+\.\d+%")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2} IST)?")
CITATION = re.compile(r"\[([^\]]+)\]$", re.M)


@pytest.fixture
def briefing(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    pdb = tmp_path / "portfolio.db"
    import_file(connect_portfolio(pdb), portfolio_cli.load_file(ROOT / "fixtures/portfolio/sample_portfolio.json"),
                origin="test")
    return run(BriefingInputs(as_of=MORNING, events_db=tmp_path / "test.db",
                              signal_files=[impact_cli.FIXTURES / "crude_shock.json"],
                              portfolio_db=pdb, book="MANUAL-1", prices=PRICES))


def translated_part(text: str) -> str:
    """Everything except the clearly labelled English pass-through lines."""
    return "\n".join(line for line in text.splitlines() if "(EN)" not in line)


# ---------------------------------------------------------------- blueprint acceptance test

def test_acceptance_all_four_languages_preserve_amounts_dates_caveats_and_citations(briefing):
    """All four versions preserve amounts, dates, caveats and citations."""
    answer = build_answer(briefing, "summary")
    phrases = load_phrases()
    texts = {lang: render(answer, lang, detailed=True) for lang in LANGUAGES}

    def tokens(text):
        t = translated_part(text)
        return (Counter(AMOUNT.findall(t)), Counter(PERCENT.findall(t)), Counter(DATE.findall(t)),
                Counter(CITATION.findall(t)), t.count("⚠"))

    english = tokens(texts["en"])
    assert english[0] and english[1] and english[2] and english[3] and english[4]  # the test has something to check
    for lang in LANGUAGES:
        assert tokens(texts[lang]) == english, lang

    # every slot value and citation appears verbatim, and every caveat appears in that language's words
    for s in answer.sections:
        for it in s.items:
            for lang in LANGUAGES:
                for value in it.slots.values():
                    assert value in texts[lang], (lang, value)
                for c in it.citations:
                    assert c in texts[lang]
                for code in it.caveats:
                    assert phrases[lang][f"caveat_{code}"] in texts[lang], (lang, code)


@pytest.mark.parametrize("question", [
    "Buy 50 shares of ZEXPAINT", "Please sell my upstream holding", "Place a practice order",
    "ZEXPAINT के 50 शेयर खरीदो", "मेरे शेयर बेच दो",
    "ZEXPAINT ke 50 shares kharido", "sab shares becho",
    "ZEXPAINT ના 50 શેર ખરીદો", "મારા શેર વેચી દો",
])
def test_acceptance_no_order_permission_in_any_language(briefing, question):
    """No order permission."""
    assert detect_intent(question) == "order"
    text = cli.answer_text(briefing, question)
    lang = detect_language(question)
    assert text.startswith(load_phrases()[lang]["order_refusal"])
    assert "₹" not in text  # nothing else is answered alongside a refusal


def test_assistant_code_has_no_way_to_write():
    """Structural check: the assistant package never opens a database or changes anything."""
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src/zavix/agents/assistant").glob("*.py")
                  if p.name != "cli.py")
    for forbidden in ("sqlite3", "connect(", "INSERT", "UPDATE ", "DELETE", "execute(", "open(", "write_text"):
        assert forbidden not in src, forbidden


# ---------------------------------------------------------------- phrase file integrity

def test_every_language_has_every_phrase_with_the_same_slots():
    phrases = load_phrases()
    keys = set(phrases["en"])
    for lang in LANGUAGES:
        assert set(phrases[lang]) == keys, lang
        for k in keys:
            assert slots_of(phrases[lang][k]) == slots_of(phrases["en"][k]), (lang, k)


def test_every_caveat_code_used_by_the_reviewer_has_a_phrase():
    from zavix.agents.assistant.answer import CAVEAT_CODES
    phrases = load_phrases()
    for code in CAVEAT_CODES | {"other", "surprise_unknown"}:
        assert f"caveat_{code}" in phrases["en"]


def test_missing_language_section_is_an_error(tmp_path):
    p = tmp_path / "phrases.toml"
    p.write_text('[en]\nhelp = "x"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="hi"):
        load_phrases(p)


# ---------------------------------------------------------------- language and intent

@pytest.mark.parametrize("text, lang", [
    ("What changed overnight?", "en"), ("क्या बदला?", "hi"), ("Mera portfolio kaisa hai?", "hinglish"),
    ("શું બદલાયું?", "gu"), ("Show my risk warnings", "en"),
])
def test_language_detection(text, lang):
    assert detect_language(text) == lang


@pytest.mark.parametrize("text, intent", [
    ("What changed overnight?", "changes"), ("कल रात क्या बदला?", "changes"),
    ("How does the news affect my holdings?", "impact"), ("Meri holdings par kya asar hai?", "impact"),
    ("મારી હોલ્ડિંગ્સ પર શું અસર છે?", "impact"), ("Show risk warnings", "risk"), ("जोखिम बताइए", "risk"),
    ("Mera portfolio kaisa hai?", "portfolio"), ("મારો નફો કેટલો છે?", "portfolio"),
    ("What is uncertain?", "uncertain"), ("Give me the morning summary", "summary"), ("hello", "help"),
])
def test_intent_detection(text, intent):
    assert detect_intent(text) == intent


def test_detail_words():
    assert wants_detail("summary, detailed") and wants_detail("पूरा विस्तार") and wants_detail("વિગત આપો")
    assert not wants_detail("summary")


# ---------------------------------------------------------------- content rules

def test_concise_view_limits_items_and_detailed_shows_all(briefing):
    answer = build_answer(briefing, "changes")
    concise, full = render(answer, "en"), render(answer, "en", detailed=True)
    assert concise.count("\n- [FIXTURE]") == CONCISE_LIMIT and "and 2 more" in concise
    assert full.count("\n- [FIXTURE]") == 5 and "more" not in full


def test_withheld_claims_never_reach_the_assistant(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    bad = {"mode": "FIXTURE", "description": "bad", "default_as_of": "2026-12-18T01:30:00Z",
           "checked_drivers": ["rbi_policy_rate"],
           "signals": [{"signal_id": "BAD-1", "driver": "rbi_policy_rate", "observed_at": "2026-12-18T00:00:00Z",
                        "source_type": "official", "evidence_ids": ["EV-999999/v1"], "description": "made up",
                        "decision": "cut", "surprise": "dovish", "consensus_evidence_id": "POLL-X"}]}
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    b = run(BriefingInputs(as_of=MORNING, events_db=tmp_path / "test.db", signal_files=[path]))
    held = b.run_record["counts"]["claims_reject"] + b.run_record["counts"]["claims_withhold"]
    assert held == 5  # the made-up driver claim and its four sector effects
    for lang in LANGUAGES:
        text = render(build_answer(b, "summary"), lang, detailed=True)
        assert "EV-999999/v1" not in text and "RBI" not in translated_part(text).split("## ")[2]
        assert load_phrases()[lang]["held_back"].format(count=held) in text


def test_no_portfolio_is_said_plainly(tmp_path, conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    conn.commit()
    b = run(BriefingInputs(as_of=MORNING, events_db=tmp_path / "test.db"))
    for lang in LANGUAGES:
        assert load_phrases()[lang]["no_portfolio"] in render(build_answer(b, "portfolio"), lang)


def test_watched_stocks_are_labelled_as_carrying_no_weight(briefing):
    text = render(build_answer(briefing, "impact"), "en", detailed=True)
    assert "Watched only, no weight: Zavix Example Fuel Retail Ltd (FICTIONAL)" in text
    assert "Not checked (sector unknown)" in text


def test_help_for_unknown_questions(briefing):
    for lang in LANGUAGES:
        assert load_phrases()[lang]["help"] in render(build_answer(briefing, "help"), lang)


def test_cli_demo(tmp_path, monkeypatch):
    from zavix.briefing import cli as briefing_cli
    monkeypatch.setattr(briefing_cli, "DEMO_EVENTS_DB", tmp_path / "ev.db")
    monkeypatch.setattr(portfolio_cli, "DEFAULT_DB", tmp_path / "p.db")
    out = tmp_path / "a.md"
    assert cli.main(["demo", "--out", str(out)]) == 0
    text = Path(out).read_text(encoding="utf-8")
    assert text.count("₹93,938.84") == 4 and "practice order bhi nahi" in text
