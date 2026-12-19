"""Agent 08 chat: a small RAG (retrieval-augmented) system over the SYNTHETIC data and the reviewed briefing.

    ingestion -> chunking -> index -> retrieval -> grounded answer

* Ingestion: the synthetic market files (stocks, funds, ETFs, IPOs, news, calendar, indices) and the reviewed Briefing.
* Chunking: one small passage ("chunk") per fact group. Each keeps its source, date and the reviewer's verdict.
* Index: BM25 keyword scoring plus a small four-language glossary (config/chat_glossary.toml). No model, no network.
* Retrieval: the best few chunks for the question; a stock/fund/ETF/IPO named in the question wins.
* Answer: the chunks' own written sentences (the same four-language phrase file Agent 08 always used). Every number
  in the answer must exist in the chunks it came from (`grounded`). Withheld or rejected claims are never indexed.

Read-only: nothing here can change data, place orders or reach the internet.
"""

from __future__ import annotations

import json
import math
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from zavix.agents.evidence_review.models import Verdict
from zavix.core.money import format_inr
from zavix.briefing.pipeline import Briefing

from . import LANGUAGES
from .answer import Item, _caveats, when
from .language import detect_language
from .render import _item, load_phrases

ROOT = Path(__file__).resolve().parents[4]
GLOSSARY_FILE = ROOT / "config" / "chat_glossary.toml"
CONCISE = 3
MAX_CHUNKS = 6
MIN_SCORE = 2.0
_TOKEN = re.compile(r"[^\s.,;:!?()\[\]\"'/|]+")
_SLOT = re.compile(r"\{\w+\}")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
STOP = frozenset("a an the of in on at to is are was were be me my i you it its for and or with about tell show give what which who how "
                 "does do did please can could would should kya hai hain batao bataiye ka ki ke se mein par aur mujhe".split())


# ---------------------------------------------------------------- data classes
@dataclass
class Chunk:
    chunk_id: str
    kind: str  # stock, fund, etf, ipo, news, event, index, digest, faq
    title: str
    items: list[Item]
    tags: str = ""  # English words that make this chunk easy to find
    symbols: tuple[str, ...] = ()  # exact names a question can use (TCS, NIFTYBEES, a fund id...)
    verdict: str = "release"
    citation: str = ""
    tokens: list[str] = field(default_factory=list)
    allowed_numbers: frozenset[str] = frozenset()

    def finish(self) -> Chunk:
        values = [v for it in self.items for v in it.slots.values()] + [self.title, self.citation] + list(self.symbols)
        self.allowed_numbers = frozenset(n for v in values for n in numbers_in(str(v)))
        self.tokens = tokenize(" ".join([self.title, self.tags, " ".join(self.symbols), " ".join(map(str, (v for it in self.items for v in it.slots.values())))]))
        return self


def tokenize(text: str) -> list[str]:
    return [t for t in (w.strip("-&₹%").lower() for w in _TOKEN.findall(text)) if t and t not in STOP]


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def _signed(x) -> str:
    return f"{x:+.2f}%"


def _rupees(x) -> str:
    return f"₹{x:,.2f}"


def _verdict_word(b: Briefing, claim_id: str) -> str:
    r = b.reviews.get(claim_id)
    return r.verdict.word if r else "release"


