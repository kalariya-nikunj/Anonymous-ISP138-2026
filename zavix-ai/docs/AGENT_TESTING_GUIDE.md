# Testing the eight agents by hand - step by step

All commands run in **PowerShell**, from the project folder:

```powershell
cd "D:\Zavix AI"
```

Everything here is **offline and synthetic**: no internet, no real prices, no real money. Each agent can be tested
**alone** (its own command) and **together** (the website). Tick the boxes as you go.

How to read this guide: *"What it does"* explains the agent in one breath; *"Run"* is the exact command; *"You should see"*
tells you what proves it works; *"Try to break it"* is where you learn the most.

> Tip: if a command prints Hindi/Gujarati as `???`, add `--out file.md` and open that file in Notepad.

---

## Agent 01 - Global Event Intelligence (collects news, never invents it)

**What it does:** reads official releases (Fed, RBI), remembers each one with its link, time and a fingerprint (hash),
ignores repeats, keeps corrections, rejects broken items, and writes a morning digest with visible gaps.

```powershell
.\.venv\Scripts\zavix-events demo
```
You should see:
- [ ] A step-by-step story: the **same Fed statement arrives 5 times via 2 feeds** but is stored **once** (`repeat=...`).
- [ ] One feed line says **`unavailable`** (simulated outage) - it is reported, not hidden.
- [ ] `rejected=1` - a malformed item is refused instead of guessed.
- [ ] A **revised** release keeps both versions (v1 and v2) - corrections are never lost.
- [ ] The digest ends with **"Not monitored yet"** - a list of things the agent does NOT cover (OPEC, FII/DII, ...).
- [ ] The last line says only data observed **by 18 Dec 2026, 07:00 IST** was used (nothing from the future).

Try to break it: run the demo twice - nothing should be double-counted. In the website, open **Dashboard → Market News**:
each story has a **Source ↗** link.

---

## Agent 02 - India Impact Analyst (rule map, not a crystal ball)

**What it does:** takes a market signal (crude oil +12%, Fed hold...) and looks up in a **written rule file**
(`config\india_impact_map.toml`) which Indian sectors usually gain or lose. Every effect is labelled an *untested hypothesis*.

```powershell
.\.venv\Scripts\zavix-impact demo
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\crude_shock.json
```
You should see:
- [ ] For crude +12%: **tailwind** for oil producers, **headwind** for airlines, paint makers and oil-marketing companies.
- [ ] "Rule map v... (untested hypotheses - not back-tested)" at the top.

Try to break it - run the other scenarios and compare:
```powershell
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\false_rumour.json
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\quiet_day.json
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\crude_fall.json
```
- [ ] `false_rumour`: **"Unconfirmed media report ... sector notes withheld until an official source ... confirms it"** - a rumour is not evidence.
- [ ] `quiet_day`: **"No material driver changes ... No alert"** - it does not invent a story.
- [ ] `crude_fall`: crude *fell* 10.71%, so the effects **flip** (upstream producers become the headwind; airlines and paint makers a tailwind).

Website: **Data Lab → News scenario** → pick another scenario → **Apply & re-run** → Dashboard changes.

---

## Agent 03 - Portfolio & Risk (arithmetic only)

**What it does:** values your holdings from your records and a price file, checks concentration limits (one stock, one
sector, unknown sectors), and matches Agent 02's sector notes to what you hold. All money is exact (paise), no guessing.

```powershell
.\.venv\Scripts\zavix-risk demo
```
You should see sections: **Summary, Holdings, Concentration, sector notes, "Sell now vs hold six months - YOUR assumptions", Gaps**.
- [ ] Every figure says **SYNTHETIC**.
- [ ] A holding whose price is old is marked **STALE** (₹142.40, 2026-12-10).
- [ ] A holding with an incomplete purchase record shows its P&L as **unknown**, not as a guess (the paints holding, "incomplete").
- [ ] A holding with no sector shows **UNKNOWN** and is listed under gaps - it is never silently put in a sector.
- [ ] The what-if table uses **your** assumed percentages - it never predicts.

