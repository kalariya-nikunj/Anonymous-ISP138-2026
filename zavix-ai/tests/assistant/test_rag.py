"""Agent 08 chat (RAG): chunking, retrieval in four languages, the number gate, routing and the two endpoints."""

from __future__ import annotations

import re

import pytest

from zavix.agents.assistant import cli, rag
from zavix.agents.assistant.render import load_phrases
from zavix.lab import Lab
from zavix.web.actions import Workspace
from zavix.web.server import Api


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    lab = Lab(tmp_path_factory.mktemp("rag"))
    b = lab.briefing()
    chunks = rag.build_chunks(lab.path, b)
    return lab, b, chunks, rag.Index(chunks)


@pytest.fixture(scope="module")
def api(world, tmp_path_factory):
    lab, *_ = world
    a = Api(lab.briefing(), {}, paper_db=lab.portfolio_db(), rebuild=lab.briefing)
    a.lab = lab
    a.attach(Workspace(lab.portfolio_db(), lab.path("bars"), demo=True, refresh=a.refresh))
    return a


# ---------------------------------------------------------------- ingestion and chunking
def test_every_kind_of_synthetic_data_is_chunked(world):
    kinds = {c.kind for c in world[2]}
    assert kinds >= {"stock", "fund", "etf", "ipo", "news", "event", "index", "digest", "faq"}
    assert len({c.chunk_id for c in world[2]}) == len(world[2])  # ids are unique


def test_withheld_news_and_grey_market_are_never_indexed(world):
    lab, b, chunks, _ = world
    bad = [n for n in b.news if n.get("deliberate_error")]
    assert bad and b.reviews[f"A01N:{bad[0]['id']}"].verdict.word == "withhold"  # Agent 04 held it back ...
    assert f"news:{bad[0]['id']}" not in {c.chunk_id for c in chunks}  # ... so the chat cannot find it
    assert not any(bad[0]["headline"] in str(it.slots) for c in chunks for it in c.items)
    assert not any("grey" in c.chunk_id.lower() for c in chunks)  # grey-market quotes are never indexed
    assert all(c.verdict in ("release", "qualify") for c in chunks)


def test_a_stale_factsheet_never_describes_current_holdings(world):
    chunk = next(c for c in world[2] if c.chunk_id == "fund:SYN-MF-07")
    assert any(it.key == "item_fund_stale" for it in chunk.items) and not any(it.key == "item_fund_fresh" for it in chunk.items)


def test_aliases_point_at_real_stocks(world):
    symbols = {c.symbols[0] for c in world[2] if c.chunk_id.startswith("stock:")}
    assert set(world[3].alias.values()) <= symbols


# ---------------------------------------------------------------- retrieval in four languages
CASES = [
    ("Tell me about TCS", "stock:TCS"), ("Reliance share price", "stock:RELIANCE"), ("when are TCS results", "results:TCS"),
    ("best mutual fund by 1 year return", "digest:funds"), ("top gainers today", "digest:gainers"),
    ("which sector is leading", "digest:sectors"), ("highest dividend yield stocks", "digest:dividend"),
    ("Anjali Labtech IPO price band", "ipo:SYN-IPO-ANJALILAB"), ("NIFTYBEES tracking error", "etf:NIFTYBEES"), ("gold ETF", "etf:GOLDBEES"),
    ("Parag Parikh fund NAV", "fund:SYN-MF-01"), ("FII DII flows", "digest:breadth"), ("what is a stale factsheet", "faq:4"),
    ("टीसीएस के बारे में बताइए", "stock:TCS"), ("રિલાયન્સ નો ભાવ", "stock:RELIANCE"), ("सबसे अच्छे फंड", "digest:funds"),
    ("kaun sa stock sabse zyada badha", "digest:gainers"), ("market breadth", "digest:breadth"),
]


@pytest.mark.parametrize("question,expected", CASES)
def test_retrieval_finds_the_right_passage(world, question, expected):
    found = [x["id"] for x in rag.passages(world[3], question)]
    assert found and found[0] == expected, (question, found)


@pytest.mark.parametrize("question", ["what is the capital of France", "hello", "how is the weather", "write me a poem", "😀"])
def test_questions_the_data_cannot_answer_get_an_honest_no(world, question):
    lab, b, chunks, idx = world
    r = rag.answer(idx, b, question)
    assert r.mode == "none" and r.sources == [] and "could not find" in r.text


# ---------------------------------------------------------------- grounding
def test_every_answer_in_the_battery_is_grounded(world):
    lab, b, chunks, idx = world
    for q, _ in CASES:
        r = rag.answer(idx, b, q)
        assert r.grounded and r.mode == "rag", q


