"""A small read-only web server, standard library only.

Safety rules:
- listens on 127.0.0.1 only (this computer); there is no option to listen elsewhere
- accepts GET and HEAD only - nothing on the site can change data, place orders or move money
- rejects requests whose Host header is not this computer (blocks DNS-rebinding tricks from other sites)
- serves files only from web/static, by exact name - no path tricks
- strict Content-Security-Policy: the page may load only its own files and talk only to this server
"""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from zavix.agents.assistant.cli import answer_text
from zavix.briefing.pipeline import Briefing

from . import WEB_VERSION
from . import viewmodel as vm

ROOT = Path(__file__).resolve().parents[3]
STATIC = ROOT / "web" / "static"
HOST = "127.0.0.1"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
MAX_QUESTION = 300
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
    """All answers the site can give. Pure functions of one reviewed Briefing (computed once at start-up)."""

    def __init__(self, briefing: Briefing, config: dict, paper_db: Path | None = None):
        self.b, self.config, self.paper_db = briefing, config, paper_db

    def get(self, path: str, query: dict[str, list[str]]) -> tuple[int, object]:
        b = self.b
        routes = {
            "/api/health": lambda: {"ok": True, "version": WEB_VERSION},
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
            q = (query.get("q") or [""])[0].strip()[:MAX_QUESTION]
            lang = (query.get("lang") or ["auto"])[0]
            if not q:
                return 400, {"error": "ask a question"}
            if lang not in LANGS:
                return 400, {"error": "unknown language"}
            return 200, {"answer": answer_text(b, q, lang)}
        return 404, {"error": "not found"}


def make_handler(api: Api):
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

        def _refuse(self) -> None:
            self._json(405, {"error": "this site is read-only"})

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse  # noqa: N815

    return Handler


def make_server(api: Api, port: int) -> ThreadingHTTPServer:
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    return ThreadingHTTPServer((HOST, port), make_handler(api))