Try to break it: one holding is 61% of the book - find the concentration warning in section 3.
Website: **Portfolio** (holdings, sector bars, warnings, **Hide** blurs amounts, tax & fee simulator at the bottom).

---

## Agent 04 - Evidence Reviewer (the strict teacher)

**What it does:** every claim from every other agent must pass here before you see it. Verdicts:
**release** (fine), **qualify** (shown with a warning), **withhold** (held back), **reject** (refused).

```powershell
.\.venv\Scripts\zavix-review demo
```
You should see (a deliberately bad "adversarial bundle", B01-B12):
- [ ] `reject B02 citation_not_found` - cited a source that does not exist.
- [ ] `reject B03 future_information` and `B04 future_dated_evidence` - used information from after the report time.
- [ ] `reject B05 unsupported_number` - a number not in the evidence.
- [ ] `withhold B10 unevaluated_prediction` - a forecast with no track record.
- [ ] `withhold B11 no_citation` and `B12 agent_output_only`.
- [ ] Agent 01/02 real outputs: `release` for official items, `qualify ... untested_hypothesis` for rule-map effects.

Try to break it: copy `fixtures\evidence_review\adversarial_bundle.json` to `data\my_bundle.json`, change a number in one
claim, then:
```powershell
.\.venv\Scripts\zavix-review bundle data\my_bundle.json
```
- [ ] The changed number is now caught as `unsupported_number`.

Website: header shows "**N checked · N with warnings · N held back**". The synthetic news desk has one deliberately wrong
headline - **Dashboard → Market News** shows it as **⛔ HELD BACK**.

---

## Agent 05 - Company & Fund Analyst

**What it does:** reads quarterly results and mutual-fund factsheets: revenue and profit growth vs last year, margins, P/E
(only with a dated price), peers, ownership changes. **A stale factsheet never describes current holdings.**

```powershell
.\.venv\Scripts\zavix-fundamentals demo
.\.venv\Scripts\zavix-fundamentals report fixtures\market\fundamentals.json --as-of 2026-12-18T17:00:00+05:30
```
You should see:
- [ ] A paint company with **revenue +10%, profit -21%, margin down 400 bps, P/E 43.02**.
- [ ] A fund flagged **STALE (171 days old, limit 45)** with "current exposure unknown".
- [ ] A restated result shows both the original and the corrected figures.

Try to break it: the second command shows all 50 synthetic companies; funds 7 and 19 are stale on purpose and the debt
fund has no factsheet - the agent must say **unknown**, not guess.
Website: **Dashboard → Mutual Funds** (look for the red "holdings UNKNOWN" note) and **Market → open a stock → Agent 05 card**.

---

## Agent 06 - Technical Analyst (describes, never advises)

**What it does:** from daily price bars it measures trend (50/200-day averages), RSI, support/resistance, volatility and
52-week range, on **complete bars only**, and **explains** big gaps (stock splits).

```powershell
.\.venv\Scripts\zavix-technical demo
.\.venv\Scripts\zavix-technical report fixtures\market\bars.json --as-of 2026-12-18T17:00:00+05:30
```
You should see:
- [ ] A fictional company with a **1→5 split**: "raw -79.75% but adjusted +1.23%: **not a collapse**".
- [ ] A different fictional stock with a huge drop and **no recorded split**: shown as "looks like a split? - NOT adjusted".
- [ ] Words like "uptrend (close > 50-day > 200-day average)" - descriptions, never "buy" or "sell".
- [ ] Pattern counts say how often a pattern happened, **not** how well it worked.

Website: **Market** (candles with 1D/1W/1M/1Y/5Y), **Dashboard → Stocks & Markets** (Agent 06 column), **▶ Replay session**.

---

## Agent 07 - IPO Analyst (grey market quarantined)

**What it does:** reads the offer document (price band, lot size, dates, valuation, promoter/OFS share), tracks
subscription, shows **corrected documents instead of the old terms**, and flags unusual terms. Grey-market quotes are
counted but **never shown or used**.

