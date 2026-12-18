"""Read-only client for Tej HQ's keyless endpoints.

Safety rules (same as the Fed/ECB collector): HTTPS to api.tejhq.dev only, redirects must stay on that host,
a timeout, a size cap, a pause between calls (Tej HQ's keyless limit is 5 requests per 10 seconds),
symbols checked against Tej HQ's own pattern before any request, nothing about the user is sent.
Numbers are read as exact Decimals, never floats.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from urllib.parse import quote, urlencode, urlsplit

from pydantic import BaseModel, Field

BASE = "https://api.tejhq.dev"
HOST = "api.tejhq.dev"
USER_AGENT = "ZavixAI/0.1 (personal research tool)"
TIMEOUT = 20
MAX_BYTES = 5_000_000
MIN_GAP_SECONDS = 2.1  # keyless limit: 5 requests per 10 seconds
SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9\-&]{0,29}$")


class TejError(Exception):
    """Any reason a request could not be answered. Callers record it; stored prices stay usable."""

    def __init__(self, message: str, code: str = "unavailable"):
        super().__init__(message)
        self.code = code


class OHLCVRow(BaseModel):
    date: date
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    last: Decimal | None = None
    prev_close: Decimal | None = None
    volume: int = Field(ge=0)
    turnover: Decimal | None = None
    trades: int | None = None


class ActionRow(BaseModel):
    exchange: str
    symbol: str
    isin: str = ""
    company: str = ""
    ex_date: date
    record_date: date | None = None
    type: str
    ratio_num: int | None = None
    ratio_den: int | None = None
    cash_amount: Decimal | None = None
    face_value_from: Decimal | None = None
    face_value_to: Decimal | None = None
    raw_subject: str = ""


Fetcher = Callable[[str], bytes]


def http_get(url: str) -> bytes:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != HOST:
        raise TejError("only https://api.tejhq.dev is allowed", "refused")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - scheme and host checked
            final = urlsplit(resp.geturl())
            if final.scheme != "https" or final.hostname != HOST:
                raise TejError(f"redirected off the allowed host to {final.hostname}", "refused")
            data = resp.read(MAX_BYTES + 1)
    except TejError:
        raise
    except urllib.error.HTTPError as exc:
        body = exc.read(20_000)
        try:
            err = json.loads(body)
            raise TejError(f"{err.get('error', exc.code)}: {err.get('message', '')}"[:200], str(err.get("error", exc.code)))
        except (ValueError, AttributeError):
            raise TejError(f"HTTP {exc.code}", f"http_{exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TejError(f"{type(exc).__name__}: {exc}"[:200]) from exc
    if len(data) > MAX_BYTES:
        raise TejError("response larger than the size cap", "too_large")
    return data


class Client:
    def __init__(self, fetcher: Fetcher = http_get, sleeper: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic):
        self.fetcher, self.sleeper, self.clock = fetcher, sleeper, clock
        self._last: float | None = None
        self.calls = 0

    def _get(self, path: str, params: dict | None = None) -> dict:
        if self._last is not None:
            wait = MIN_GAP_SECONDS - (self.clock() - self._last)
            if wait > 0:
                self.sleeper(wait)
        url = BASE + path + (("?" + urlencode(params)) if params else "")
        try:
            raw = self.fetcher(url)
        finally:
            self._last = self.clock()
            self.calls += 1
        try:
            doc = json.loads(raw, parse_float=Decimal)
        except ValueError as exc:
            raise TejError("answer was not valid JSON", "bad_response") from exc
        if not isinstance(doc, dict) or "data" not in doc or not isinstance(doc["data"], list):
            raise TejError("answer did not have the documented shape", "bad_response")
        return doc

    @staticmethod
    def _symbol(symbol: str) -> str:
        s = symbol.strip().upper()
        if not SYMBOL.match(s):
            raise TejError(f"{symbol!r} is not a valid exchange symbol", "invalid_symbol")
        return s

    def ohlcv(self, exchange: str, symbol: str, start: date, end: date) -> list[OHLCVRow]:
        if exchange.lower() not in ("nse", "bse"):
            raise TejError("exchange must be NSE or BSE", "invalid_exchange")
        doc = self._get(f"/v1/ohlcv/{exchange.lower()}/{quote(self._symbol(symbol))}",
                        {"from": start.isoformat(), "to": end.isoformat()})
        return [OHLCVRow(**row) for row in doc["data"]]

    def actions(self, symbol: str) -> list[ActionRow]:
        doc = self._get(f"/v1/actions/{quote(self._symbol(symbol))}")
        return [ActionRow(**row) for row in doc["data"]]
