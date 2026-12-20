"""Vercel adapter for the same synthetic market API served by zavix-web --demo.

Supabase Auth establishes identity, Postgres enforces row ownership. Only
server-signed state can reach SQLite. A conditional update detects concurrent edits.
"""
from __future__ import annotations

import base64
import gzip
import hmac
import io
import json
import os
import sys
import tempfile
import threading
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zavix.lab import FILES, MARKET_FIXTURES, Lab
from zavix.web.actions import Workspace
from zavix.web.server import Api, MAX_BODY, MAX_UPLOAD

ENDPOINT = "/functions/v1/zavix-workspace"
MAX_ARCHIVE = 12 * 1024 * 1024
MAX_JSON = 4 * MAX_ARCHIVE // 3 + 65536
ALLOWED = set(FILES.values()) | {"lab.json", "portfolio.db"}
INITIAL = ("overview", "market", "indices", "search", "funds", "etfs", "briefing", "lab", "books")


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Store:
    def __init__(self, bearer):
        self.url = os.environ["SUPABASE_URL"].strip().rstrip("/")
        self.key = os.environ["SUPABASE_ANON_KEY"].strip()
        if not bearer.startswith("Bearer ") or len(bearer) > 8192:
            raise RequestError(401, "Please sign in to open your workspace.")
        if not self.url.startswith("https://") or not self.url.endswith(".supabase.co"):
            raise RuntimeError("Invalid Supabase configuration")
        self.bearer = bearer
        self.signing_key = bytes.fromhex(os.environ["ZAVIX_STATE_KEY"].strip())
        if len(self.signing_key) != 32:
            raise RuntimeError("Workspace key missing")
        self.updated = None

    def request(self, method="GET", data=None):
        headers = {"apikey": self.key, "Authorization": self.bearer, "Accept": "application/json"}
        raw = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            raw = json.dumps(data, separators=(",", ":")).encode()
        req = urllib.request.Request(self.url + ENDPOINT, headers=headers, method=method, data=raw)
        try:
            with urllib.request.urlopen(req, timeout=18) as res:
                result = res.read(MAX_JSON + 1)
            if len(result) > MAX_JSON:
                raise RequestError(413, "Your saved dataset is too large.")
            return json.loads(result)
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise RequestError(401, "Your session expired. Sign in again.") from None
            if exc.code == 413:
                raise RequestError(413, "Your dataset is too large to save. Try a smaller file.") from None
            if exc.code == 409:
                raise RequestError(409, "Your workspace changed in another tab. Refresh and try again.") from None
            print(f"Supabase {method} {exc.code}", file=sys.stderr)
            raise RequestError(502, "Could not access your saved workspace. Please try again.") from None
        except (urllib.error.URLError, TimeoutError):
            raise RequestError(503, "Could not reach Supabase. Please try again.") from None

    def signature(self, snapshot):
        return hmac.digest(self.signing_key, b"zavix:v1:" + self.uid.encode() + b":" + snapshot, "sha256").hex()

    def load(self):
        workspace = self.request()
        self.uid = str(UUID(workspace["user_id"]))
        row = workspace["row"]
        if row is None:
            return b""
        self.updated = row["updated_at"]
        data = row["payload"]
        # Older Edge Function versions stored the JSON envelope as a JSON
        # string scalar. Preserve those saved workspaces while accepting the
        # object form written by the corrected function below.
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (TypeError, ValueError):
                raise RequestError(422, "Saved workspace format is invalid. No changes were made.") from None
        if not isinstance(data, dict) or not isinstance(data.get("snapshot"), str):
            raise RequestError(422, "Saved workspace format is invalid. No changes were made.")
        snapshot = base64.b64decode(data["snapshot"], validate=True)
        if data["version"] != 1 or not hmac.compare_digest(data["signature"], self.signature(snapshot)):
            raise RequestError(422, "Saved workspace integrity check failed. No changes were made.")
        return snapshot

    def save(self, lab):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as saved:
            for name in sorted(ALLOWED):
                source = lab.dir / name
                fixture = MARKET_FIXTURES / name
                # The original dataset already ships in the Vercel bundle.
                if fixture.is_file() and source.read_bytes() == fixture.read_bytes():
                    continue
                saved.write(source, name)
        snapshot = buffer.getvalue()
        if len(snapshot) > MAX_ARCHIVE:
            raise RequestError(413, "Your dataset is too large to save. Try a smaller file.")
        data = {"payload": {"version": 1, "snapshot": base64.b64encode(snapshot).decode(),
                            "signature": self.signature(snapshot)},
                "expected": self.updated}
        result = self.request("POST", data)
        if result["user_id"] != self.uid or result["row"]["user_id"] != self.uid:
            raise RequestError(409, "Your workspace changed. Refresh and try again.")


