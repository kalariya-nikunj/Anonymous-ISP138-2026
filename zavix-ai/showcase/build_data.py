"""Produce the showcase's data files from REAL runs (all on synthetic data):

- showcase/public/data/recorded_run.json  - one full recorded walkthrough (input -> 8 agents -> approval -> fill)
- showcase/public/data/metrics.json       - measured numbers for the Trust page (tests, accuracy, speed, cost)

Run:  .\\.venv\\Scripts\\python showcase\\build_data.py           (about 2 minutes: it runs the whole test suite)
      .\\.venv\\Scripts\\python showcase\\build_data.py --quick   (skip the test suite; keeps the last test counts)
"""

from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "showcase" / "public" / "data"

from zavix.showcase.run import execute  # noqa: E402


def pytest_counts() -> dict:
    out = {}
    for name, args in (("all", []), ("acceptance", ["-k", "acceptance"])):
        p = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        m = re.search(r"(\d+) passed", p.stdout)
        f = re.search(r"(\d+) failed", p.stdout)
        out[name] = {"passed": int(m.group(1)) if m else 0, "failed": int(f.group(1)) if f else 0}
    return out


def e2e_counts() -> dict:
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "e2e_check.py")], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900)
    m = re.search(r"(\d+) passed, (\d+) failed", p.stdout)
    return {"passed": int(m.group(1)), "failed": int(m.group(2))} if m else {"passed": 0, "failed": -1}


def reviewer_accuracy() -> dict:
    """Agent 04 on 15 deliberately tricky claims whose correct verdict is known in advance."""
    from zavix.agents.event_intel.collector import collect_fixtures
    from zavix.agents.event_intel.sources import load_registry
    from zavix.agents.event_intel.store import connect
    from zavix.agents.evidence_review import cli as rcli
    from zavix.agents.evidence_review.registry import EvidenceRegistry
    from zavix.agents.evidence_review.review import review_all
    import tempfile

    expected = {"B01": "release", "B02": "reject", "B03": "reject", "B04": "reject", "B05": "reject",
                "B06": "release", "B07": "withhold", "B08": "qualify", "B09": "qualify", "B10": "withhold",
                "B11": "withhold", "B12": "withhold", "B13": "qualify", "B14": "qualify", "B15": "reject"}
    with tempfile.TemporaryDirectory() as tmp:
        conn = connect(Path(tmp) / "ev.db")
        collect_fixtures(conn, load_registry())
        bundle = rcli.load_bundle(rcli.BUNDLE)
        reviews, _ = review_all(bundle.claims, EvidenceRegistry(bundle.evidence, events_db=conn, sources=load_registry()))
        conn.close()
    got = {r.claim.claim_id: r.verdict.word for r in reviews}
    right = sum(got[k] == v for k, v in expected.items())
    return {"correct": right, "total": len(expected),
            "dangerous_caught": sum(got[k] == "reject" for k, v in expected.items() if v == "reject"),
            "dangerous_total": sum(v == "reject" for v in expected.values())}


def language_consistency() -> dict:
    """Agent 08: do all four languages show exactly the same amounts, dates and citations?"""
    from tests.assistant.test_assistant import AMOUNT, CITATION, DATE, PERCENT, translated_part  # noqa: F401
    from zavix.agents.assistant.answer import build_answer
    from zavix.agents.assistant.render import render
    from zavix.briefing import cli as bcli
    from collections import Counter
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        bcli.DEMO_EVENTS_DB = Path(tmp) / "ev.db"
        from zavix.portfolio import cli as pcli
        pcli.DEFAULT_DB = Path(tmp) / "p.db"
        b = bcli.build_demo_briefing()
    ans = build_answer(b, "summary")

    def tokens(lang):
        t = translated_part(render(ans, lang, detailed=True))
        return (Counter(AMOUNT.findall(t)), Counter(PERCENT.findall(t)), Counter(DATE.findall(t)),
                Counter(CITATION.findall(t)))
    en = tokens("en")
    same = sum(tokens(lang) == en for lang in ("hi", "hinglish", "gu"))
    return {"languages": 4, "identical_figures": same + 1, "figures_checked": sum(sum(c.values()) for c in en)}


def speed(n: int = 15) -> dict:
    times = []
    for i in range(n):
        t = time.perf_counter()
        execute({"scenario": ["crude_shock", "fed_hold", "false_rumour"][i % 3], "approve": True})
        times.append((time.perf_counter() - t) * 1000)
    times.sort()
    return {"runs": n, "median_ms": round(statistics.median(times)), "p95_ms": round(times[int(n * 0.95) - 1]),
            "machine": "owner's laptop (Windows, Python 3.13)"}


def main() -> None:
    quick = "--quick" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT))
    rec = execute({"scenario": "crude_shock", "profile": "balanced", "lang": "en",
                   "question": "How may the news affect my holdings?",
                   "order": {"instrument_id": "ZX-UPSTREAM", "side": "buy", "type": "market", "qty": "10"},
                   "approve": True})
    rec["recorded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    (OUT / "recorded_run.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    old = json.loads((OUT / "metrics.json").read_text(encoding="utf-8")) if (OUT / "metrics.json").exists() else {}
    metrics = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "tests": old.get("tests") if quick and old.get("tests") else pytest_counts(),
        "e2e": old.get("e2e") if quick and old.get("e2e") else e2e_counts(),
        "reviewer": reviewer_accuracy(),
        "languages": language_consistency(),
        "speed": speed(),
        "cost_per_run_inr": "0.00",
        "cost_note": "No paid APIs or AI-model calls: every agent is rule-based code. Hosting and login use free tiers.",
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