# ---------------------------------------------------------------- ingestion + chunking
def build_chunks(lab_path, b: Briefing) -> list[Chunk]:
    """`lab_path(kind)` returns the path of a synthetic data file. Only reviewed, shown material becomes a chunk."""
    rd = lambda kind: json.loads(Path(lab_path(kind)).read_text(encoding="utf-8"))  # noqa: E731
    chunks: list[Chunk] = []
    market, funds, etfs, indices, calendar = rd("market"), rd("funds"), rd("etfs"), rd("indices"), rd("calendar")
    tech = {v.instrument.instrument_id: v for v in b.technical}

    # --- stocks
    stocks = market["stocks"]
    for s in stocks:
        p, fu = s["price"], s["fundamentals"]
        items = [Item("rag_quote", {"symbol": s["symbol"], "name": s["name"], "sector": s["sector"], "ltp": _rupees(p["ltp"]),
                                    "change": _signed(p["changePct"]), "low": _rupees(s["range52Week"]["low"]),
                                    "high": _rupees(s["range52Week"]["high"]), "pe": str(fu["peRatio"]),
                                    "mcap": f"{fu['marketCapCr']:,}"})]
        v = tech.get(s["instrument_id"])
        cid = f"A06:{s['instrument_id']}:summary"
        if v is not None and v.close is not None and (b.verdict(cid) is None or b.verdict(cid) <= Verdict.QUALIFY):
            trend = v.trend.split(" ")[0]
            items.append(Item("item_chart", {"name": s["name"], "close": f"₹{v.close}", "date": str(v.last_date),
                                             "low": f"₹{v.low_52w}", "high": f"₹{v.high_52w}"},
                              {"trend": f"trend_{trend if trend in ('uptrend', 'downtrend', 'mixed') else 'unknown'}"},
                              caveats=_caveats(b, cid), citations=[f"BARS:{s['instrument_id']}"]))
        chunks.append(Chunk(f"stock:{s['symbol']}", "stock", f"{s['symbol']} {s['name']}", items,
                            tags=f"stock share price {s['sector']} pe valuation market cap trend rsi 52 week high low",
                            symbols=(s["symbol"],), citation=f"SYN:{s['instrument_id']}").finish())

    # --- company results (Agent 05)
    if b.fundamentals is not None:
        names = {s["instrument_id"]: s["symbol"] for s in stocks}
        for c in b.fundamentals.companies:
            cid = f"A05:{c.company.instrument_id}:results"
            if c.latest is None or b.verdict(cid) is None or b.verdict(cid) > Verdict.QUALIFY:
                continue
            slots = {"company": c.company.name, "period": str(c.latest.period_end), "revenue": str(c.latest.revenue),
                     "margin": str(c.ebitda_margin) if c.ebitda_margin is not None else "-"}
            key = "item_company"
            if c.revenue_yoy is not None:
                key, slots["growth"] = "item_company_yoy", f"{c.revenue_yoy:+}"
            sym = names.get(c.company.instrument_id, "")
            chunks.append(Chunk(f"results:{sym or c.company.instrument_id}", "stock", f"{sym} quarterly results",
                                [Item(key, slots, caveats=_caveats(b, cid), citations=[c.latest.evidence_id])],
                                tags="quarterly results revenue profit earnings margin growth quarter company",
                                symbols=(sym,) if sym else (), verdict=_verdict_word(b, cid), citation=c.latest.evidence_id).finish())

    # --- mutual funds (NAV from the synthetic files; look-through only from Agent 05, never from a stale factsheet)
    looks = {f.fund_id: f for f in (b.fundamentals.funds if b.fundamentals else [])}
    for f in funds["mutualFunds"]:
        r1 = f["returnsCagrPct"]["1Y"]
        items = [Item("rag_fund", {"name": f["name"], "category": f["subCategory"], "nav": f"₹{f['nav']['current']}",
                                   "date": f["nav"]["date"], "ret": _signed(r1),
                                   "er": str(next((x["expense_ratio_pct"] for x in funds["funds"] if x["fund_id"] == f["fund_id"]), "-"))})]
        lt = looks.get(f["fund_id"])
        cid = f"A05F:{f['fund_id']}:exposure"
        if lt is not None and lt.factsheet is not None and b.verdict(cid) is not None and b.verdict(cid) <= Verdict.QUALIFY:
            fs = lt.factsheet
            if lt.current_sectors is None:
                it = Item("item_fund_stale", {"fund": fs.fund_name, "date": str(fs.portfolio_as_of), "days": str(lt.age_days)})
            else:
                it = Item("item_fund_fresh", {"fund": fs.fund_name, "date": str(fs.portfolio_as_of),
                                              "sectors": ", ".join(f"{k} {v}%" for k, v in lt.current_sectors.items())})
            it.caveats, it.citations = _caveats(b, cid), [f"FS:{f['fund_id']}:{fs.portfolio_as_of}"]
            items.append(it)
        chunks.append(Chunk(f"fund:{f['fund_id']}", "fund", f["name"], items,
                            tags=f"mutual fund nav sip return 1 year expense ratio holdings {f['subCategory']} {f['amc']}",
                            symbols=(f["fund_id"],), citation=f["fund_id"]).finish())

    # --- ETFs
    for e in etfs["etfs"]:
        te = f"{e['trackingErrorPct']}%" if e.get("trackingErrorPct") is not None else "-"
        chunks.append(Chunk(f"etf:{e['symbol']}", "etf", f"{e['symbol']} {e['name']}",
                            [Item("rag_etf", {"symbol": e["symbol"], "name": e["name"], "category": e["category"],
                                              "ltp": _rupees(e["ltp"]), "change": _signed(e["changePct"]), "ret": _signed(e["return1YPct"]),
                                              "tracks": e["tracks"], "te": te, "er": str(e["expenseRatioPct"])})],
                            tags="etf exchange traded fund tracking error expense gold silver liquid index", symbols=(e["symbol"],),
                            citation=f"SYN:{e['instrument_id']}").finish())

    # --- IPOs (Agent 07 view; grey-market quotes are never indexed)
    for v in b.ipos:
        d = v.doc
        cid = f"A07:{d.issue_id}:terms"
        if b.verdict(cid) is None or b.verdict(cid) > Verdict.QUALIFY:
            continue
        doc_id = f"DOC:{d.issue_id}:v{d.version}"
        items = [Item("item_ipo", {"company": d.company, "board": d.board, "low": f"₹{d.price_band_low}", "high": f"₹{d.price_band_high}",
                                   "lot": str(d.lot_size), "min": format_inr(v.min_application_paise), "open": str(d.open_date),
                                   "close": str(d.close_date)}, {"status": f"status_{v.status}"}, caveats=_caveats(b, cid), citations=[doc_id])]
        vid = f"A07:{d.issue_id}:valuation"
        if v.mcap_crore is not None and b.verdict(vid) is not None and b.verdict(vid) <= Verdict.QUALIFY:
            slots = {"company": d.company, "price": f"₹{d.price_band_high}", "mcap": str(v.mcap_crore)}
            phrase = {}
            if v.pe is not None:
                slots["pe"] = str(v.pe)
            else:
                phrase["pe"] = "pe_not_meaningful"
            items.append(Item("item_ipo_valuation", slots, phrase, caveats=_caveats(b, vid), citations=[doc_id]))
        chunks.append(Chunk(f"ipo:{d.issue_id}", "ipo", d.company, items,
                            tags=f"ipo issue price band lot subscription listing valuation {v.status} {d.board}",
                            symbols=(d.issue_id,), verdict=_verdict_word(b, cid), citation=doc_id).finish())

    # --- news desk (only stories the reviewer released or qualified)
    for n in b.news:
        r = b.reviews.get(f"A01N:{n['id']}")
        if r is None or r.verdict > Verdict.QUALIFY:
            continue
        chunks.append(Chunk(f"news:{n['id']}", "news", n["headline"],
                            [Item("rag_news", {"headline": n["headline"], "source": n["source"], "when": when(n["publishedAt"])},
                                  caveats=_caveats(b, f"A01N:{n['id']}"), citations=[n["id"]])],
                            tags=f"news headline {n['category']} {n['sentiment']}", symbols=tuple(n.get("relatedEntities", [])),
                            verdict=r.verdict.word, citation=n["id"]).finish())

    # --- calendar: one chunk per company
    by_co: dict[str, list[dict]] = {}
    for e in calendar["events"]:
        by_co.setdefault(e["symbol"], []).append(e)
    for sym, evs in by_co.items():
        chunks.append(Chunk(f"calendar:{sym}", "event", f"{sym} calendar",
                            [Item("rag_event", {"symbol": sym, "title": e["title"], "date": e["eventDate"]}, citations=[e["id"]]) for e in evs],
                            tags="calendar results date dividend upcoming board meeting", symbols=(sym,), citation=evs[0]["id"]).finish())

    # --- indices, breadth and flows
    for i in indices["indices"]:
        if i.get("changePct") is None:
            continue
        chunks.append(Chunk(f"index:{i['symbol']}", "index", i["name"],
                            [Item("rag_index", {"name": i["name"], "value": f"{i['value']:,.2f}", "change": _signed(i["changePct"]),
                                                "low": f"{i['low52Week']:,.2f}", "high": f"{i['high52Week']:,.2f}"})],
                            tags="index indices market level benchmark", symbols=(i["symbol"],), citation=f"SYN:{i['symbol']}").finish())
    br, fl = indices["breadth"], indices["flows"]["latest"]
    chunks.append(Chunk("digest:breadth", "digest", "market breadth and institutional flows",
                        [Item("rag_breadth", {"adv": str(br["advances"]), "dec": str(br["declines"]), "ratio": str(br["advanceDeclineRatio"])}),
                         Item("rag_flows", {"fii": f"{fl['fiiNetCr']:,.1f}", "dii": f"{fl['diiNetCr']:,.1f}", "date": fl["date"]})],
                        tags="breadth advance decline advancing declining flows fii dii foreign domestic institutional market mood",
                        citation="SYN:indices").finish())

    # --- ranked digests (the answers to "top", "best", "highest" questions)
    def rank(cid, label, tags, pairs):
        chunks.append(Chunk(f"digest:{cid}", "digest", label, [Item("rag_rank", {"list": "; ".join(pairs)}, {"label": f"rank_{cid}"})],
                            tags=tags, citation="SYN:ranking").finish())
    g = sorted(stocks, key=lambda s: -s["price"]["changePct"])
    rank("gainers", "top gainers today", "top gainers best performers up gain rising today stock stocks share",
         [f"{s['symbol']} {_signed(s['price']['changePct'])}" for s in g[:5]])
    rank("losers", "top losers today", "top losers worst performers down fall falling loss today stock stocks share",
         [f"{s['symbol']} {_signed(s['price']['changePct'])}" for s in g[::-1][:5]])
    fs = sorted(funds["mutualFunds"], key=lambda f: -f["returnsCagrPct"]["1Y"])
    rank("funds", "best mutual funds by 1-year return", "best top mutual funds 1 year return performance highest lowest worst nav",
         [f"{f['name'].replace(' Direct Growth', '')} {_signed(f['returnsCagrPct']['1Y'])}" for f in fs[:3]])
    heat: dict[str, list] = {}
    for s in stocks:
        h = heat.setdefault(s["sector"], [0, 0.0])
        h[0] += s["fundamentals"]["marketCapCr"]
        h[1] += s["fundamentals"]["marketCapCr"] * s["price"]["changePct"]
    sec = sorted(((k, round(v[1] / v[0], 2)) for k, v in heat.items()), key=lambda kv: -kv[1])
    rank("sectors", "sectors, strongest first", "sector sectors leading lagging strongest weakest heatmap industry performance",
         [f"{k} {_signed(v)}" for k, v in sec[:3]] + [f"{k} {_signed(v)}" for k, v in sec[-2:]])
    dv = sorted(stocks, key=lambda s: -s["fundamentals"]["dividendYieldPct"])
    rank("dividend", "highest dividend yields", "dividend yield highest income payout stocks stock share",
         [f"{s['symbol']} {s['fundamentals']['dividendYieldPct']}%" for s in dv[:5]])
    lo = sorted(stocks, key=lambda s: s["fundamentals"]["peRatio"])
    rank("lowpe", "lowest P/E stocks", "low pe cheap valuation lowest price earnings stocks stock share",
         [f"{s['symbol']} P/E {s['fundamentals']['peRatio']}" for s in lo[:5]])
    near = sorted(stocks, key=lambda s: -s["price"]["ltp"] / s["range52Week"]["high"])
    rank("high52", "closest to the 52-week high", "near 52 week high peak strongest momentum stock stocks share",
         [f"{s['symbol']} {round(s['price']['ltp'] / s['range52Week']['high'] * 100, 1)}%" for s in near[:5]])

    # --- plain explanations (English; shown with an (EN) mark)
    for k, (title, text) in enumerate(_FAQ, 1):
        chunks.append(Chunk(f"faq:{k}", "faq", title, [Item("rag_text_en", {"text": text})], tags="how what explain meaning faq help synthetic agent",
                            citation=f"FAQ-{k}").finish())
    return chunks


