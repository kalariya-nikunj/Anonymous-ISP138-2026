"""The data lab: one active SYNTHETIC dataset (data/lab/), regenerated from a seed or replaced by uploaded files,
and a full run of all eight agents over it, with every step recorded. Approved by the owner on 19 Dec 2026.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect as connect_events
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.ipo import cli as ipo_cli
from zavix.briefing.pipeline import Briefing, BriefingInputs, run
from zavix.core.timeutil import IST
from zavix.portfolio.cli import load_file as load_portfolio
from zavix.portfolio.store import connect as connect_portfolio
from zavix.portfolio.store import import_file

ROOT = Path(__file__).resolve().parents[3]
MARKET_FIXTURES = ROOT / "fixtures" / "market"
LAB = ROOT / "data" / "lab"
AS_OF = datetime(2026, 12, 18, 17, 0, tzinfo=IST)  # evening of the last synthetic trading day (bars arrive 16:00 IST)
SCENARIOS = {"crude_shock": "Crude oil jumps 12% in a week", "crude_fall": "Crude oil falls sharply",
             "fed_hold": "US Fed holds interest rates", "false_rumour": "Unconfirmed rumour of an RBI rate cut",
             "revision": "A price signal is corrected after release", "quiet_day": "A quiet day - nothing changed"}
FILES = {  # kind -> (file name in the lab, how it is checked)
    "market": "market.json", "bars": "bars.json", "fundamentals": "fundamentals.json", "prices": "prices.json",
    "portfolio": "portfolio.json", "funds": "funds.json", "ipos": "ipos.json", "signals": "signals.json", "news": "news.json",
    "etfs": "etfs.json", "indices": "indices.json", "calendar": "calendar.json", "starter": "starter.json",
}
UPLOADABLE = ("bars", "fundamentals", "prices", "ipos", "signals")


class LabError(ValueError):
    pass


def _check(kind: str, data: dict) -> str:
    """Validate an uploaded file with the agent's own model. Returns a one-line summary."""
    if not isinstance(data, dict):
        raise LabError("the file must be a JSON object")
    if data.get("mode") not in ("SYNTHETIC", "FIXTURE"):
        raise LabError("only SYNTHETIC or FIXTURE data is accepted (set \"mode\")")
    from pydantic import ValidationError
    try:
        if kind == "bars":
            from zavix.agents.technical.models import BarsFile
            m = BarsFile(**data)
            return f"{len(m.instruments)} instruments, {len(m.bars)} daily bars, {len(m.actions)} corporate actions"
        if kind == "fundamentals":
            from zavix.agents.company_fund.models import FundamentalsFile
            m = FundamentalsFile(**data)
            return f"{len(m.companies)} companies, {len(m.results)} results, {len(m.factsheets)} factsheets"
        if kind == "prices":
            from zavix.agents.portfolio_risk.inputs import PriceFile
            m = PriceFile(**data)
            return f"{len(m.prices)} prices"
        if kind == "ipos":
            from zavix.agents.ipo.models import IpoFile
            m = IpoFile(**data)
            return f"{len(m.documents)} offer documents, {len(m.subscriptions)} subscription snapshots"
        if kind == "signals":
            from zavix.agents.india_impact.models import Scenario
            m = Scenario(**data)
            return f"{len(m.signals)} driver signals"
    except ValidationError as exc:
        e = exc.errors()[0]
        raise LabError(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}") from exc
    except TypeError as exc:
        raise LabError(str(exc)) from exc
    raise LabError(f"cannot upload '{kind}'")


