# Agent 08 chat - RAG design, model research and what is left

Decision of the owner (19 Dec 2026): **RAG + written rules now, an optional small model that runs in the visitor's own
browser later.** Endpoints approved: `POST /api/chat`, `GET /api/chat/sources`.

## Your diagram, as built (Phase 1 - done, works with no model)

| Diagram box | What it is in Zavix | Where |
|---|---|---|
| Ingestion | the synthetic market files (stocks, funds, ETFs, IPOs, news, calendar, indices) + the reviewed briefing | `rag.build_chunks` |
| Chunking | one small passage per fact group, keeping its source id, date and Agent 04's verdict; withheld/rejected claims are never indexed | `rag.Chunk` (201 passages) |
| Vector DB | an in-memory keyword index (BM25) + a four-language glossary (`config/chat_glossary.toml`), rebuilt after every Data Lab run | `rag.Index` |
| Retrieval | best passages for the question; a stock/fund/ETF/IPO named in the question wins; no evidence = honest "not found" | `Index.search` |
| (added) Answer | the passages' own written sentences in 4 languages; **every number must exist in the passages it came from** | `rag.answer`, `rag.is_grounded` |

Why keywords and not vectors yet: the first 18 test questions (English, Hindi, Hinglish, Gujarati) all found the right
passage with the glossary, so a model download was not needed. Embeddings (see below) stay an upgrade path.

## Will it still work after deployment, for free?

| Piece | Free forever? | Why |
|---|---|---|
| Retrieval + answers (Phase 1) | **Yes** | plain Python, no model, no key, no network, tiny memory; runs locally and in a Vercel function |
| Hugging Face hosted models (Inference / Spaces) | **No guarantee** | free tiers have quotas that change, free Spaces sleep after 48 h, and forum reports say free CPU Spaces may need a paid plan; needs a secret token |
| A model inside the visitor's browser (Phase 2) | **Yes** | runs on the visitor's device; hosting only serves static files; costs nothing, never "stops" |

So the model is **optional polish on top of an answer that already works**. If the model is missing or the browser is old,
the visitor still gets the rule-based answer.

## Model research (Hugging Face) - what I found and could not confirm

- **Embeddings (optional upgrade for fuzzy matching):** [multilingual-e5-small](https://huggingface.co/Xenova/multilingual-e5-small)
  has a browser-ready build; a [trimmed Indic version](https://huggingface.co/cidcodes/indic-e5-small) is ~47M parameters with about the
  same Indic retrieval score as the full one. Reported file sizes conflict (235-470 MB for the ONNX files), so check before shipping.
- **Answer-writing model:** I could **not confirm** which small (1-2B) open model writes good **Gujarati**. Cohere's Tiny Aya (3.35B) is
  strong on Gujarati scripts but I could not confirm its weights' licence. Qwen / Gemma / SmolLM small models are candidates.
  Plan: test 2-3 candidates on our own question set (this repo's `CASES` in `tests/assistant/test_rag.py`) before choosing.
- Licences must be checked on each model card before it is bundled.

## Phase 2 - the optional on-device AI (built 19 Dec 2026)

**What it is.** A switch on the Assistant page: *Turn on on-device AI*. After the visitor agrees, their browser downloads
SmolLM2-360M-Instruct (`model_q4f16.onnx`, ~273 MB, once, cached by the browser) and runs it with transformers.js on **WebGPU**.
Nothing is sent to an AI service; the question and the facts stay on that computer. It is **off by default**.

**How it fits the RAG chain.** Retrieval is unchanged. `/api/chat` now also returns `facts` - the retrieved passages as plain English
sentences. The model only *rewords* those facts, in English or Hinglish. Hindi and Gujarati keep the written answers
(`AI_LANGS` in `app.js`), because a 0.5B model is not trustworthy there.

**Safety net (runs in the page, on every model answer).** `aiCheck()` discards the model's text, and the written answer is
shown instead, if: it adds a number that is not in the facts; it uses advice or prediction words (buy, sell, should, recommend,
"will rise" ...); most of its words are not from the facts or the question (invented prose); it uses no number of the top fact
(skipped to a different line); it quotes only one end of a range (price band, 52-week range); it repeats itself or asks a question;
or it is empty, too long or too short. The page says which rule fired. Tested with Node in `tests/test_web.py`, including the
real outputs listed below.

**What I measured (19 Dec 2026, this computer: 8 cores, WebGPU, 8 GB).**
- Qwen2.5-0.5B-Instruct `q4f16`: unusable - one-word outputs ("QUESTION", "FACTOR"). Replaced.
- SmolLM2-360M-Instruct `q4f16`: 8 questions through the whole chain -> 4 shown, 4 refused. Shown and correct: IPO price band,
  top gainers, best fund, a Hinglish gainers question (that one also repeated a question line, now refused). Refused correctly: an
  invented TCS paragraph ("a leading IT consulting firm based in Mumbai"), an echo of the question, a half price band, flipped gainers/losers.
  Time per answer: 3-29 s. Model download: ~273 MB (about 1-2 minutes here; a retry happens on a dropped connection).
- **Honest conclusion:** at this size the model mostly copies the facts back and sometimes invents; the checks make it safe but
  also mean it rarely adds value over the written answer, which is already in the visitor's own language. It stays **optional, off by default,
  and labelled "small model - may be imperfect"**. A bigger model (1.5B+, about 1 GB) would be better but is a heavier download.

**Isolation.** The model runs in `web/static/ai.html`, a hidden same-site frame with its own security policy
(WebAssembly and `huggingface.co`/`*.hf.co` allowed - only there). The main site keeps `script-src 'self'` and no external
connections. The frame answers only messages from its own parent page and holds no tokens, trading screens or saved data.
The runtime is loaded from this site, never from a CDN. Third-party notices: `docs/THIRD_PARTY_AI.md`.

**If it cannot run** (no WebGPU, download fails after 3 tries, or the model is slow/unavailable) the visitor gets the written
answer with a one-line explanation. Nothing else changes.

**Still open**
- Quality was judged on 8 questions by eye, not by an automatic score.
- Gujarati/Hindi wording is off until a small model is shown to be good there.
- The public Vercel showcase has no chat yet: it would need a new `api/chat.py` function (a new endpoint, so it needs your OK) and
  the generated data files packaged with it.
