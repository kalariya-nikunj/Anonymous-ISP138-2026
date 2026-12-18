"""Digest: no future information, visible gaps, agent contract, CLI."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tests.conftest import MANIFEST, utc
from zavix.agents.event_intel import cli
from zavix.agents.event_intel.collector import collect_fixtures
from zavix.agents.event_intel.digest import build_digest, default_as_of, render_markdown, to_agent_result
from zavix.core.timeutil import IST

BEFORE_CORRECTION = datetime(2026, 12, 18, 4, 30, tzinfo=IST)  # 23:00 UTC on 17 Dec
MORNING = datetime(2026, 12, 18, 7, 0, tzinfo=IST)  # 01:30 UTC


@pytest.fixture
def full(conn, registry):
    collect_fixtures(conn, registry, MANIFEST)  # everything, including data from after 07:00 IST
    return conn


def titles(d):
    return [e.title for e in d.new + d.revised]


def test_historical_digest_uses_only_what_was_known_then(full, registry):
    d = build_digest(full, registry, BEFORE_CORRECTION)
    fomc = next(e for e in d.new if "FOMC" in e.title)
    assert fomc.version_no == 1 and "(corrected)" not in fomc.title
    assert fomc.sightings == 5
    assert not any("stress test" in t for t in titles(d))
    fed_all = next(s for s in d.sources if s.source_id == "fed_press_all")
    assert fed_all.last_attempt_status == "ok"  # the later parse error is not visible yet


def test_morning_digest_shows_the_correction_but_not_later_releases(full, registry):
    d = build_digest(full, registry, MORNING)
    fomc = next(e for e in d.new if "FOMC" in e.title)
    assert fomc.version_no == 2 and fomc.previous["version_no"] == 1
    assert any("11" in n and "12" in n for n in fomc.change_notes)
    assert not any("stress test" in t for t in titles(d))  # observed 03:00 UTC = 08:30 IST


def test_correction_to_an_earlier_day_release_is_listed_as_a_revision(full, registry):
    d = build_digest(full, registry, MORNING, lookback=timedelta(hours=3))
    assert [e.title for e in d.revised] == ["[FIXTURE] Federal Reserve issues FOMC statement (corrected)"]
    assert d.new == []


def test_gaps_are_visible(full, registry):
    md = render_markdown(build_digest(full, registry, MORNING))
    for expected in ("parse_error", "rbi_notifications", "missing_link", "IST assumed",
                     "publication time unreadable", "Not monitored yet", "FIXTURE DATA"):
        assert expected in md, expected


def test_digest_makes_no_predictions_and_follows_the_contract(full, registry):
    result = to_agent_result(build_digest(full, registry, MORNING))
    assert result.predictions == [] and result.inferred_effects == []
    assert result.status == "partial"  # gaps exist
    assert [m.value for m in result.data_modes] == ["FIXTURE"]
    assert "EV-000003/v2" in result.evidence_ids
    assert result.as_of_utc == "2026-12-18T01:30:00Z"


def test_empty_database_gives_no_data_not_an_invented_story(conn, registry):
    d = build_digest(conn, registry, MORNING)
    assert d.new == [] and d.revised == []
    assert to_agent_result(d).status == "no_data"
    assert "never collected" in render_markdown(d)


def test_old_releases_on_a_first_fetch_are_not_presented_as_overnight_news(conn, registry):
    from zavix.agents.event_intel.parser import parse_rss
    from zavix.agents.event_intel.store import record_run, sync_sources

    sync_sources(conn, registry)
    seen = utc(2026, 12, 18, 9, 0)
    feed = (b'<rss version="2.0"><channel>'
            b'<item><title>Old July statement</title><link>https://x.invalid/old</link>'
            b'<pubDate>Wed, 29 Jul 2026 18:00:00 GMT</pubDate></item>'
            b'<item><title>Fresh statement</title><link>https://x.invalid/new</link>'
            b'<pubDate>Fri, 18 Dec 2026 08:00:00 GMT</pubDate></item></channel></rss>')
    record_run(conn, source_id="fed_press_all", mode="LIVE", observed_at=seen, origin="test",
               payload_hash="h", parsed=parse_rss(feed, "fed_press_all", "", seen))
    d = build_digest(conn, registry, utc(2026, 12, 18, 9, 5))
    assert [e.title for e in d.new] == ["Fresh statement"]
    assert [e.title for e in d.backlog] == ["Old July statement"]
    assert "2b. Older releases seen for the first time (1)" in render_markdown(d)


def test_media_reports_are_labelled_unconfirmed_until_an_official_source_carries_them(conn, registry):
    from zavix.agents.event_intel.parser import parse_rss
    from zavix.agents.event_intel.sources import SourceConfig
    from zavix.agents.event_intel.store import record_run, sync_sources

    registry.sources["test_media"] = SourceConfig(
        id="test_media", name="Test media outlet (FIXTURE)", publisher="Test Media", region="India",
        url="https://fixture.invalid/media.xml", kind="media")
    sync_sources(conn, registry)

    def feed(link, title):
        return (f'<rss version="2.0"><channel><item><title>{title}</title><link>{link}</link>'
                f'<pubDate>Fri, 18 Dec 2026 08:00:00 GMT</pubDate></item></channel></rss>').encode()

    seen = utc(2026, 12, 18, 9, 0)
    rumour = feed("https://fixture.invalid/media/rumour", "Sources say a fictional firm will raise capital")
    shared = feed("https://fixture.invalid/fed/x.htm", "Statement also carried by an official source")
    record_run(conn, source_id="test_media", mode="FIXTURE", observed_at=seen, origin="t", payload_hash="a",
               parsed=parse_rss(rumour, "test_media", "", seen))
    seen2 = utc(2026, 12, 18, 9, 1)
    for sid, h in (("test_media", "b"), ("fed_press_all", "c")):
        record_run(conn, source_id=sid, mode="FIXTURE", observed_at=seen2, origin="t", payload_hash=h,
                   parsed=parse_rss(shared, sid, "", seen2))

    d = build_digest(conn, registry, utc(2026, 12, 18, 9, 5))
    by_title = {e.title: e for e in d.new}
    assert by_title["Sources say a fictional firm will raise capital"].confirmed_official is False
    assert by_title["Statement also carried by an official source"].confirmed_official is True
    assert render_markdown(d).count("MEDIA REPORT - unconfirmed") == 1
    assert any("unconfirmed media report" in f for f in to_agent_result(d).facts)


def test_stale_source_is_flagged(full, registry):
    d = build_digest(full, registry, datetime(2026, 12, 19, 7, 0, tzinfo=IST))
    rbi = next(s for s in d.sources if s.source_id == "rbi_press")
    assert any("STALE" in p for p in rbi.problems)


@pytest.mark.parametrize("now, expected", [
    (datetime(2026, 12, 18, 6, 59, tzinfo=IST), datetime(2026, 12, 17, 7, 0, tzinfo=IST)),
    (datetime(2026, 12, 18, 7, 0, tzinfo=IST), datetime(2026, 12, 18, 7, 0, tzinfo=IST)),
    (utc(2026, 12, 18, 12, 0), datetime(2026, 12, 18, 7, 0, tzinfo=IST)),
])
def test_default_digest_time_is_0700_ist(now, expected):
    assert default_as_of(now) == expected


def test_cli_collect_and_digest(tmp_path, capsys):
    db, out = tmp_path / "cli.db", tmp_path / "digest.md"
    assert cli.main(["--db", str(db), "collect-fixtures"]) == 0
    assert cli.main(["--db", str(db), "digest", "--as-of", "2026-12-18T07:00+05:30", "--out", str(out)]) == 0
    assert "Morning digest" in out.read_text(encoding="utf-8")
    assert cli.main(["--db", str(db), "digest", "--as-of", "2026-12-18T07:00+05:30", "--format", "json"]) == 0
    assert '"predictions": []' in capsys.readouterr().out


def test_cli_demo_uses_its_own_database(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DEMO_DB", tmp_path / "demo.db")
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "10 of 10 batches skipped as already imported" in out
    assert len(list((tmp_path / "reports").glob("*.md"))) == 2
