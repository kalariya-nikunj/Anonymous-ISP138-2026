# 0002 · Local website: standard-library server and plain JavaScript (for now)

Date: 18 Dec 2026 · Status: accepted (pending owner review)

## Context

The blueprint suggests FastAPI, then React + TypeScript + Vite with the prototype's CSS. The first site is read-only, the laptop had about 0.4 GB of free memory, and the project must stay ₹0 with no unnecessary installs.

## Decision

- **Server:** Python's built-in `http.server` (threaded), bound to `127.0.0.1` only, GET/HEAD only, Host-header check (DNS-rebinding protection), files served only from `web/static` by exact name, strict Content-Security-Policy (`script-src 'self'`, `connect-src 'self'`, no outside resources), `no-store` on API answers, no cookies.
- **Design:** `web/static/prototype.css` is the prototype's stylesheet copied unchanged (a test compares it line by line). New pieces go in `app.css`, using the prototype's colour variables.
- **Front end:** one plain JavaScript file. Every value is inserted as text (no `innerHTML`), no inline handlers, nothing in `localStorage` or cookies. Charts are SVG drawn from reviewed daily bars - no chart library (Lightweight Charts would need a licence/attribution check first).
- **Data:** the reviewed briefing is computed once at start-up; all money and percentages are formatted in Python, so the browser never calculates an amount.

## When to revisit

Milestone 4 (paper trading) needs write requests (orders, approvals). At that point: add FastAPI for validated POST endpoints with CSRF protection, or keep the standard library with an explicit token - decide then. React/Vite only if the page logic outgrows one file.
