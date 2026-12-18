"""Command line for Agent 02.

  .\\.venv\\Scripts\\zavix-impact demo
  .\\.venv\\Scripts\\zavix-impact analyse fixtures\\india_impact\\crude_shock.json
  .\\.venv\\Scripts\\zavix-impact analyse fixtures\\india_impact\\revision.json --as-of 2026-12-18T06:30+05:30
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from zavix.core.timeutil import parse_utc_iso

from .analyse import analyse
from .models import Scenario, load_map
from .report import render_markdown, to_agent_result

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "fixtures" / "india_impact"
REPORTS = ROOT / "data" / "reports"
DEMO_SCENARIOS = ["crude_shock", "crude_fall", "fed_hold", "false_rumour", "revision", "quiet_day"]


def load_scenario(path: Path) -> Scenario:
    return Scenario(**json.loads(Path(path).read_text(encoding="utf-8")))


def cmd_analyse(a) -> int:
    report = analyse(load_scenario(a.scenario), load_map(a.map), parse_utc_iso(a.as_of) if a.as_of else None)
    text = to_agent_result(report).model_dump_json(indent=2) if a.format == "json" else render_markdown(report)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Written to {a.out}")
    else:
        sys.stdout.write(text + "\n")
    return 0


def cmd_demo(a) -> int:
    tmap = load_map(a.map)
    REPORTS.mkdir(parents=True, exist_ok=True)
    print(f"Rule map v{tmap.version} ({tmap.status}), {len(tmap.drivers)} drivers\n")
    for name in DEMO_SCENARIOS:
        scenario = load_scenario(FIXTURES / f"{name}.json")
        report = analyse(scenario, tmap)
        out = REPORTS / f"impact_{name}.md"
        out.write_text(render_markdown(report), encoding="utf-8")
        print(f"=== {name}: {scenario.description}")
        for n in report.notes:
            print(f"    [{n.status}] {n.headline}")
            for e in n.effects:
                print(f"        {e.direction:<9} {e.label}")
        if not report.notes:
            print("    no signals: no material driver changes")
        print(f"    gaps: {len(report.gaps)}  ->  {out}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zavix-impact", description="Agent 02 - India impact analyst")
    p.add_argument("--map", type=Path, default=None, help="rule map (default config/india_impact_map.toml)")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("analyse", help="analyse one scenario file")
    c.add_argument("scenario", type=Path)
    c.add_argument("--as-of", default=None, help="ISO time with offset; default: the scenario's default_as_of")
    c.add_argument("--format", choices=("md", "json"), default="md")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=cmd_analyse)
    c = sub.add_parser("demo", help="run all fixture scenarios")
    c.set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
