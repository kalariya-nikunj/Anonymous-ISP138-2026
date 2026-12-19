"""HTTP logic for the showcase API (approved by the owner on 19 Dec 2026), shared by Vercel and the local server.

POST /api/run   - runs the pipeline on SYNTHETIC data. Requires a signed-in Supabase user: the access token is
                  checked with Supabase itself (GET {SUPABASE_URL}/auth/v1/user). Body: JSON, at most 4 KB.
GET  /api/config - the PUBLIC Supabase URL and anon key (safe to show: they are meant for browsers; access is
                  controlled by Supabase), so the static pages can sign people in.
Settings come from environment variables: SUPABASE_URL, SUPABASE_ANON_KEY. ZAVIX_SHOWCASE_DEV=1 skips the
login check - only for running on this computer.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .run import InputError, execute

MAX_BODY = 4096


def config() -> tuple[int, dict]:
    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_ANON_KEY", "")
    return 200, {"supabase_url": url, "supabase_anon_key": key, "login_configured": bool(url and key),
                 "dev_mode": os.environ.get("ZAVIX_SHOWCASE_DEV") == "1"}


def verify_user(auth_header: str) -> str | None:
    """Return the signed-in user's id, or None. Asks Supabase itself whether the token is valid."""
    if os.environ.get("ZAVIX_SHOWCASE_DEV") == "1":
        return "local-dev"
    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_ANON_KEY", "")
    if not (url and key and auth_header.startswith("Bearer ")):
        return None
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or not parts.hostname.endswith(".supabase.co"):
        return None
    req = urllib.request.Request(f"https://{parts.hostname}/auth/v1/user",
                                 headers={"apikey": key, "Authorization": auth_header})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310 - https to the configured supabase.co host
            user = json.loads(r.read(100_000))
            return user.get("id")
    except (urllib.error.URLError, ValueError, TimeoutError, OSError):
        return None


def run_request(auth_header: str, content_type: str, raw: bytes) -> tuple[int, dict]:
    if (content_type or "").split(";")[0].strip().lower() != "application/json":
        return 415, {"error": "send JSON"}
    if len(raw) > MAX_BODY:
        return 413, {"error": "request too large"}
    if verify_user(auth_header or "") is None:
        return 401, {"error": "please log in to run the live demo"}
    try:
        body = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(body, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return 400, {"error": "body is not a JSON object"}
    try:
        return 200, execute(body)
    except InputError as exc:
        return 400, {"error": str(exc)}
