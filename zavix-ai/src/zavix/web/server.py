"""A small local web server, standard library only.

Safety rules:
- listens on 127.0.0.1 only (this computer); there is no option to listen elsewhere
- rejects requests whose Host header is not this computer (blocks DNS-rebinding tricks from other sites)
- serves files only from web/static, by exact name - no path tricks
- strict Content-Security-Policy: the page may load only its own files and talk only to this server
- writes (decision 0003, approved by the owner) are POST only and need ALL of: this site's Origin, a JSON body
  (Content-Type application/json, at most 32 KB) and the secret per-start token from /api/session in the
  X-Zavix-Token header. A page on another website can't read that token or send that header, so it can't
  change anything here (CSRF protection). PUT, DELETE, PATCH and OPTIONS are refused.
- nothing here talks to a broker: every order is virtual
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from zavix.agents.assistant.cli import answer_text
from zavix.briefing.pipeline import Briefing

from . import WEB_VERSION
from . import viewmodel as vm
from .actions import WriteError, Workspace

ROOT = Path(__file__).resolve().parents[3]
STATIC = ROOT / "web" / "static"
HOST = "127.0.0.1"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
MAX_QUESTION = 300
MAX_BODY = 32 * 1024
DRAIN_LIMIT = 1024 * 1024  # bodies up to this are read and refused cleanly; bigger ones close the connection
LANGS = {"auto", "en", "hi", "hinglish", "gu"}

SECURITY_HEADERS = {
    "Content-Security-Policy": ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                "connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'; "
                                "frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}


class Api:
    """Answers for the site. Reads come from one reviewed Briefing (rebuilt after a change) and the workspace."""

    def __init__(self, briefing: Briefing, config: dict, paper_db: Path | None = None,
                 workspace: Workspace | None = None, rebuild: Callable[[], Briefing] | None = None):
        self.b, self.config, self.paper_db = briefing, config, paper_db
        self.workspace, self.rebuild = workspace, rebuild
        self.token = secrets.token_urlsafe(32)  # new on every start; only this site's own page can read it
        self._rebuild_lock = threading.Lock()

    def refresh(self) -> None:
        """After a change to holdings or the watchlist, rebuild the reviewed briefing so every page agrees."""
        if self.rebuild:
            with self._rebuild_lock:
                self.b = self.rebuild()

    def get(self, path: str, query: dict[str, list[str]]) -> tuple[int, object]:
        b = self.b
        one = lambda name, default="": (query.get(name) or [default])[0]  # noqa: E731
        routes = {
            "/api/health": lambda: {"ok": True, "version": WEB_VERSION, "can_write": self.workspace is not None},
            "/api/session": lambda: {"token": self.token, "can_write": self.workspace is not None},
            "/api/overview": lambda: vm.overview(b, self.config),
            "/api/briefing": lambda: vm.briefing(b),
            "/api/portfolio": lambda: vm.portfolio(b),
            "/api/companies": lambda: {"items": vm.claims(b, "A05:", "A05F:"), "has_data": b.fundamentals is not None},
            "/api/charts": lambda: {"items": vm.charts_index(b)},
            "/api/ipos": lambda: vm.ipos(b),
            "/api/uncertain": lambda: vm.uncertain(b),
            "/api/search": lambda: {"items": vm.search_index(b)},
            "/api/paper": lambda: vm.paper(self.paper_db, b.inputs.bars),
        }
        if path in routes:
            return 200, routes[path]()
        if path.startswith("/api/charts/"):
            data = vm.chart(b, path.removeprefix("/api/charts/"))
            return (200, data) if data else (404, {"error": "no chart for that instrument"})
        if path == "/api/ask":
            q = one("q").strip()[:MAX_QUESTION]
            lang = one("lang", "auto")
            if not q:
                return 400, {"error": "ask a question"}
            if lang not in LANGS:
                return 400, {"error": "unknown language"}
            return 200, {"answer": answer_text(b, q, lang)}
        if path in ("/api/books", "/api/orders", "/api/instruments"):
            if self.workspace is None:
                return 404, {"error": "trading screens are off (no workspace)"}
            try:
                if path == "/api/books":
                    return 200, self.workspace.books()
                if path == "/api/orders":
                    return 200, self.workspace.orders(one("book"))
                return 200, self.workspace.instruments(one("q")[:60])
            except WriteError as exc:
                return exc.status, {"error": str(exc)}
        return 404, {"error": "not found"}

    def post(self, path: str, body: dict) -> tuple[int, object]:
        if self.workspace is None:
            return 404, {"error": "this site was started read-only"}
        try:
            return 200, self.workspace.post(path, body)
        except WriteError as exc:
            return exc.status, {"error": str(exc)}


def make_handler(api: Api, port_ref: list[int]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ZavixLocal"
        sys_version = ""

        def log_message(self, fmt, *args):  # quiet console; no request details are stored
            pass

        def _send(self, status: int, body: bytes, content_type: str, cache: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, data: object) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
            return host in ALLOWED_HOSTS

        def do_GET(self) -> None:  # noqa: N802 - name required by BaseHTTPRequestHandler
            if not self._host_ok():
                return self._json(403, {"error": "this site only answers requests for this computer"})
            parts = urlsplit(self.path)
            if parts.path.startswith("/api/"):
                try:
                    status, data = api.get(parts.path, parse_qs(parts.query))
                except Exception:  # never leak internals to the page
                    status, data = 500, {"error": "internal error - see the console"}
                return self._json(status, data)
            name = "index.html" if parts.path in ("/", "/index.html") else parts.path.lstrip("/")
            file = (STATIC / name).resolve()
            if file.parent != STATIC.resolve() or not file.is_file():
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript",):
                ctype += "; charset=utf-8"
            self._send(200, file.read_bytes(), ctype)

        def do_HEAD(self) -> None:  # noqa: N802
            self.do_GET()

        def do_POST(self) -> None:  # noqa: N802
            # Read (a bounded amount of) the body first, so a refusal is always delivered cleanly.
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                length = -1
            if length < 0 or length > DRAIN_LIMIT:
                self.close_connection = True
                return self._json(413, {"error": "request body missing or too large"})
            raw = self.rfile.read(length) if length else b""
            if not self._host_ok():
                return self._json(403, {"error": "this site only answers requests for this computer"})
            port = port_ref[0]
            if self.headers.get("Origin") not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self._json(403, {"error": "changes are only accepted from this site's own page"})
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                return self._json(415, {"error": "changes must be sent as JSON"})
            if not hmac.compare_digest(self.headers.get("X-Zavix-Token") or "", api.token):
                return self._json(403, {"error": "missing or wrong page token - reload the page"})
            if length == 0 or length > MAX_BODY:
                return self._json(413, {"error": "request body missing or too large"})
            try:
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return self._json(400, {"error": "body is not valid JSON"})
            if not isinstance(body, dict):
                return self._json(400, {"error": "body must be a JSON object"})
            try:
                status, data = api.post(urlsplit(self.path).path, body)
            except Exception:  # never leak internals to the page
                status, data = 500, {"error": "internal error - nothing was confirmed; see the console"}
            return self._json(status, data)

        def _refuse(self) -> None:
            self._json(405, {"error": "method not allowed"})

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse  # noqa: N815

    return Handler


def make_server(api: Api, port: int) -> ThreadingHTTPServer:
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    port_ref = [port]
    srv = ThreadingHTTPServer((HOST, port), make_handler(api, port_ref))
    port_ref[0] = srv.server_address[1]  # the real port, also when 0 asked for "any free port"
    return srv
