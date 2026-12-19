# Agent 08 - the Multilingual Assistant: how it works

> **Updated 19 Dec 2026: Agent 08 is now also a RAG chatbot.** Questions about a stock, fund, ETF, IPO, news, dates or "top / best"
> are answered by searching the synthetic data (`rag.py`): ingestion -> chunking -> index -> retrieval -> grounded answer, with a
> "Sources used" list and a check that every number comes from those sources. Portfolio-level questions (what changed, my
> portfolio, risk) still use the reviewed sections described below, and order requests are still refused first.
> Design, model research and what is left: `docs\AGENT_08_CHAT_PLAN.md`.

Files: `src/zavix/agents/assistant/` (`language.py`, `answer.py`, `render.py`, `cli.py`) and the sentence templates in
`config/assistant_phrases.toml`. Website route: `GET /api/ask?q=...&lang=auto|en|hi|hinglish|gu`.

## In one sentence
It is a **translator and reader**, not a thinker: it takes a question, works out the language and the topic with simple
keyword rules, collects the matching facts from the **already-reviewed** briefing, and fills in **pre-written sentences** in
that language. **No AI model, no internet, no guessing.**

## The six steps (what happens when you ask a question)

```
your question
  1. detect_language   Gujarati letters? Hindi letters? Hinglish words (kya, mera, kharido...)? else English
  2. detect_intent     keywords, checked in a fixed order: order > ipo > charts > company > impact > risk
                       > uncertain > portfolio > changes > summary > (nothing matched = help)
  3. build_answer      reads the reviewed Briefing (the output of Agents 01-07 after Agent 04's checks)
  4. language-neutral  sections of items: numbers, dates, links and evidence ids are formatted ONCE here
  5. render            picks the language's templates from config/assistant_phrases.toml and fills the {slots}
  6. output            banner + "information as of" + sections + disclaimer, with citations like [EV-000004/v1]
```

### 1. Language (`language.py`)
- Any Gujarati character → Gujarati. Any Devanagari character → Hindi.
- Otherwise, if the Latin-letter question contains a known Hinglish word (`kya, mera, batao, kharido, asar, khabar...`) → Hinglish.
- Otherwise English. You can force one with `--lang` (CLI) or the language box (website).

### 2. Topic (`INTENT_WORDS`)
Ordered list of keywords in all four languages. **Orders are checked first**, so a request like
"ZEXPAINT ke 50 shares kharido" can never be answered as something harmless. Nine topics: `summary, changes, portfolio,
impact, risk, uncertain, company, charts, ipo`. If nothing matches, the answer is a **help** message listing what it can do.
The word *detail / full / vistar / विस्तार / વિગત* switches from the short (3 items) to the full answer.

### 3-4. The facts (`answer.py`)
- It reads only `Briefing` objects already in memory - it cannot open a file, a database, the internet or the trading ledger.
- **Only reviewed claims are shown.** An item appears only if Agent 04's verdict is *release* or *qualify*. *Withhold* and
  *reject* are never shown; the answer just says **"N items held back"**.
- A *qualified* item keeps its warning: caveat codes such as `untested_hypothesis`, `media_only`, `superseded_version`,
  `self_reported` become a ⚠ sentence in your language.
- Sections: What changed (+ market drivers), Portfolio (value, P&L), Impact on my holdings, Risk warnings, Uncertain / gaps,
  Company & fund notes, Charts, IPOs. "Summary" is all of them in a fixed order.
- Money and dates are written once (`₹4,16,756.25`, `2026-12-18 07:00 IST`), so **every language shows identical numbers**.

### 5. The sentences (`render.py` + `assistant_phrases.toml`)
Each language has one table of templates, e.g. `item_value = "Value of priced holdings: {value} ({priced} of {total} priced, prices {mode})."`.
The program fills the `{slots}` with the neutral values. A phrase file with a missing language fails loudly. A test (`tests/assistant/test_assistant.py`) makes
sure every template has the same slots in all four languages, so no translation can drop or change a number.
Text that exists only in English (some company flag lines) is shown **untranslated and labelled `(EN)`** - never machine-translated.

### 6. What is always added
- A **test-data banner** when the data is FIXTURE or SYNTHETIC.
- "Information as of <time> IST" and, if any, "N items held back by the reviewer".
- A closing disclaimer: information only, not advice, no predictions, check the linked sources.

## What it can and cannot do today

| It can | It cannot |
|---|---|
| Answer 9 topics in English, Hindi, Hinglish, Gujarati | Understand free-form language ("is Reliance a good buy?" gets the help text - on purpose) |
| Show 3 items, or everything with "detailed" | Remember earlier questions (every question stands alone) |
| Cite sources and evidence ids | Search the web or answer general knowledge |
| **Refuse every order request** (buy/sell/apply, in 4 languages) | Place, change or cancel anything - not even a practice order |
| Say "held back", "unknown", "stale" instead of hiding it | Give predictions, targets or recommendations |
| Work offline, with no login | Use the practice wallet, watchlists, ETFs, funds or the market screener (it reads only the reviewed briefing) |

## Honest gaps (not built yet)
- Only **keyword** matching: a question phrased in an unusual way falls to "help".
- (Fixed) It now reads the synthetic market, funds, ETFs, IPOs, news, calendar and indices through the RAG search.
- Stock names in Hindi/Gujarati script work only for the ~30 names in `config/chat_glossary.toml` `[alias]`.
- No on-device AI model yet (Phase 2 in `AGENT_08_CHAT_PLAN.md`); answers are the written sentences.
- No voice, no follow-up questions, no other Indian languages.
- Translations were written by the project; they should be reviewed by native speakers before real users see them.

## Try it
```powershell
.\.venv\Scripts\zavix-ask demo
.\.venv\Scripts\zavix-ask ask "What changed overnight?" --demo
.\.venv\Scripts\zavix-ask ask "Mera portfolio kaisa hai?" --demo
.\.venv\Scripts\zavix-ask ask "Buy 10 shares of TCS" --demo
```
