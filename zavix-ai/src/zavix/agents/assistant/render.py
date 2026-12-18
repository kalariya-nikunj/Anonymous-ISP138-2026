"""Render an Answer in one language by filling that language's templates."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from . import LANGUAGES
from .answer import Answer, Item

ROOT = Path(__file__).resolve().parents[4]
PHRASES_FILE = ROOT / "config" / "assistant_phrases.toml"
CONCISE_LIMIT = 3
_SLOT = re.compile(r"\{(\w+)\}")


def load_phrases(path: Path | None = None) -> dict[str, dict[str, str]]:
    phrases = tomllib.loads((path or PHRASES_FILE).read_text(encoding="utf-8"))
    missing = [lang for lang in LANGUAGES if lang not in phrases]
    if missing:
        raise ValueError(f"phrase file has no section for: {', '.join(missing)}")
    return phrases


def slots_of(template: str) -> set[str]:
    return set(_SLOT.findall(template))


def _item(p: dict[str, str], it: Item) -> str:
    values = dict(it.slots)
    for slot, key in it.phrase_slots.items():
        values[slot] = p.get(key, key)
    text = p[it.key].format(**values)
    if it.caveats:
        text += " ⚠ " + "; ".join(p[f"caveat_{c}"] for c in it.caveats)
    if it.citations:
        text += " [" + ", ".join(it.citations) + "]"
    return f"- {text}"


def render(answer: Answer, lang: str, detailed: bool = False, phrases: dict | None = None) -> str:
    p = (phrases or load_phrases())[lang]
    if answer.refused:
        return "\n".join([p["order_refusal"], "", f"_{p['disclaimer']}_"])
    L = []
    if answer.test_data:
        L += [f"> {p['banner_test']}", ""]
    L.append(f"_{p['as_of'].format(when=answer.as_of)}_")
    if answer.held_back:
        L.append(f"_{p['held_back'].format(count=answer.held_back)}_")
    L.append("")
    if not answer.sections:
        L += [p["help"], ""]
    for s in answer.sections:
        L += [f"## {p[s.key].format(count=s.count if s.count is not None else '')}".replace(" ()", ""), ""]
        items = s.items if detailed else s.items[:CONCISE_LIMIT]
        L += [_item(p, it) for it in items]
        if not s.items and not s.notes:
            L.append(f"- {p['nothing']}")
        if len(items) < len(s.items):
            L.append(f"- {p['more_items'].format(count=len(s.items) - len(items))}")
        lines = s.english_lines if detailed else s.english_lines[:CONCISE_LIMIT]
        L += [f"  - (EN) {x}" for x in lines]
        if len(lines) < len(s.english_lines):
            L.append(f"  - {p['more_items'].format(count=len(s.english_lines) - len(lines))}")
        L += [f"_{p[n]}_" for n in s.notes]
        L.append("")
    L.append(f"_{p['disclaimer']}_")
    return "\n".join(L)
