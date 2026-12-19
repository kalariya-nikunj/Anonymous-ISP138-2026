"""Vercel function: POST /api/run - the live agent pipeline on synthetic data (Supabase login required)."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zavix.showcase.service import MAX_BODY, run_request  # noqa: E402


class handler(BaseHTTPRequestHandler):  # noqa: N801 - name required by Vercel
    def _send(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            return self._send(413, {"error": "request too large"})
        raw = self.rfile.read(length) if length else b""
        self._send(*run_request(self.headers.get("Authorization", ""), self.headers.get("Content-Type", ""), raw))

    def do_GET(self):  # noqa: N802
        self._send(405, {"error": "use POST"})