class Lab:
    def __init__(self, root: Path = LAB):
        self.dir = Path(root)
        self.last_steps: list[dict] = []
        self.last_run_ms: float | None = None
        if not (self.dir / "market.json").exists():
            self.reset()

    # ---------------------------------------------------------------- dataset
    def path(self, kind: str) -> Path:
        return self.dir / FILES[kind]

    def state(self) -> dict:
        p = self.dir / "lab.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def _save_state(self, **changes) -> None:
        s = self.state() | changes
        (self.dir / "lab.json").write_text(json.dumps(s, indent=1), encoding="utf-8")

    def reset(self, seed: int | None = None) -> None:
        """Back to the default synthetic dataset (or a freshly generated one for `seed`)."""
        self.dir.mkdir(parents=True, exist_ok=True)
        for f in self.dir.glob("*.db"):
            f.unlink()
        if seed is None:
            for kind in ("market", "bars", "fundamentals", "prices", "portfolio", "funds", "ipos", "news",
                         "etfs", "indices", "calendar", "starter"):
                shutil.copyfile(MARKET_FIXTURES / FILES[kind], self.path(kind))
        else:
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "make_market.py"), "--seed", str(seed), "--out",
                                str(self.dir)], capture_output=True, text=True, timeout=300)
            if r.returncode != 0:
                raise LabError("could not generate the market: " + r.stderr[-300:])
        shutil.copyfile(impact_cli.FIXTURES / "crude_shock.json", self.path("signals"))
        (self.dir / "lab.json").write_text(json.dumps({"seed": seed if seed is not None else 2026, "scenario": "crude_shock",
                                                       "uploads": {}, "updated": datetime.now(IST).isoformat(timespec="seconds")},
                                                      indent=1), encoding="utf-8")

    def set_scenario(self, name: str) -> None:
        if name not in SCENARIOS:
            raise LabError("unknown scenario")
        shutil.copyfile(impact_cli.FIXTURES / f"{name}.json", self.path("signals"))
        self._save_state(scenario=name)

    def upload(self, kind: str, data: dict) -> str:
        if kind not in UPLOADABLE:
            raise LabError(f"you can upload: {', '.join(UPLOADABLE)}")
        if kind == "signals" and data.get("mode") == "SYNTHETIC":
            data = dict(data, mode="FIXTURE")  # Agent 02's word for made-up test signals
        summary = _check(kind, data)
        self.path(kind).write_text(json.dumps(data), encoding="utf-8")
        ups = self.state().get("uploads", {})
        ups[kind] = summary
        self._save_state(uploads=ups, scenario="uploaded" if kind == "signals" else self.state().get("scenario"))
        return summary

    def info(self) -> dict:
        s = self.state()
        meta = json.loads(self.path("market").read_text(encoding="utf-8"))["metadata"]
        return {"seed": s.get("seed"), "scenario": s.get("scenario"), "scenarios": SCENARIOS, "uploads": s.get("uploads", {}),
                "uploadable": list(UPLOADABLE), "stocks": meta["totalStocks"], "benchmark": meta["benchmark"]["name"],
                "label": meta["label"], "files": {k: round(self.path(k).stat().st_size / 1024) for k in FILES if self.path(k).exists()},
                "last_steps": self.last_steps, "last_run_ms": self.last_run_ms}

    # ---------------------------------------------------------------- running the agents
    def portfolio_db(self) -> Path:
        db = self.dir / "portfolio.db"
        if not db.exists():
            conn = connect_portfolio(db)
            try:
                import_file(conn, load_portfolio(self.path("portfolio")), origin="lab")
            finally:
                conn.close()
        return db

    def events_db(self) -> Path:
        db = self.dir / "events.db"
        conn = connect_events(db)
        try:
            collect_fixtures(conn, load_registry())  # repeat-safe
        finally:
            conn.close()
        return db

    def briefing(self, profile: str = "balanced") -> Briefing:
        steps: list[dict] = []
        t = time.perf_counter()
        b = run(BriefingInputs(as_of=AS_OF, events_db=self.events_db(), signal_files=[self.path("signals")],
                               portfolio_db=self.portfolio_db(), book="MANUAL-1", prices=self.path("prices"), profile=profile,
                               fundamentals=self.path("fundamentals"), bars=self.path("bars"), ipos=self.path("ipos"),
                               news=self.path("news")),
                on_step=lambda a, title, sec, facts: steps.append({"agent": a, "title": title, "ms": round(sec * 1000, 1),
                                                                   "facts": facts}))
        # Exercise the same grounded retrieval used by the interactive Assistant.
        from zavix.agents.assistant import rag
        from zavix.agents.assistant.cli import chat_reply
        started = time.perf_counter()
        self.assistant_index = rag.Index(rag.build_chunks(self.path, b))
        result = chat_reply(self.assistant_index, b, "Top gainers today", "en")
        steps.append({"agent": "08", "title": "Searched the reviewed market for today's top gainers",
                      "ms": round((time.perf_counter() - started) * 1000, 1),
                      "facts": {"sources": len(result.sources), "grounded": result.grounded, "mode": result.mode}})
        self.last_steps, self.last_run_ms = steps, round((time.perf_counter() - t) * 1000, 1)
        return b
