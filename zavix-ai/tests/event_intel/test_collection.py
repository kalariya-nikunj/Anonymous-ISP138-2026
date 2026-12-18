"""Storage, deduplication, revisions, repeat imports and unavailable sources."""

from __future__ import annotations

import json

import pytest

from tests.conftest import FIXTURES, MANIFEST, utc
from zavix.agents.event_intel.collector import collect_fixtures, collect_live, load_manifest
from zavix.agents.event_intel.fetch import FetchError, fetch_feed
from zavix.agents.event_intel.store import record_run

FOMC_KEY = "https://fixture.invalid/fed/newsevents/pressreleases/monetary20261217a.htm"


def fomc(conn):
    return conn.execute("SELECT * FROM events WHERE event_key=?", (FOMC_KEY,)).fetchone()


def versions(conn, event_id):
    return conn.execute("SELECT * FROM event_versions WHERE event_id=? ORDER BY version_no", (event_id,)).fetchall()


def table_counts(conn):
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("collection_runs", "events", "event_versions", "observations", "rejected_items")}


def test_acceptance_five_reposts_of_one_fed_statement_yield_one_event(conn, registry):
    """Blueprint acceptance test, part 1: five reposts of one Fed statement yield one event."""
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 17, 21, 30))
    ev = fomc(conn)
    n_events = conn.execute("SELECT COUNT(*) FROM events WHERE event_key LIKE '%monetary20261217a%'").fetchone()[0]
    sightings = conn.execute("SELECT COUNT(*) FROM observations WHERE event_id=?", (ev["event_id"],)).fetchone()[0]
    sources = {r[0] for r in conn.execute("SELECT DISTINCT source_id FROM observations WHERE event_id=?", (ev["event_id"],))}
    assert n_events == 1
    assert sightings == 5
    assert sources == {"fed_press_all", "fed_press_monetary"}
    assert len(versions(conn, ev["event_id"])) == 1


def test_acceptance_a_correction_supersedes_the_original(conn, registry):
    """Blueprint acceptance test, part 2: a correction supersedes it (and the original is kept)."""
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 17, 23, 40))
    v1, v2 = versions(conn, fomc(conn)["event_id"])
    assert v2["version_no"] == 2 and "(corrected)" in v2["title"]
    assert v1["superseded_by"] == v2["version_id"]
    assert v2["superseded_by"] is None
    assert v1["content_hash"] != v2["content_hash"]
    assert "11 members" in v1["summary"]  # original text is never overwritten


def test_old_text_resent_after_a_correction_does_not_undo_it(conn, registry):
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 18, 0, 10))
    ev = fomc(conn)
    vs = versions(conn, ev["event_id"])
    assert len(vs) == 2 and vs[-1]["superseded_by"] is None
    last = conn.execute(
        "SELECT outcome, version_id FROM observations WHERE event_id=? ORDER BY observation_id DESC LIMIT 1",
        (ev["event_id"],)).fetchone()
    assert last["outcome"] == "older_version" and last["version_id"] == vs[0]["version_id"]


def test_repeat_import_changes_nothing(conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    before = table_counts(conn)
    again = collect_fixtures(conn, registry, MANIFEST)
    assert table_counts(conn) == before
    assert {r.status for r in again} == {"already_imported"}


def test_same_feed_read_at_a_new_time_is_a_repeat_not_a_new_event(conn, registry):
    reports = collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 17, 20, 10))
    third = reports[-1]  # fed_all_1.xml read again at 20:05
    assert (third.new, third.revised, third.repeat) == (0, 0, 3)


def test_out_of_order_import_is_refused(conn, registry):
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 17, 23, 40))
    before = table_counts(conn)
    report = record_run(conn, source_id="fed_press_all", mode="FIXTURE", observed_at=utc(2026, 12, 17, 22, 0),
                        origin="late.xml", payload_hash="different", parsed=None)
    assert report.status == "out_of_order"
    assert table_counts(conn) == before


def test_malformed_items_and_broken_feeds_are_recorded(conn, registry):
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 18, 1, 30))
    reasons = [r[0] for r in conn.execute("SELECT reason FROM rejected_items")]
    assert reasons == ["missing_link", "missing_link"]  # same bad item in two readings
    broken = conn.execute("SELECT status, error FROM collection_runs WHERE origin='fed_broken.xml'").fetchone()
    assert broken["status"] == "parse_error" and "unreadable XML" in broken["error"]


def test_unavailable_source_is_recorded(conn, registry):
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 17, 12, 5))
    run = conn.execute("SELECT status, error FROM collection_runs WHERE source_id='rbi_notifications'").fetchone()
    assert run["status"] == "unavailable"


def test_invalid_timestamps_are_stored_as_unknown_with_flags(conn, registry):
    collect_fixtures(conn, registry, MANIFEST)
    rows = {r["title"]: r for r in conn.execute("SELECT title, published_at, published_raw, flags FROM event_versions")}
    bad = rows["[FIXTURE] Federal Reserve Board releases bank supervision data"]
    future = rows["[FIXTURE] RBI press release with a future date (bad timestamp on purpose)"]
    assert bad["published_at"] is None and "invalid_timestamp" in json.loads(bad["flags"])
    assert bad["published_raw"] == "Thursday, the 32nd of December"
    assert future["published_at"] is None and "future_timestamp" in json.loads(future["flags"])


def test_fixture_manifest_must_declare_itself(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"fixture": False, "description": "x", "batches": []}))
    with pytest.raises(ValueError):
        load_manifest(p)


# ---------------------------------------------------------------- live mode (with fake fetchers)

def test_live_collection_never_touches_disabled_sources(conn, registry):
    called = []
    reports, skipped = collect_live(conn, registry, now=utc(2026, 12, 18, 2, 0), fetcher=called.append)
    assert called == [] and reports == [] and len(skipped) == len(registry.sources)
    assert any("BLOCKED" in s for s in skipped)


def test_live_failure_falls_back_to_stored_data(conn, registry):
    collect_fixtures(conn, registry, MANIFEST, until=utc(2026, 12, 18, 1, 30))
    registry.sources["fed_press_all"].live_enabled = True

    def down(url):
        raise FetchError("TimeoutError: timed out")

    reports, _ = collect_live(conn, registry, now=utc(2026, 12, 18, 2, 0), fetcher=down)
    assert [r.status for r in reports] == ["unavailable"]
    assert fomc(conn) is not None  # earlier data still there for the digest


def test_live_success_is_stored_as_live_mode(conn, registry):
    registry.sources["fed_press_monetary"].live_enabled = True
    data = (FIXTURES / "fed_monetary_1.xml").read_bytes()
    reports, _ = collect_live(conn, registry, now=utc(2026, 12, 18, 2, 0), fetcher=lambda url: data)
    assert reports[0].status == "ok" and reports[0].new == 1
    assert conn.execute("SELECT mode FROM collection_runs").fetchone()[0] == "LIVE"


def test_fetcher_refuses_plain_http_before_any_network_use():
    with pytest.raises(FetchError):
        fetch_feed("http://www.federalreserve.gov/feeds/press_all.xml")
