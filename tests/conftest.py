"""Shared test fixtures."""

from __future__ import annotations

import pytest

from checkout import memory as memory_mod


@pytest.fixture(autouse=True)
def isolate_memory(tmp_path, monkeypatch):
    """Redirect the persistent memory file to a per-test temp path, so harness runs that
    record discovered discount codes (v4) never touch the real .runs/memory.json."""
    monkeypatch.setattr(memory_mod, "MEMORY_PATH", tmp_path / "memory.json")
