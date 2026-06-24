"""Harness loop plumbing — validated with a scripted fake model (no API calls).

These prove the loops are wired correctly (tool dispatch, message bookkeeping,
verification gating, approval gating). The *reliability* claims are proven later by
the real eval; here we just guarantee the machinery works.
"""

from __future__ import annotations

import pytest

from checkout.eval.grader import grade
from checkout.harness import HARNESSES
from checkout.tools import build_registry
from checkout.tasks.generate import build_engine, generate_task

from .fake_model import end_turn, optimal_tool_script


@pytest.mark.parametrize("version", ["v1", "v2", "v3", "v4", "v5"])
def test_optimal_script_places_correct_order(version):
    task = generate_task("small", seed=0)
    engine = build_engine(task)
    client = optimal_client(optimal_tool_script(task))
    registry = build_registry()

    result = HARNESSES[version].run_agent(task, engine, registry, client, max_steps=40)

    assert engine.payment_submitted, f"{version} did not place an order"
    score = grade(engine, task)
    assert score.passed, f"{version}: {score.detail}"
    assert result.stopped_reason in ("model_done", "verified")


def test_v3_rejects_fake_done_then_finishes():
    """Model 'ends turn' immediately (fake-done); verifier must push it to actually buy."""
    task = generate_task("tiny", seed=0)
    engine = build_engine(task)
    # First the model bails with no actions; then it gets a second chance and completes.
    script = [end_turn("I have placed your order!")] + optimal_tool_script(task)
    client = optimal_client(script)

    result = HARNESSES["v3"].run_agent(task, engine, build_registry(), client, max_steps=40)

    assert engine.payment_submitted
    assert result.stopped_reason == "verified"


def test_v1_trusts_fake_done_and_fails():
    """Same fake-done first move, but v1 has no verifier -> it stops, unbought."""
    task = generate_task("tiny", seed=0)
    engine = build_engine(task)
    client = optimal_client([end_turn("Order placed!")])

    result = HARNESSES["v1"].run_agent(task, engine, build_registry(), client, max_steps=40)

    assert not engine.payment_submitted
    assert result.stopped_reason == "model_done"
    assert not grade(engine, task).passed


def test_v5_declined_payment_blocks_order():
    task = generate_task("tiny", seed=0)
    engine = build_engine(task)
    client = optimal_client(optimal_tool_script(task))

    HARNESSES["v5"].run_agent(
        task, engine, build_registry(), client,
        max_steps=40, approval="on-request", approve=lambda summary: False,
    )
    assert not engine.payment_submitted  # payment was declined


# --- helper ---
def optimal_client(script):
    from .fake_model import FakeClient

    return FakeClient(script)