_FAQ = [
    ("what is synthetic data", "Every price, figure, chart, NAV and IPO term in this site is generated by a program. Real company and fund names are only labels. Nothing here is real market data or advice."),
    ("can i place real orders", "No. All trading here uses virtual money. This assistant cannot place, change or cancel any order, even a practice order."),
    ("what does qualify mean", "The Evidence Reviewer (Agent 04) releases a claim, qualifies it (shown with a warning), withholds it or rejects it. A qualified claim is shown with a note such as 'only media reports'."),
    ("what is a stale factsheet", "A fund's factsheet older than 45 days is stale. The site then says the fund's current holdings are unknown instead of guessing."),
    ("what are the eight agents", "01 collects events, 02 maps them to Indian sectors, 03 checks portfolio risk, 04 reviews every claim, 05 reads company and fund data, 06 describes charts, 07 reads IPO documents, 08 is this assistant."),
    ("what is grey market premium gmp", "Grey-market quotes are unofficial and are never shown or used here. IPO notes use only the offer document and subscription data."),
    ("how is the news made", "The news desk is generated from the synthetic market numbers, so headlines only describe the generated data. One headline is a deliberate misprint that the reviewer holds back."),
    ("where do the numbers come from", "Each answer lists its sources. The numbers come from the generated market files and the reviewed briefing, and an answer is only given if its numbers appear in those sources."),
]


