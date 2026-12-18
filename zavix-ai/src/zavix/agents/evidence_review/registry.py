"""Where the reviewer looks evidence up. It never trusts the claim's description of its evidence.

Sources:
- Agent 01's event database: ids like EV-000003/v2 are read directly from SQLite
- explicit evidence records (e.g. price observations behind an Agent 02 signal)
- AGENT:<name> ids resolve to 'agent_output', which never counts as support
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime

from zavix.core.timeutil import to_utc_iso

from zavix.agents.event_intel.sources import Registry as SourceRegistry

from .models import Evidence

EV_ID = re.compile(r"^EV-(\d{6})/v(\d+)$")


class EvidenceRegistry:
    def __init__(self, records: list[Evidence] | None = None, events_db: sqlite3.Connection | None = None,
                 sources: SourceRegistry | None = None):
        self.records: dict[str, Evidence] = {}
        self.events_db = events_db
        self.source_kinds = {s.id: s.kind for s in sources.sources.values()} if sources else {}
        self.add(records or [])

    def add(self, records: list[Evidence]) -> None:
        for r in records:
            if EV_ID.match(r.evidence_id):
                # Agent 01 ids are answered only by Agent 01's database. Letting another agent's
                # description stand in for the real release would defeat the review.
                continue
            self.records[r.evidence_id] = r

    def get(self, evidence_id: str, as_of: datetime) -> Evidence | None:
        m = EV_ID.match(evidence_id)
        if m:
            return self._from_events(int(m.group(1)), int(m.group(2)), as_of) if self.events_db else None
        if evidence_id.startswith("AGENT:"):
            return Evidence(evidence_id=evidence_id, source_kind="agent_output", observed_at=to_utc_iso(as_of),
                            root=evidence_id, mode="n/a")
        return self.records.get(evidence_id)

    def _from_events(self, event_id: int, version_no: int, as_of: datetime) -> Evidence | None:
        db = self.events_db
        v = db.execute(
            """SELECT v.*, e.is_fixture FROM event_versions v JOIN events e ON e.event_id = v.event_id
               WHERE v.event_id=? AND v.version_no=?""", (event_id, version_no)).fetchone()
        if v is None:
            return None
        t = to_utc_iso(as_of)
        newer = db.execute(
            "SELECT version_no FROM event_versions WHERE event_id=? AND version_no>? AND observed_at<=? "
            "ORDER BY version_no DESC LIMIT 1", (event_id, version_no, t)).fetchone()
        sources = [r[0] for r in db.execute(
            "SELECT DISTINCT source_id FROM observations WHERE event_id=? AND observed_at<=?", (event_id, t))]
        kinds = {self.source_kinds.get(s, "official") for s in sources}
        kind = "official" if "official" in kinds or not kinds else sorted(kinds)[0]
        return Evidence(
            evidence_id=f"EV-{event_id:06d}/v{version_no}", source_kind=kind, observed_at=v["observed_at"],
            published_at=v["published_at"], text=f"{v['title']} {v['summary']}", root=f"event-{event_id}",
            mode="FIXTURE" if v["is_fixture"] else "LIVE",
            superseded_by=f"EV-{event_id:06d}/v{newer[0]}" if newer else None,
        )


def load_evidence_file(path) -> list[Evidence]:
    data = json.loads(open(path, encoding="utf-8").read())
    return [Evidence(**e) for e in data["evidence"]]
