"""Run the showcase on this computer exactly as Vercel will serve it: static files + /api/run + /api/config.

  .\\.venv\\Scripts\\python showcase\\serve.py            (login via Supabase if SUPABASE_URL/SUPABASE_ANON_KEY are set)
  .\\.venv\\Scripts\\python showcase\\serve.py --dev      (no login needed - this computer only)

Open http://127.0.0.1:8770
"""
import argparse
import mimetypes
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "showcase" / "public"
sys.path.insert(0, str(ROOT / "src"))
from zavix.showcase.service import MAX_BODY, config, run_request  # noqa: E402
import json  # noqa: E402

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self' https://*.supabase.co; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(PUBLIC), **k)

    def end_headers(self):
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/config":
            return self._json(*config())
        if self.path.startswith("/api/"):
            return self._json(405, {"error": "use POST"})
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/run":
            return self._json(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._json(413, {"error": "request too large"})
        raw = self.rfile.read(n)
        self._json(*run_request(self.headers.get("Authorization", ""), self.headers.get("Content-Type", ""), raw))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dev", action="store_true", help="skip login (this computer only)")
    p.add_argument("--port", type=int, default=8770)
    a = p.parse_args()
    if a.dev:
        os.environ["ZAVIX_SHOWCASE_DEV"] = "1"
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("image/svg+xml", ".svg")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Showcase at http://127.0.0.1:{a.port}  ({'dev mode: no login' if a.dev else 'Supabase login'})")
    srv.serve_forever()