# ---------------------------------------------------------------- index + retrieval
def load_glossary(path: Path | None = None) -> tuple[list[tuple[tuple[str, ...], str, str, bool]], dict[str, str]]:
    raw = tomllib.loads((path or GLOSSARY_FILE).read_text(encoding="utf-8"))
    concepts = [(tuple(w.lower() for w in c["words"]), c["tags"], c.get("kind", ""), bool(c.get("weak", False)))
                for c in raw["concept"].values()]
    return concepts, {k.lower(): v for k, v in raw.get("alias", {}).items()}


class Index:
    K1, B = 1.5, 0.75

    def __init__(self, chunks: list[Chunk], glossary=None):
        self.chunks = chunks
        self.glossary, self.alias = glossary if glossary is not None else load_glossary()
        self.df: Counter[str] = Counter()
        for c in chunks:
            self.df.update(set(c.tokens))
        self.avg = sum(len(c.tokens) for c in chunks) / max(1, len(chunks))
        self.symbols = {s.lower(): c for c in chunks for s in c.symbols}

    def query_terms(self, question: str) -> tuple[list[str], set[str], bool]:
        """(search words, preferred kinds, has_evidence). A question with no word the data knows is not answered."""
        low = question.lower()
        direct = tokenize(low)
        terms = list(direct)
        kinds: set[str] = set()
        evidence = any(t in self.df for t in direct)
        for words, tags, kind, weak in self.glossary:
            if any(w in low for w in words):
                terms += tokenize(tags)
                if kind:
                    kinds.add(kind)
                evidence = evidence or not weak
        for native, symbol in self.alias.items():
            if native in low:
                terms.append(symbol.lower())
                evidence = True
        return terms, kinds, evidence

    def named(self, question: str) -> list[Chunk]:
        """Chunks whose exact name the question uses: a symbol, a fund id, an ETF code, an IPO id or a company name."""
        low = question.lower()
        words = set(tokenize(low)) | {sym.lower() for native, sym in self.alias.items() if native in low}
        hits: list[Chunk] = []
        for c in self.chunks:
            if c.kind in ("digest", "faq", "news"):
                continue
            if any(s.lower() in words for s in c.symbols if len(s) > 2) or _name_hit(c, words):
                hits.append(c)
        return hits

    def search(self, question: str, limit: int = MAX_CHUNKS) -> list[tuple[Chunk, float]]:
        terms, kinds, evidence = self.query_terms(question)
        if not terms or not evidence:
            return []
        named = self.named(question)
        named_symbols = {s.lower() for c in named for s in c.symbols}
        n = len(self.chunks)
        scored = []
        for c in self.chunks:
            tf = Counter(c.tokens)
            score = 0.0
            for t in set(terms):
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                score += idf * tf[t] * (self.K1 + 1) / (tf[t] + self.K1 * (1 - self.B + self.B * len(c.tokens) / self.avg))
            if c in named:
                score += 40 + (6 if c.chunk_id.startswith("stock:") else 0)  # "about TCS": the quote comes first
            if kinds and c.kind in kinds:
                score *= 1.6
            if named_symbols and c.kind == "news":  # a named stock's headlines only after its own facts
                score *= 0.6
            if score > 0:
                scored.append((c, score))
        scored.sort(key=lambda x: -x[1])
        if not scored or scored[0][1] < MIN_SCORE:
            return []
        top = scored[0][1]
        return [(c, s) for c, s in scored[:limit] if s >= top * 0.5 or c in named][:limit]


