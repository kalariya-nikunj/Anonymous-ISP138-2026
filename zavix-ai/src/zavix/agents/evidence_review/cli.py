"""Command line for Agent 04.

  .\\.venv\\Scripts\\zavix-review demo
  .\\.venv\\Scripts\\zavix-review bundle fixtures\\evidence_review\\adversarial_bundle.json --events-db data\\demo\\event_intel_review.db
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from zavix.core.timeutil import IST, UTC

from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.digest import build_digest
from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect as connect_events
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.india_impact.analyse import analyse as analyse_impact
from zavix.agents.india_impact.models import load_map

from .adapters import claims_from_digest, claims_from_impact, evidence_from_scenario
from .models import ClaimBundle
from .registry import EvidenceRegistry
from .report import render_markdown, to_agent_result
from .review import review_all

ROOT = Path(__file__).resolve().parents[4]
REPORTS = ROOT / "data" / "reports"
DEMO_EVENTS_DB = ROOT / "data" / "demo" / "event_intel_review.db"
BUNDLE = ROOT / "fixtures" / "evidence_review" / "adversarial_bundle.json"
MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)
IMPACT_SCENARIOS = ["crude_shock", "fed_hold", "false_rumour", "revision"]


def load_bundle(path: Path) -> ClaimBundle:
    return ClaimBundle(**json.loads(Path(path).read_text(encoding="utf-8")))


def fixture_events_db(path: Path):
    """A fresh Agent 01 database of the fixture night (demo only)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    conn = connect_events(path)
    collect_fixtures(conn, load_registry())
    return conn


def _print_summary(name: str, reviews) -> None:
    print(f"\n=== {name}")
    for r in sorted(reviews, key=lambda x: x.claim.claim_id):
        codes = ", ".join(f.code for f in r.findings) or "-"
        print(f"  {r.verdict.word:<9} {r.claim.claim_id:<32} {codes}")


def cmd_demo(a) -> int:
    events = fixture_events_db(a.events_db)
    registry = EvidenceRegistry(events_db=events, sources=load_registry())
    REPORTS.mkdir(parents=True, exist_ok=True)
    tmap = load_map()
    parts = []

    digest = build_digest(events, load_registry(), MORNING)
    parts.append(("Agent 01 morning digest (07:00 IST)", claims_from_digest(digest), {"FIXTURE"}))
    for name in IMPACT_SCENARIOS:
        scenario = impact_cli.load_scenario(impact_cli.FIXTURES / f"{name}.json")
        registry.add(evidence_from_scenario(scenario))
        parts.append((f"Agent 02 {name}", claims_from_impact(analyse_impact(scenario, tmap)), {scenario.mode}))
    bundle = load_bundle(BUNDLE)
    registry.add(bundle.evidence)
    parts.append(("Adversarial fixture bundle", bundle.claims, {bundle.mode}))

    sections = []
    for title, claims, modes in parts:
        reviews, contradictions = review_all(claims, registry)
        _print_summary(title, reviews)
        sections.append(render_markdown(reviews, contradictions, MORNING, title, modes))
    out = REPORTS / "review_demo.md"
    out.write_text("\n\n---\n\n".join(sections), encoding="utf-8")
    print(f"\nFull report: {out}")
    return 0


def cmd_bundle(a) -> int:
    bundle = load_bundle(a.file)
    events = connect_events(a.events_db) if a.events_db else None
    registry = EvidenceRegistry(bundle.evidence, events_db=events, sources=load_registry())
    reviews, contradictions = review_all(bundle.claims, registry)
    now = datetime.now(UTC)
    if a.format == "json":
        sys.stdout.write(to_agent_result(reviews, contradictions, now, {bundle.mode}).model_dump_json(indent=2) + "\n")
    else:
        sys.stdout.write(render_markdown(reviews, contradictions, now, bundle.description, {bundle.mode}) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-review", description="Agent 04 - Evidence reviewer")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("demo", help="review Agents 01-02 fixture outputs plus an adversarial bundle")
    c.add_argument("--events-db", type=Path, default=DEMO_EVENTS_DB)
    c.set_defaults(func=cmd_demo)
    c = sub.add_parser("bundle", help="review a claim bundle file")
    c.add_argument("file", type=Path)
    c.add_argument("--events-db", type=Path, default=None, help="Agent 01 database for EV-... ids")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.set_defaults(func=cmd_bundle)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
