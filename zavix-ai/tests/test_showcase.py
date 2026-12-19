"""Expo showcase: the run API (approved 19 Dec 2026), its login check, input limits, and the static site's safety."""

from __future__ import annotations

import json
import re

import pytest

from tests.conftest import ROOT
from zavix.showcase import service
from zavix.showcase.run import InputError, execute, validate

PUBLIC = ROOT / "showcase" / "public"


def test_full_run_covers_every_agent_and_stops_for_a_person():
    r = execute({"scenario": "crude_shock"})
    agents = [s["agent"] for s in r["steps"]]
    assert set(agents) >= {"01", "02", "03", "04", "05", "06", "07", "08", "H"}
    assert agents.index("04") < agents.index("03")  # the reviewer gates the portfolio step
    assert r["steps"][-1]["agent"] == "H" and r["steps"][-1]["status"] == "waiting"
    assert r["output"]["order"]["status"] == "pending_approval"
    assert "SYNTHETIC" in r["data_label"] and r["timing"]["cost_inr"] == "0.00"
    assert r["output"]["portfolio_value"] == "₹93,938.84"


def test_approved_run_fills_and_books_balance():
    r = execute({"scenario": "fed_hold", "approve": True, "order": {"instrument_id": "ZX-PAINTS", "qty": "2"}})
    assert r["steps"][-1]["agent"] == "P" and r["output"]["order"]["status"] == "filled"
    assert r["output"]["order"]["books_balance"] is True


def test_runs_are_deterministic_apart_from_timings():
    a, b = execute({"scenario": "false_rumour"}), execute({"scenario": "false_rumour"})
    strip = lambda r: [(s["agent"], s["title"], s["facts"]) for s in r["steps"]]  # noqa: E731
    assert strip(a) == strip(b) and a["output"] == b["output"]


def test_order_requests_in_the_question_are_refused_by_the_assistant():
    r = execute({"question": "Buy 100 shares now", "lang": "en"})
    assert r["output"]["answer"].startswith("I can't place")


@pytest.mark.parametrize("bad", [
    {"scenario": "real_market"}, {"profile": "yolo"}, {"lang": "fr"},
    {"order": {"instrument_id": "RELIANCE"}}, {"order": {"qty": "0"}}, {"order": {"qty": "999"}},
    {"order": {"qty": "1; DROP"}}, {"order": {"limit": "abc"}},
])
def test_inputs_outside_the_fixed_choices_are_refused(bad):
    with pytest.raises(InputError):
        validate(bad)


def test_live_run_requires_login(monkeypatch):
    monkeypatch.delenv("ZAVIX_SHOWCASE_DEV", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert service.run_request("", "application/json", b"{}")[0] == 401
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-anon-key")
    monkeypatch.setattr(service, "verify_user", lambda h: "user-1" if h == "Bearer good" else None)
    assert service.run_request("Bearer bad", "application/json", b"{}")[0] == 401
    assert service.run_request("Bearer good", "application/json", b"{}")[0] == 200


def test_token_is_only_ever_checked_with_a_supabase_host(monkeypatch):
    monkeypatch.delenv("ZAVIX_SHOWCASE_DEV", raising=False)
    monkeypatch.setenv("SUPABASE_URL", "https://evil.example.com")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "k")
    assert service.verify_user("Bearer x") is None  # never sends a visitor's token anywhere else


def test_request_shape_limits(monkeypatch):
    monkeypatch.setenv("ZAVIX_SHOWCASE_DEV", "1")
    assert service.run_request("", "text/plain", b"{}")[0] == 415
    assert service.run_request("", "application/json", b"x" * 5000)[0] == 413
    assert service.run_request("", "application/json", b"[1]")[0] == 400
    assert service.run_request("", "application/json", json.dumps({"lang": "xx"}).encode())[0] == 400


def test_config_exposes_only_public_settings(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "SECRET")
    _, c = service.config()
    assert "SECRET" not in json.dumps(c) and c["login_configured"]


# ---------------------------------------------------------------- the static site

def test_site_loads_nothing_from_outside_and_never_inserts_html():
    for f in [PUBLIC / "index.html", *PUBLIC.glob("js/*.js"), PUBLIC / "css" / "site.css"]:
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"(src|href)=\"https?://", text), f
        assert "googleapis" not in text and "cdn." not in text, f
    js = (PUBLIC / "js" / "app.js").read_text(encoding="utf-8")
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "document.write"):
        assert bad not in js, bad


def test_site_labels_synthetic_data_and_warns_about_real_details():
    html = (PUBLIC / "index.html").read_text(encoding="utf-8")
    js = (PUBLIC / "js" / "app.js").read_text(encoding="utf-8")
    assert "SYNTHETIC DATA ONLY" in html
    assert "Do not enter real financial details" in js and "Not financial advice" in js


def test_vercel_config_sets_security_headers_and_bundles_the_code():
    cfg = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    headers = {h["key"]: h["value"] for h in cfg["headers"][0]["headers"]}
    assert "script-src 'self'" in headers["Content-Security-Policy"] and "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert "fixtures" in cfg["functions"]["api/run.py"]["includeFiles"]


def test_published_demo_data_is_synthetic_only():
    rec = json.loads((PUBLIC / "data" / "recorded_run.json").read_text(encoding="utf-8"))
    assert "SYNTHETIC" in rec["data_label"]
    text = json.dumps(rec)
    for real in ("RELIANCE", "TCS", "INFY", "NSE-"):
        assert real not in text  # no real market data on the public site (Tej HQ terms)
