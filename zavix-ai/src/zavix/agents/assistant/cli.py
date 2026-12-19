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


PORTFOLIO_LEVEL = {"changes", "portfolio", "impact", "risk", "uncertain", "summary"}


def chat_reply(index, briefing, question: str, lang: str = "auto", detailed: bool | None = None):
    """The chat's routing. Orders are refused first. A question that names a stock, fund, ETF or IPO, or asks about the
    market in general, goes to the RAG search; portfolio-level questions (what changed, my portfolio, risk...) keep the
    reviewed section answers. If the search finds nothing, the older keyword answer is tried before giving up."""
    from . import rag
    intent = detect_intent(question)
    detail = wants_detail(question) if detailed is None else detailed
    if intent == "order":
        return rag.ChatReply(answer_text(briefing, question, lang, detail), detect_language(question) if lang == "auto" else lang,
                             "refused", True, [])
    if intent in PORTFOLIO_LEVEL and not index.named(question):
        return rag.ChatReply(answer_text(briefing, question, lang, detail), detect_language(question) if lang == "auto" else lang,
                             "briefing", True, [])
    reply = rag.answer(index, briefing, question, lang, detail)
    if reply.mode == "none" and intent != "help":
        return rag.ChatReply(answer_text(briefing, question, lang, detail), reply.language, "briefing", True, [])
    return reply


def _lab_briefing(a):
    from zavix.lab import Lab
    lab = Lab(a.lab_dir) if a.lab_dir else Lab()
    return lab, lab.briefing()


def cmd_chat(a) -> int:
    from . import rag
    lab, b = _lab_briefing(a)
    index = rag.Index(rag.build_chunks(lab.path, b))
    if a.sources:
        for x in rag.passages(index, a.question):
            print(f"{x['score']:7.2f}  {x['id']:28} {x['kind']:7} {x['verdict']:8} {x['citation']}")
        return 0
    r = chat_reply(index, b, a.question, a.lang, True if a.detailed else None)
    _emit(r.text + (f"\n\n[mode: {r.mode} - grounded: {r.grounded} - sources: {', '.join(s['id'] for s in r.sources) or 'none'}]"), a.out)
    return 0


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
    c = sub.add_parser("chat", help="ask the RAG chatbot about the synthetic market (stocks, funds, ETFs, IPOs, news, calendar)")
    c.add_argument("question")
    c.add_argument("--lang", choices=("auto",) + LANGUAGES, default="auto")
    c.add_argument("--detailed", action="store_true")
    c.add_argument("--sources", action="store_true", help="show only what retrieval found, with scores")
    c.add_argument("--lab-dir", type=Path, default=None, help="synthetic dataset folder (default data/lab)")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_chat)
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
