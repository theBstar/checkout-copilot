"""The persistent memory store + the remember tool."""

from __future__ import annotations

from checkout.memory import append_memory, clear_memory, load_memory
from checkout.tasks.generate import build_engine, generate_task
from checkout.tools import build_registry


def test_append_load_dedupe_clear(tmp_path):
    p = tmp_path / "memory.json"
    assert load_memory(p) == []
    append_memory("apply the coupon in the cart", p)
    append_memory("apply the coupon in the cart", p)  # duplicate ignored
    append_memory("check stock before adding", p)
    assert load_memory(p) == ["apply the coupon in the cart", "check stock before adding"]
    clear_memory(p)
    assert load_memory(p) == []


def test_remember_tool_only_in_memory_registry():
    assert "remember" not in build_registry().names()
    assert "remember" in build_registry(memory=True).names()


def test_remember_tool_writes(tmp_path, monkeypatch):
    import checkout.memory as mem
    monkeypatch.setattr(mem, "MEMORY_PATH", tmp_path / "memory.json")

    reg = build_registry(memory=True)
    engine = build_engine(generate_task("deal", seed=0))
    result = reg.execute("remember", {"note": "search by color+category to find items fast"}, engine)

    assert result.ok
    assert mem.load_memory() == ["search by color+category to find items fast"]
