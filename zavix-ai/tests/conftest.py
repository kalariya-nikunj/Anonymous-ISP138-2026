"""Shared test setup. Every test runs OFFLINE: any network connection attempt fails the test."""

from __future__ import annotations

import socket
from datetime import datetime, timezone
from pathlib import Path

import pytest

from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "event_intel"
MANIFEST = FIXTURES / "manifest.json"


LOOPBACK = {"127.0.0.1", "localhost", "::1"}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests are offline. The only connections allowed are to this computer (the local website tests)."""
    real_connect, real_create = socket.socket.connect, socket.create_connection

    def connect(self, address, *args, **kwargs):
        if isinstance(address, tuple) and address[0] in LOOPBACK:
            return real_connect(self, address, *args, **kwargs)
        raise AssertionError("tests must not use the network")

    def create_connection(address, *args, **kwargs):
        if address[0] in LOOPBACK:
            return real_create(address, *args, **kwargs)
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket, "create_connection", create_connection)


@pytest.fixture
def registry():
    """The real source list, but with live retrieval OFF for every source,
    so tests behave the same whatever the owner has enabled."""
    reg = load_registry()
    for s in reg.sources.values():
        s.live_enabled = False
    return reg


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    yield c
    c.close()


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)
