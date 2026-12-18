"""End-of-day market prices from Tej HQ (https://tejhq.dev), approved by the owner on 19 Dec 2026.

Tej HQ republishes NSE/BSE public bhavcopy files (end of day only, refreshed 18:30 IST with a 21:30 retry).
Its terms allow personal paper trading and private dashboards; publishing the raw data is not allowed, so
real prices are stored only under data/ (never uploaded) and tests use made-up responses.
Every price is labelled END OF DAY with its date - never LIVE.
"""

PRICES_VERSION = "0.1.0"
SOURCE = "tejhq"
MODE = "END OF DAY"