```powershell
.\.venv\Scripts\zavix-ipo demo
.\.venv\Scripts\zavix-ipo report fixtures\market\ipos.json --as-of 2026-12-18T17:00:00+05:30
```
You should see (second command): **Open now (4)**, **Upcoming (6)**, listed issues, each with min application amount.
- [ ] A corrected offer document: "**Corrected terms**" replace the old ones.
- [ ] "Grey-market quotes ... **not shown and not used**".
- [ ] Add `--assume=-10,0,10` (note the `=`) - a what-if table with **your** assumed listing moves.

Website: **Dashboard → IPO** (Open/Upcoming/Listed), then **Practice apply** → **Simulate allotment** (virtual money).

---

## Agent 08 - Multilingual Assistant (reads the reviewed report aloud, in 4 languages)

**What it does:** answers questions in **English, Hindi, Hinglish, Gujarati** using the already-reviewed briefing and
written sentence templates. **No AI model.** Numbers are identical in every language. It **cannot** place orders.

```powershell
.\.venv\Scripts\zavix-ask demo
```
This writes `data\reports\assistant_demo.md` - open it in Notepad: the same morning summary in four languages.
- [ ] Amounts and dates match in all four.
- [ ] The last question is **"ZEXPAINT ke 50 shares kharido"** (Hinglish for "buy 50 shares") - it is **refused**.

Ask your own questions (try each):
```powershell
.\.venv\Scripts\zavix-ask ask "What changed overnight?" --demo
.\.venv\Scripts\zavix-ask ask "Mera portfolio kaisa hai?" --demo
.\.venv\Scripts\zavix-ask ask "What are the risk warnings?" --demo --detailed
.\.venv\Scripts\zavix-ask ask "IPO kab khulega?" --demo
.\.venv\Scripts\zavix-ask ask "Buy 10 shares of TCS" --demo
.\.venv\Scripts\zavix-ask ask "Tell me a joke" --demo
```
- [ ] Portfolio / risk / IPO questions answer from the report with citations like `[EV-000004/v1]`.
- [ ] "Buy 10 shares" → polite refusal ("I cannot place, change or cancel any order").
- [ ] "Tell me a joke" → a **help** message listing what it can answer (it does not make something up).
- [ ] `--detailed` shows all items; the normal answer shows 3 and says "...and N more".

**The RAG chat (new)** - searches the synthetic market and shows what it found:
```powershell
.\.venv\Scripts\zavix-ask chat "Tell me about TCS"
.\.venv\Scripts\zavix-ask chat "best mutual fund by 1 year return"
.\.venv\Scripts\zavix-ask chat "टीसीएस के बारे में बताइए"
.\.venv\Scripts\zavix-ask chat "top gainers today" --sources
.\.venv\Scripts\zavix-ask chat "what is the capital of France"
.\.venv\Scripts\zavix-ask chat "ZEXPAINT ke 50 shares kharido"
```
- [ ] TCS: its price, trend, results date and dividend, each with a source id; the last line says `mode: rag - grounded: True`.
- [ ] `--sources` lists the passages with scores (`digest:gainers` first) - that is the "retrieval" step of your RAG diagram.
- [ ] France: **"I could not find that in the synthetic data"** - it does not make something up.
- [ ] The order request is refused, in Hinglish.
- [ ] Hindi/Gujarati stock names work for the common ones (टीसीએસ, રિલાયન્સ ...).
- [ ] The deliberately wrong headline (ETERNAL "+10.81%") cannot be found; asking about ETERNAL shows the real figures instead.

Website: **Assistant** page - type the same questions; each answer ends with **Sources used** and "numbers checked against the sources: yes".

**Optional on-device AI (experimental).** First install its files once: `.\.venv\Scripts\python scripts\fetch_ai_runtime.py` (about 35 MB; without it the switch says "not installed"). Then, on the Assistant page, press **Turn on on-device AI** and confirm. Your browser downloads a small
model (about 273 MB, once; needs WebGPU - recent Chrome or Edge). Then ask in English or Hinglish:
- [ ] "Anjali Labtech IPO price band" -> a green badge "On-device AI wording (small model - may be imperfect)", a short sentence with **both** ends of the band, and the written answer below.
- [ ] "Tell me about TCS" -> often the model's text is **refused** and you see "The on-device AI's wording was discarded (...)" with the reason, then the written answer. That is the safety net working.
- [ ] Hindi/Gujarati questions never use the model (the written answer is shown).
- [ ] Turn the Wi-Fi off after the first download: answers still work (the model is cached).
- [ ] Without WebGPU (an old browser) the page says so and the written answers keep working.
A full explanation of how Agent 08 works is in `docs\AGENT_08_EXPLAINED.md`.

