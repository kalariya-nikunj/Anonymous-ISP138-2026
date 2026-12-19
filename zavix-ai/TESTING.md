# Manual test guide - Zavix AI

Run every command from the project folder `D:\Zavix AI` in PowerShell. Tick each box as you go. Everything here uses
**virtual money only**; nothing reaches a broker, bank or exchange.

> **Testing every agent, and what happens when the synthetic data changes?** `scripts\agents_check.py` (see the end of `docs\AGENT_TESTING_GUIDE.md`).
>
> **Testing each agent on its own?** Use `docs\AGENT_TESTING_GUIDE.md` (one section per agent, with the exact commands and what
> you should see). How Agent 08 works: `docs\AGENT_08_EXPLAINED.md`.

> **Optional on-device AI:** run `.\.venv\Scripts\python scripts\fetch_ai_runtime.py` once to install its files (not stored in git).

## 0. Automatic checks first (5 minutes)

```powershell
.\.venv\Scripts\python -m pytest
```
- [ ] Ends with `... passed` and no failures.

```powershell
.\.venv\Scripts\python scripts\e2e_check.py --online
```
- [ ] Ends with `23 passed, 0 failed` (22 without `--online`). (It uses a temporary copy in `data\e2e\`, never your records. `--online` fetches
      real end-of-day prices from Tej HQ; leave it out to stay offline.)

## 1. Demo website (fictional data)

```powershell
.\.venv\Scripts\zavix-web --demo
```
Open http://127.0.0.1:8765 in your browser.

- [ ] Top-left badge says **TEST DATA**; a yellow banner says the data is fictional.
- [ ] **Dashboard**: four tabs work; releases have **Source ↗** links; IPO tab shows Open / Upcoming / Listed cards and
      says grey-market quotes are not shown.
- [ ] **Market**: candlestick chart draws; switch between the two stocks.
- [ ] **Portfolio**: holdings table, sector bars, warnings; **Hide** blurs every amount.
- [ ] **Trade**: pick a stock, type a quantity, **Check order…** shows what will be set aside; **Place order**;
      **Process next trading day** shows a FILLED line; Positions and Fills update; "Books balance: yes".
- [ ] Try a **sell of more shares than you own** → refused with a plain reason.
- [ ] **Kill switch** cancels open orders and blocks new ones; turn it off again.
- [ ] **Reset this book…** refuses a wrong name and works with the exact name (`PAPER-1`).
- [ ] **Assistant**: try the Hindi, Hinglish and Gujarati chips (amounts identical in every language); **Buy 10 shares**
      is refused.
- [ ] Narrow the browser window (phone width): the menu and pages still fit.

Stop the site with **Ctrl+C**.

## 2. Your real holdings (end-of-day prices)

```powershell
.\.venv\Scripts\zavix-web
```
Open http://127.0.0.1:8765.

- [ ] Badge says **END OF DAY PRICES** (never "live"); Portfolio says no portfolio yet.
- [ ] **Portfolio → Add a real holding**: ISIN and NSE symbol from your contract note, quantity, buy price, charges,
      date → **Check and save…** shows the cost → **Save**. A wrong ISIN or a future date is refused.
- [ ] **Fetch end-of-day prices (Tej HQ)** → each stock shows `ok, latest <date>`.
- [ ] Reload: value and P&L use the latest trading day's closing prices with their date.
- [ ] **Trade → Copy of my real holdings** creates `CLONE-1` at your real cost, plus the virtual cash you type.
- [ ] Place a virtual order. **Process new prices** says "No new prices yet" until the next trading day's prices are
      fetched (after about 18:30 IST); then it fills on that day's prices.
- [ ] Your real-holdings record never changes when you trade in the copy.

Evening routine (by hand; not scheduled):
```powershell
powershell -ExecutionPolicy Bypass -File scripts\evening_prices.ps1
```

## 3. Exports, backups and command-line tools

```powershell
.\.venv\Scripts\zavix-paper --db data\portfolio.db --bars data\market\bars_eod.json export CLONE-1
```
```powershell
.\.venv\Scripts\zavix-paper --db data\portfolio.db export --holdings
```
- [ ] CSV files appear in `data\exports\` and open in Excel with ₹ amounts.

```powershell
.\.venv\Scripts\zavix-paper --db data\portfolio.db backup
```
- [ ] A backup appears in `data\backups\` (not encrypted - keep it on this computer).

Each agent on its own (fictional data): `zavix-events demo`, `zavix-impact demo`, `zavix-risk demo`, `zavix-review demo`,
`zavix-fundamentals demo`, `zavix-technical demo`, `zavix-ipo demo`, `zavix-ask demo`, `zavix-brief demo`,
`zavix-paper demo` (prefix each with `.\.venv\Scripts\`). Reports are saved in `data\reports\`.

## What is NOT included yet (needs your decision)

- Live, second-by-second prices: needs your broker's market-data API (e.g. Kotak Neo or 5paisa) and your approval.
- Editing or deleting a saved holding from the website: needs new website endpoints (your approval first).
- Automatic evening price updates: needs a Windows scheduled task (your approval first).
- Practice IPO applications, tax calculations, encrypted backups.
