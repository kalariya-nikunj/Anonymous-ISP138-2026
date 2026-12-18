"""Start the local website.

  .\\.venv\\Scripts\\zavix-web --demo
  .\\.venv\\Scripts\\zavix-web --events-db data\\event_intel.db

Then open http://127.0.0.1:8765 in your browser. Stop with Ctrl+C.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso
from zavix.briefing import cli as briefing_cli
from zavix.briefing.pipeline import BriefingInputs, run

from zavix.paper.cli import DEMO_DB as PAPER_DEMO_DB

from .server import HOST, Api, make_server
from .viewmodel import load_web_config


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-web", description="Local read-only website (this computer only)")
    p.add_argument("--demo", action="store_true", help="fixture briefing with the synthetic portfolio")
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--as-of", default=None)
    p.add_argument("--events-db", type=Path, default=briefing_cli.LIVE_EVENTS_DB)
    p.add_argument("--signals", type=Path, action="append")
    p.add_argument("--portfolio-db", type=Path, default=None)
    p.add_argument("--book", default=None)
    p.add_argument("--prices", type=Path, default=None)
    p.add_argument("--fundamentals", type=Path, default=None)
    p.add_argument("--bars", type=Path, default=None)
    p.add_argument("--ipos", type=Path, default=None)
    p.add_argument("--paper-db", type=Path, default=None, help="database with paper books (default: same as --portfolio-db)")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = build_parser().parse_args(argv)
    config = load_web_config()
    port = a.port or int(config.get("port", 8765))
    print("Preparing the briefing (all agents, reviewed)...")
    if a.demo:
        b = briefing_cli.build_demo_briefing()
    else:
        as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
        b = run(BriefingInputs(as_of=as_of, events_db=a.events_db, signal_files=a.signals or [],
                               portfolio_db=a.portfolio_db, book=a.book, prices=a.prices,
                               fundamentals=a.fundamentals, bars=a.bars, ipos=a.ipos))
    paper_db = a.paper_db or (PAPER_DEMO_DB if a.demo else a.portfolio_db)
    server = make_server(Api(b, config, paper_db), port)
    print(f"Zavix AI is running at http://{HOST}:{port}  (this computer only; Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
