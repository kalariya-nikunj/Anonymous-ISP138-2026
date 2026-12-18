"""Optional live retrieval of official feeds. Off unless a source is enabled AND --live is given.

Safety rules: HTTPS only, exact host allow-list (taken from the configured URL),
redirects must stay on that host, a timeout, and a size cap.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import urlsplit

USER_AGENT = "ZavixAI-collector/0.1 (personal research; non-commercial)"
TIMEOUT_SECONDS = 15
MAX_BYTES = 2_000_000


class FetchError(Exception):
    """Raised for any reason a feed could not be retrieved. Callers record it as 'unavailable'."""


Fetcher = Callable[[str], bytes]


def fetch_feed(url: str, *, timeout: float = TIMEOUT_SECONDS, max_bytes: int = MAX_BYTES) -> bytes:
    allowed_host = urlsplit(url).hostname
    if urlsplit(url).scheme != "https" or not allowed_host:
        raise FetchError("only https URLs are allowed")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - scheme checked above
            final = urlsplit(resp.geturl())
            if final.scheme != "https" or final.hostname != allowed_host:
                raise FetchError(f"redirected off the allowed host to {final.hostname}")
            data = resp.read(max_bytes + 1)
    except FetchError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"{type(exc).__name__}: {exc}"[:200]) from exc
    if len(data) > max_bytes:
        raise FetchError(f"feed larger than {max_bytes} bytes")
    return data
