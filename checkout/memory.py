"""Persistent agent memory — a tiny list of notes the agent saves and reads back.

Stored as JSON under .runs/ (bind-mounted out of the container) so learning compounds
across runs. Deliberately dead simple: a deduped list of short strings.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import config

MEMORY_PATH = config.RUNS_DIR / "memory.json"


def load_memory(path: Path | None = None) -> list[str]:
    p = path or MEMORY_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return [str(x) for x in data] if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def append_memory(note: str, path: Path | None = None) -> list[str]:
    p = path or MEMORY_PATH
    notes = load_memory(p)
    note = (note or "").strip()
    if note and note not in notes:
        notes.append(note)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(notes, indent=2), encoding="utf-8")
    return notes


def clear_memory(path: Path | None = None) -> None:
    p = path or MEMORY_PATH
    if p.exists():
        p.unlink()
