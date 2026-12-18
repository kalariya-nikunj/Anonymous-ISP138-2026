"""Command line for Agent 08.

  .\\.venv\\Scripts\\zavix-ask demo
  .\\.venv\\Scripts\\zavix-ask ask "Mera portfolio kaisa hai?" --demo
  .\\.venv\\Scripts\\zavix-ask ask "What changed overnight? detailed" --events-db data\\event_intel.db

Indian scripts may not display in older PowerShell windows; use --out and open the file in Notepad.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, parse_utc_iso
from zavix.briefing import cli as briefing_cli
from zavix.briefing.pipeline import BriefingInputs, run

from . import LANGUAGES
from .answer import build_answer
from .language import detect_intent, detect_language, wants_detail
from .render import render

REPORTS = briefing_cli.REPORTS
DEMO_QUESTIONS = [
    ("en", "Give me the morning summary"),
    ("hi", "आज का सारांश बताइए"),
    ("hinglish", "Aaj ka saar batao, sab kuch"),
    ("gu", "આજનો સારાંશ આપો"),
    ("hinglish", "ZEXPAINT ke 50 shares kharido"),
]


def answer_text(briefing, question: str, lang: str = "auto", detailed: bool | None = None) -> str:
    language = detect_language(question) if lang == "auto" else lang
    intent = detect_intent(question)
    detail = wants_detail(question) if detailed is None else detailed
    return render(build_answer(briefing, intent), language, detail)


def _briefing(a):
    if a.demo:
        return briefing_cli.build_demo_briefing()
    as_of = parse_utc_iso(a.as_of) if a.as_of else datetime.now(IST)
    return run(BriefingInputs(as_of=as_of, events_db=a.events_db, signal_files=a.signals or [],
                              portfolio_db=a.portfolio_db, book=a.book, prices=a.prices))


def _emit(text: str, out: Path | None) -> None:
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Written to {out}")
    else:
        sys.stdout.write(text + "\n")


def cmd_ask(a) -> int:
    _emit(answer_text(_briefing(a), a.question, a.lang, True if a.detailed else None), a.out)
    return 0


def cmd_demo(a) -> int:
    b = briefing_cli.build_demo_briefing()
    parts = []
    for lang, q in DEMO_QUESTIONS:
        parts.append(f"# Q ({lang}): {q}\n\n" + answer_text(b, q, "auto", a.detailed))
    _emit("\n\n---\n\n".join(parts), a.out or REPORTS / "assistant_demo.md")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-ask", description="Agent 08 - multilingual assistant (read-only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("ask", help="ask one question")
    c.add_argument("question")
    c.add_argument("--lang", choices=("auto",) + LANGUAGES, default="auto")
    c.add_argument("--detailed", action="store_true")
    c.add_argument("--demo", action="store_true", help="use the fixture briefing and synthetic portfolio")
    c.add_argument("--as-of", default=None)
    c.add_argument("--events-db", type=Path, default=briefing_cli.LIVE_EVENTS_DB)
    c.add_argument("--signals", type=Path, action="append")
    c.add_argument("--portfolio-db", type=Path, default=None)
    c.add_argument("--book", default=None)
    c.add_argument("--prices", type=Path, default=None)
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_ask)
    c = sub.add_parser("demo", help="the same summary in four languages, plus an order request")
    c.add_argument("--detailed", action="store_true")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