def test_the_number_gate_rejects_an_invented_number():
    assert rag.is_grounded(["- TCS closed at ₹2,684.95"], {"2684.95"})
    assert not rag.is_grounded(["- TCS closed at ₹2,999.00"], {"2684.95"})
    assert rag.is_grounded(["- 52-week range ₹10.00"], {"10.00"}, {"52"})  # numbers of the sentence itself are allowed
    assert rag.is_grounded(["- price ₹5.00 [EV-000004/v1]"], {"5.00"})  # the trailing evidence id is a citation


def test_numbers_are_identical_in_every_language(world):
    lab, b, chunks, idx = world
    amounts = {lang: sorted(re.findall(r"₹[\d,]+\.\d+|[-+]\d+\.\d+%", rag.answer(idx, b, "Tell me about TCS", lang).text))
               for lang in ("en", "hi", "hinglish", "gu")}
    assert amounts["en"] and amounts["en"] == amounts["hi"] == amounts["hinglish"] == amounts["gu"]


def test_a_wrong_number_in_the_question_is_corrected_by_the_data(world):
    lab, b, chunks, idx = world
    gainer = next(n for n in b.news if "top gainers" in n["headline"])
    sym = gainer["relatedEntities"][0]
    wrong = rag.answer(idx, b, f"{sym} jumps +99.99%")
    assert "99.99" not in wrong.text  # the question's number is never repeated as a fact


# ---------------------------------------------------------------- routing
def test_orders_are_refused_before_any_search(world):
    lab, b, chunks, idx = world
    for q in ("Buy 10 shares of TCS", "ZEXPAINT ke 50 shares kharido", "टीसीएस के 10 शेयर खरीदो"):
        r = cli.chat_reply(idx, b, q)
        assert r.mode == "refused" and "order" in r.text.lower() or "ऑर्डर" in r.text or r.mode == "refused", q
        assert r.sources == []


def test_portfolio_questions_keep_the_reviewed_sections(world):
    lab, b, chunks, idx = world
    assert cli.chat_reply(idx, b, "What are the risk warnings?").mode == "briefing"
    assert cli.chat_reply(idx, b, "Mera portfolio kaisa hai?").mode == "briefing"
    assert cli.chat_reply(idx, b, "Tell me about TCS").mode == "rag"  # a named stock goes to the search


def test_phrases_exist_in_all_languages_for_chat():
    p = load_phrases()
    for lang in ("en", "hi", "hinglish", "gu"):
        for k in ("chat_none", "chat_found", "rag_quote", "rag_fund", "rag_etf", "rag_news", "rag_event", "rag_index", "rank_gainers"):
            assert k in p[lang]


# ---------------------------------------------------------------- endpoints
def test_chat_endpoint(api):
    s, d = api.post("/api/chat", {"q": "Tell me about TCS"})
    assert s == 200 and d["mode"] == "rag" and d["grounded"] and d["sources"][0]["id"] == "stock:TCS" and "TCS" in d["answer"]
    s, d = api.post("/api/chat", {"q": "Buy 10 shares"})
    assert s == 200 and d["mode"] == "refused"
    assert api.post("/api/chat", {"q": ""})[0] == 400
    assert api.post("/api/chat", {"q": "x", "lang": "fr"})[0] == 400
    assert api.post("/api/chat", {"q": "a" * 5000})[0] == 200  # long input is cut, not crashed


def test_chat_sources_endpoint_shows_scores(api):
    s, d = api.get("/api/chat/sources", {"q": ["top gainers today"]})
    assert s == 200 and d["passages"][0]["id"] == "digest:gainers" and d["passages"][0]["score"] > 0
    assert api.get("/api/chat/sources", {"q": [""]})[0] == 400


def test_the_chat_follows_the_data_lab(api):
    before = api.post("/api/chat", {"q": "top gainers today"})[1]["answer"]
    ok = api.post("/api/lab/regenerate", {"seed": 11})
    assert ok[0] == 200
    after = api.post("/api/chat", {"q": "top gainers today"})[1]["answer"]
    assert before != after  # a new synthetic market gives new answers; no stale index


def test_chat_gives_english_facts_for_the_optional_on_device_model(api):
    s, d = api.post("/api/chat", {"q": "Tell me about TCS", "lang": "hi"})
    assert s == 200 and d["mode"] == "rag"
    assert d["facts"] and all("[" not in f and f.strip() for f in d["facts"])  # plain English sentences, no evidence ids
    assert any("synthetic close" in f for f in d["facts"])
    assert "तक की जानकारी" in d["answer"]  # the written answer stays in the asked language
    for q in ("Buy 10 shares", "what is the capital of France", "What are the risk warnings?"):
        assert api.post("/api/chat", {"q": q})[1]["facts"] == []  # nothing for the model to reword when no search happened
