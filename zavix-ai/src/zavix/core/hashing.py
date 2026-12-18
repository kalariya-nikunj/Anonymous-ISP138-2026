"""Stable fingerprints for content, so we can tell 'same' from 'changed'."""

from __future__ import annotations

import hashlib
import re

_SPACE = re.compile(r"\s+")


def normalise_text(text: str | None) -> str:
    """Collapse whitespace so harmless spacing changes do not look like revisions."""
    return _SPACE.sub(" ", text or "").strip()


def sha256_text(*parts: str | None) -> str:
    joined = "\x1f".join(normalise_text(p) for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
