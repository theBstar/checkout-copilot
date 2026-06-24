"""Append-only transcript of everything a run did — so every score is auditable
and the docs can quote real failures/fixes verbatim."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class Transcript:
    def __init__(self, path: Path | None = None):
        self.path = path
        self.events: list[dict] = []
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # truncate any prior file for this run
            self.path.write_text("", encoding="utf-8")

    def log(self, kind: str, **payload: Any) -> None:
        event = {"kind": kind, **payload}
        self.events.append(event)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, default=str, sort_keys=True) + "\n")

    @classmethod
    def disabled(cls) -> "Transcript":
        return cls(path=None)