def _name_hit(c: Chunk, words: set[str]) -> bool:
    """A multi-word company name: at least two of its words (not generic ones) appear in the question."""
    generic = {"ltd", "ltd.", "limited", "fund", "direct", "growth", "india", "bank", "industries", "indian", "private", "services", "of"}
    name = [w for w in tokenize(c.title) if w not in generic and len(w) > 2 and not w.isupper()]
    toks = [w for w in tokenize(c.title) if w not in generic and len(w) > 2]
    if c.kind not in ("stock", "fund", "etf", "ipo"):
        return False
    need = 1 if len(toks) <= 2 else 2
    return sum(1 for w in toks[1:] if w in words) >= need if c.kind == "stock" else sum(1 for w in toks if w in words) >= need


# ---------------------------------------------------------------- the answer
@dataclass
class ChatReply:
    text: str
    language: str
    mode: str  # "rag" or "none"
    grounded: bool
    sources: list[dict]
    facts: list[str] = field(default_factory=list)  # the same facts in plain English, for an optional on-device model to reword


def answer(index: Index, b: Briefing, question: str, lang: str = "auto", detailed: bool = False,
           phrases: dict | None = None) -> ChatReply:
    language = detect_language(question) if lang == "auto" else lang
    p = (phrases or load_phrases())[language]
    hits = index.search(question)
    test = bool({"FIXTURE", "SYNTHETIC"} & b.modes)
    held = sum(1 for r in b.reviews.values() if r.verdict >= Verdict.WITHHOLD)
    head = ([f"> {p['banner_test']}", ""] if test else []) + [f"_{p['as_of'].format(when=when(b.inputs.as_of))}_"]
    if held:
        head.append(f"_{p['held_back'].format(count=held)}_")
    if not hits:
        return ChatReply("\n".join(head + ["", p["chat_none"], "", f"_{p['disclaimer']}_"]), language, "none", True, [])
    lines, sources, allowed = [], [], set()
    shown = hits if detailed else hits[:CONCISE]
    for c, score in shown:
        for it in c.items:
            lines.append(_item(p, it))
        allowed |= c.allowed_numbers
        sources.append({"id": c.chunk_id, "kind": c.kind, "title": c.title, "citation": c.citation, "verdict": c.verdict,
                        "score": round(score, 2)})
    grounded = is_grounded(lines, allowed, static_numbers(p, [it for c, _ in shown for it in c.items]))
    more = len(hits) - len(shown)
    if more > 0:
        lines.append(f"- {p['more_items'].format(count=more)}")  # a count of passages, not data
    if not grounded:  # cannot happen with the written sentences, but the gate stays: never show an unverified number
        return ChatReply("\n".join(head + ["", p["chat_none"], "", f"_{p['disclaimer']}_"]), language, "none", False, sources)
    pe = (phrases or load_phrases())["en"]
    facts = [re.sub(r"\s*\[[^\]]*\]$", "", _item(pe, it)[2:]) for c, _ in shown for it in c.items]  # "- text [id]" -> "text"
    return ChatReply("\n".join(head + ["", f"## {p['chat_found']}", ""] + lines + ["", f"_{p['disclaimer']}_"]), language, "rag",
                     True, sources, facts)


