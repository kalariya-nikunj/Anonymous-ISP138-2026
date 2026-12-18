# 0003 · Website trading API

Date: 19 Dec 2026 · Status: **accepted by the owner on 19 Dec 2026** - all ten write endpoints, Python's built-in
server (no FastAPI), new practice books start with ₹10,00,000 virtual cash.

One detail settled while building: "Process new prices" advances **one trading day per click**, so several missed
days can be stepped through and checked one by one.

## Goal

From the website (on this computer only): add your real Demat holdings, keep a watchlist, make a practice copy of your holdings with extra virtual cash, and place / approve / cancel **virtual** orders that fill on real end-of-day prices. Nothing ever reaches a real broker, bank or exchange.

## How trading works with end-of-day prices

Prices arrive once a day (Tej HQ, about 18:30 IST). So the website works like an **after-market order (AMO)**:

1. During the day or evening you place a virtual order on yesterday's closing price.
2. After the next trading day's prices arrive, you press **"Process new prices"** (or it runs after a price sync).
3. The order fills - or doesn't - using that day's real open/high/low/close, with the existing cautious rules (gaps through stops, circuit locks, touch-only limits, volume caps, fees). Every fill is labelled MODELLED · END OF DAY.

When a live broker feed is approved later, the same API stays; only the price source and the timing change.

## Proposed endpoints

Reads (no changes to data):

| Endpoint | Gives |
|---|---|
| `GET /api/session` | A random security token for this browser tab (see Safety) |
| `GET /api/books` | Your manual book and practice books with cash, value and "books balance" check |
| `GET /api/orders?book=` | Orders, fills and events of one practice book |
| `GET /api/instruments?q=` | Search instruments you already have, plus NSE symbols with stored prices |

Writes (each one validated, logged, and reconciled afterwards):

| # | Endpoint | Does | Touches |
|---|---|---|---|
| 1 | `POST /api/holdings` | Add a real holding: company (ISIN, NSE symbol, sector) + purchase lot (date, quantity, price, fees). Preview first, then confirm. | your **manual book** (real records) |
| 2 | `POST /api/watchlist`, `POST /api/watchlist/remove` | Add / remove a watched stock | watchlist |
| 3 | `POST /api/paper/books` | New practice book with virtual cash, **or** a clone of your real holdings (+ optional extra virtual cash) | practice books |
| 4 | `POST /api/paper/orders/preview` | Checks an order and estimates cash set aside and fees - **writes nothing** | nothing |
| 5 | `POST /api/paper/orders` | Place a virtual order (market, limit, stop-loss, stop-limit, trailing; day or GTC) | practice book |
| 6 | `POST /api/paper/orders/{id}/approve`, `/cancel` | Approve (approval mode) or cancel | practice book |
| 7 | `POST /api/paper/process` | Process new end-of-day prices up to the latest stored day (the replay clock; never backwards) | practice book |
| 8 | `POST /api/paper/kill-switch` | Cancel every open order and block new ones (or switch it off) | practice book |
| 9 | `POST /api/paper/reset` | Restart one practice book - you must type its name to confirm | that practice book only |
| 10 | `POST /api/prices/sync` | Fetch new end-of-day prices from Tej HQ for your holdings and watchlist, then export them | `data/market.db` (uses the approved Tej HQ connection) |

Not included, on purpose: deleting or editing past holdings (corrections are added as new entries later), real orders of any kind, automatic trading, tax.

## Safety rules for writes

- **This computer only:** the server keeps listening on 127.0.0.1; foreign Host headers are refused (already in place).
- **Other websites can't trigger anything (CSRF protection):** every write needs a secret token that only the Zavix page can read, an `Origin` header of this site, and `Content-Type: application/json`. A page on another website can do none of these. No cookies are used.
- **Duplicate clicks do nothing:** each order carries a request key; sending it twice returns the first order (already in the engine).
- **Manual book protected:** no order can ever target it - refused by the engine and by a database rule (already in place). Adding holdings writes only real records you typed, after a preview.
- **Validation:** every input goes through the existing Pydantic models and engine rules (ISIN check digit, tick size, size limits, stale prices, no short selling, kill switch).
- **Limits:** request bodies capped (32 KB); errors return plain messages without internal details.
- **Audit:** every write is logged with time, endpoint and result; the practice book is reconciled after each write, and a failed check is shown in red.
- **Confirm screens** in the website for adding holdings, placing orders, reset and kill switch.

## Technology choice

- **Recommended: keep Python's built-in server** (no new installs, light on memory). Writes use the same Pydantic validation.
- Alternative: FastAPI (free, from the course list) - nicer automatic docs, but a new dependency and more memory.

## Tests that will prove it

Missing or wrong token → refused; wrong Origin → refused; form-style post → refused; oversized body → refused; other host name → refused; duplicate order → one order; order on the manual book → refused; reset needs the exact name; every write leaves the books reconciled; preview writes nothing; all tests offline.

## Owner decisions needed

1. Approve all ten write endpoints, or only some.
2. Built-in server (recommended) or FastAPI.
3. Starting virtual cash for a new practice book (default ₹10,00,000).
