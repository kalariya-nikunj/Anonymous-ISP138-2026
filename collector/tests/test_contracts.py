"""Seam S2: contracts/api.schema.json validates every synthetic fixture; broken copies fail."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"

FIXTURE_TYPES = {
    "me.json": "MeResponse",
    "status.json": "StatusResponse",
    "events.page1.json": "EventsPage",
    "events.empty.json": "EventsPage",
    "events.stale.json": "EventsPage",
    "event-detail.json": "EventDetailResponse",
    "alerts.json": "AlertsResponse",
    "data-states.json": "DataStatesResponse",
    "control-sources.page1.json": "SourcesPage",
    "control-cycles.page1.json": "CyclesPage",
    "control-ai-budget.json": "AiBudgetResponse",
    "error.unavailable.json": "ApiError",
}


def validator_for(type_name: str) -> Draft202012Validator:
    root = json.loads((CONTRACTS / "api.schema.json").read_text(encoding="utf-8"))
    schema = {"$schema": root["$schema"], "$ref": f"#/$defs/{type_name}", "$defs": root["$defs"]}
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load(name: str) -> Any:
    return json.loads((CONTRACTS / "fixtures" / name).read_text(encoding="utf-8"))


def test_every_fixture_file_has_a_declared_type() -> None:
    on_disk = {p.name for p in (CONTRACTS / "fixtures").glob("*.json")}
    assert on_disk == set(FIXTURE_TYPES)


@pytest.mark.parametrize(("fixture", "type_name"), sorted(FIXTURE_TYPES.items()))
def test_fixture_matches_its_contract_type(fixture: str, type_name: str) -> None:
    errors = sorted(validator_for(type_name).iter_errors(load(fixture)), key=str)
    assert errors == [], [e.message for e in errors]


def detail() -> Any:
    return copy.deepcopy(load("event-detail.json"))


def mutate(doc: Any, path: list[str | int], value: Any) -> Any:
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return doc


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (["data", "facts", 0, "figure", "canonical_value"], 4.5),  # money as float
        (["meta", "contract_version"], "1.0.0"),  # stale contract
        (["data", "priority"], "BULLISH"),  # impact wording
        (["data", "verification_status"], "VERIFIED"),  # not a defined status
        (["data", "first_seen_at"], "yesterday"),  # not a date-time
        (["data", "unexpected_field"], "x"),  # drift: undocumented field
    ],
)
def test_schema_rejects_contract_drift(path: list[str | int], value: Any) -> None:
    broken = mutate(detail(), path, value)
    assert list(validator_for("EventDetailResponse").iter_errors(broken)) != []


def test_schema_rejects_a_missing_required_field() -> None:
    broken = detail()
    del broken["data"]["summary"]
    assert list(validator_for("EventDetailResponse").iter_errors(broken)) != []


@pytest.mark.parametrize(
    "fixture", sorted(n for n in FIXTURE_TYPES if n != "error.unavailable.json")
)
def test_synthetic_fixtures_never_claim_live_data(fixture: str) -> None:
    meta = load(fixture)["meta"]
    assert meta["synthetic"] is True
    assert meta["data_source"] == "MOCK"
    assert meta["data_state"] != "LIVE"


DOWNSTREAM = {
    "event-document.schema.json": "examples/event-document.example.json",
    "notification.schema.json": "examples/notification.example.json",
}


def downstream_validator(schema_file: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS / schema_file).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.mark.parametrize(("schema_file", "example"), sorted(DOWNSTREAM.items()))
def test_downstream_example_matches_its_schema(schema_file: str, example: str) -> None:
    doc = json.loads((CONTRACTS / example).read_text(encoding="utf-8"))
    errors = [e.message for e in downstream_validator(schema_file).iter_errors(doc)]
    assert errors == []


def test_event_document_tolerates_unknown_optional_fields_and_event_types() -> None:
    doc = json.loads((CONTRACTS / DOWNSTREAM["event-document.schema.json"]).read_text("utf-8"))
    doc["future_optional_field"] = {"anything": True}
    doc["event_type"] = "SOME_FUTURE_EVENT_TYPE"
    assert list(downstream_validator("event-document.schema.json").iter_errors(doc)) == []


def test_event_document_requires_a_permission_envelope() -> None:
    doc = json.loads((CONTRACTS / DOWNSTREAM["event-document.schema.json"]).read_text("utf-8"))
    del doc["permission_envelope"]
    assert list(downstream_validator("event-document.schema.json").iter_errors(doc)) != []


def test_notification_rejects_an_undefined_type() -> None:
    doc = json.loads((CONTRACTS / DOWNSTREAM["notification.schema.json"]).read_text("utf-8"))
    doc["notification_type"] = "PRICE_WILL_RISE"
    assert list(downstream_validator("notification.schema.json").iter_errors(doc)) != []