def static_numbers(p: dict, items: list[Item]) -> set[str]:
    """Numbers that belong to the written sentences themselves ("52-week", "1-year"), not to any data."""
    texts = []
    for it in items:
        texts.append(_SLOT.sub("", p[it.key]))
        texts += [p.get(key, "") for key in it.phrase_slots.values()]
        texts += [p.get(f"caveat_{c}", "") for c in it.caveats]
    return {n for t in texts for n in numbers_in(t)}


def is_grounded(lines: list[str], allowed: set[str], static: set[str] = frozenset()) -> bool:
    """Every number in the answer lines must also appear in the passages the answer was built from.
    (The same rule will check any text a language model writes in the browser: unknown numbers are never shown.)"""
    ok = set(allowed) | set(static)
    for line in lines:
        for n in numbers_in(re.sub(r"\[[^\]]*\]", "", line)):  # the [evidence id] at the end is a citation, not a claim
            if n not in ok:
                return False
    return True


def passages(index: Index, question: str, limit: int = MAX_CHUNKS) -> list[dict]:
    """What retrieval found, with scores and English text - for the 'show me what you found' view and for tests."""
    out = []
    for c, score in index.search(question, limit):
        out.append({"id": c.chunk_id, "kind": c.kind, "title": c.title, "score": round(score, 2), "verdict": c.verdict,
                    "citation": c.citation, "facts": [it.slots for it in c.items][:3]})
    return out


__all__ = ["Chunk", "Index", "ChatReply", "build_chunks", "answer", "passages", "is_grounded", "LANGUAGES"]