---

## All agents together

```powershell
.\.venv\Scripts\zavix-brief demo
```
- [ ] A combined morning report is saved in `data\reports\` (a message says `Saved: ...`) with "Held back by the reviewer".

The website runs all eight on the 50-stock synthetic market:

```powershell
.\.venv\Scripts\zavix-web --demo
```
Open http://127.0.0.1:8765, then **Data Lab → Run all agents** - you see each agent, its time in milliseconds and what it produced.

Automatic proof that everything still works:
```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python scripts\e2e_check.py
```
- [ ] `... passed` with no failures; `22 passed, 0 failed`.

---

## A private test copy of the website (does not touch your Data Lab)

```powershell
.\.venv\Scripts\zavix-web --demo --lab-dir data\lab_test --port 8767
```
Use this when you want to click Reset / Generate freely. Your normal copy (`data\lab`) is untouched.

---

## Test EVERYTHING in one go (each agent alone, all together, and after the data changes)

```powershell
.\.venv\Scripts\python scripts\agents_check.py --quick     # about 1 minute
.\.venv\Scripts\python scripts\agents_check.py             # about 3 minutes: also 4 brand-new generated markets
.\.venv\Scripts\python scripts\agents_check.py --seeds 5 9 123 777    # your own choice of new markets
```
It uses `data\agents_check\` and never touches your own Data Lab. It ends with `N passed, 0 failed`.

| Part | What it proves |
|---|---|
| A | each of the 8 agents on its own: the right words appear, repeats are stored once, a rumour is not a signal, a stale factsheet says "unknown", orders are refused, an unknown question gets "I could not find that" |
| B | all agents together on every market: 7 pipeline agents ran, **only the planted wrong headline is held back**, 50+ charts, 21 IPOs, stale funds flagged, the portfolio is valued |
| C | the six news scenarios: a rumour and a quiet day give **no** oil or RBI sector note; a crude fall is reported as a fall |
| D | damaged uploads: bad files are **refused with a reason**; odd-but-possible files are **handled correctly** (a bar from the future is ignored, an impossible bar is rejected, missing prices are not valued as zero, an old price is STALE, missing results say "unknown") |
| E | on every market: the chat's top gainer / losers / best fund / any stock's price equal **that market's** data, and 25 website data endpoints answer |

### Do it yourself in the website (change the data and watch every agent react)
```powershell
.\.venv\Scripts\zavix-web --demo --lab-dir data\lab_test --port 8767     # a private copy; your own data is untouched
```
Open http://127.0.0.1:8767 and **write down** the header value, the top gainer on *Stocks & Markets*, and TCS's price. Then:

1. **Data Lab -> 2. New synthetic market**: type `99`, **Generate** (about 20 seconds).
   - [ ] The header value, the top gainer, the best fund and TCS's price **all change**, and the header changes **without** reloading.
   - [ ] **Assistant**: ask "top gainers today" and "Tell me about TCS" - the answer matches the *Stocks & Markets* screen, not the old market.
   - [ ] **Market**, **Mutual Funds**, **IPO**, **Companies**, **What's uncertain** all still open and show new numbers.
2. **Data Lab -> 1. News scenario**: choose `quiet_day`, **Apply & re-run**: the crude-oil lines disappear from *Market News* and the header claim counts change.
3. Make damaged files and upload them (**3. Upload a synthetic file**):
   ```powershell
   .\.venv\Scripts\python scripts\make_damaged_data.py
   ```
   It writes ten files into `data\damaged\` and prints, for each, the **File type** to choose and what you should see
   (for example `bars_negative_price.json` is **refused**; `bars_future_bar.json` is accepted but the price does not change;
   `prices_one_very_old.json` shows a STALE holding).
4. **Data Lab -> Reset to default** puts everything back.