def build_api(root, snapshot):
    lab = Lab(root)
    if snapshot:
        with zipfile.ZipFile(io.BytesIO(snapshot)) as saved:
            for item in saved.infolist():
                if item.filename not in ALLOWED:
                    raise ValueError("Unexpected archive member")
                (root / item.filename).write_bytes(saved.read(item))
    db = lab.portfolio_db()
    api = Api(lab.briefing(), {}, paper_db=db, rebuild=lab.briefing)
    api.lab = lab
    api.attach(Workspace(db, lab.path("bars"), demo=True, refresh=api.refresh))
    # Initialize starter IPO applications consistently, including on a first POST.
    api.get("/api/ipo/applications", {})
    return api


@lru_cache(maxsize=3)
def read_workspace(uid, snapshot):
    # On a warm worker reuse reviewed results only for the same user and
    # identical verified database bytes. Never retain a bearer token.
    tmp = tempfile.TemporaryDirectory(prefix="zavix-view-")
    return tmp, build_api(Path(tmp.name), snapshot), threading.Lock()


def dispatch(store, path, query, body):
    snapshot = store.load()
    if body is None or path == "/api/chat":
        directory, api, lock = read_workspace(store.uid, snapshot)
        with lock:
            if body is not None:
                return api.chat(body)
            status, result = api.get(path, query)
            if path == "/api/session":
                result["initial"] = {"/api/" + name: api.get("/api/" + name, {})[1] for name in INITIAL}
            return status, result
    # Mutations use independent copies. Discard the entire copy on conflict or error.
    with tempfile.TemporaryDirectory(prefix="zavix-") as tmp:
        api = build_api(Path(tmp), snapshot)
        if path == "/api/lab/run":
            return 200, {"message": "All eight agents re-run", "steps": api.lab.last_steps, "run_ms": api.lab.last_run_ms}
        status, result = api.post(path, body)
        if status >= 400:
            return status, result
        preview = path == "/api/paper/orders/preview" or (path == "/api/holdings" and body.get("preview", True))
        if not preview:
            store.save(api.lab)
        return status, result


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def log_message(self, *args):
        pass

    def _body(self, path):
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise RequestError(415, "Send JSON.")
        limit = MAX_UPLOAD if path == "/api/lab/upload" else MAX_BODY
        try:
            length = int(self.headers.get("Content-Length") or "0")
            if not 0 < length <= limit:
                raise RequestError(413, "Missing or oversized request.")
            raw = self.rfile.read(length)
            if self.headers.get("X-Zavix-Compression") == "gzip":
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
                    raw = compressed.read(limit + 1)
                if len(raw) > limit:
                    raise RequestError(413, "Dataset exceeds the 12 MB limit.")
            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ValueError
            return body
        except (ValueError, EOFError, OSError, RecursionError):
            raise RequestError(400, "Invalid JSON request.") from None

    def _serve(self):
        target = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(target.query, max_num_fields=32)
        route = query.pop("route", [""])[0].lstrip("/")
        path = "/api/" + route if route else target.path
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            raise RequestError(401, "Sign in to open your workspace.")
        body = self._body(path) if self.command == "POST" else None
        return dispatch(Store(auth), path, query, body)

    def do_GET(self):
        try:
            status, data = self._serve()
        except RequestError as exc:
            status, data = exc.status, {"error": str(exc)}
        except Exception as exc:
            # Never log bearer tokens, account data, uploaded files or chat text.
            frames = traceback.extract_tb(exc.__traceback__)[-5:]
            location = " > ".join(f"{Path(frame.filename).name}:{frame.lineno}:{frame.name}" for frame in frames)
            print(f"Workspace request failed: {type(exc).__name__} at {location}", file=sys.stderr)
            status, data = 500, {"error": "Could not complete the workspace request. Reload and try again."}
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_POST = do_GET
