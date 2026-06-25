"""Harness loop plumbing — validated with a scripted fake model (no API calls).

Proves the five-chapter arc is wired right: every version completes an optimal single-item
purchase; v2's $20 gate blocks a cancelled order; v3's completion check nudges a fake-done
to actually finish.
"""

from __future__ import annotations

import pytest

from checkout.eval.grader import grade
from checkout.harness import HARNESSES, MEMORY_VERSIONS
from checkout.tasks.generate import build_engine, generate_task
from checkout.tools import build_registry

from .fake_model import FakeClient, end_turn, optimal_tool_script


def _registry(version):
    return build_registry(memory=version in MEMORY_VERSIONS)


@pytest.mark.parametrize("version", ["v0", "v1", "v2", "v3", "v4"])
@pytest.mark.parametrize("scenario", ["starter", "deal"])
def test_optimal_script_completes_purchase(version, scenario):
    task = generate_task(scenario, seed=0)
    engine = build_engine(task)
    client = FakeClient(optimal_tool_script(task))

    result = HARNESSES[version].run_agent(task, engine, _registry(version), client, max_steps=60)

    assert engine.payment_submitted, f"{version}/{scenario} did not place an order"
    score = grade(engine, task)
    assert score.passed, f"{version}/{scenario}: {score.detail}"
    assert result.stopped_reason in ("model_done", "verified")


def test_deal_buys_two_orders_with_best_coupon():
    """The deal: the optimal script places TWO orders, each on the best (ENDOFSEASON) code."""
    task = generate_task("deal", seed=0)
    engine = build_engine(task)
    client = FakeClient(optimal_tool_script(task))

    HARNESSES["v3"].run_agent(task, engine, build_registry(), client, max_steps=60)

    assert len(engine.orders) == 2
    assert all(o.coupon == "ENDOFSEASON" for o in engine.orders)
    assert grade(engine, task).passed


def test_demo_completes_one_tshirt_on_starter():
    """The `demo` version (the v0 agent) buys one red t-shirt on the gentle starter task."""
    from checkout.tasks.scenarios import scenario_for

    task = generate_task(scenario_for("demo"), seed=0)
    engine = build_engine(task)
    client = FakeClient(optimal_tool_script(task))

    HARNESSES["demo"].run_agent(task, engine, build_registry(), client, max_steps=40)

    assert len(engine.orders) == 1
    assert grade(engine, task).passed


def test_v2_cancel_blocks_order():
    """An order over $20 is gated; declining it means no order is placed."""
    task = generate_task("starter", seed=0)
    engine = build_engine(task)
    client = FakeClient(optimal_tool_script(task))

    HARNESSES["v2"].run_agent(
        task, engine, build_registry(), client, max_steps=40, approve=lambda summary: False
    )
    assert engine.total() > 20  # the gate's threshold actually applies here
    assert not engine.payment_submitted


def test_v3_completion_check_nudges_fake_done():
    """Model bails immediately (fake-done); v3 nudges it and it then completes."""
    task = generate_task("starter", seed=0)
    engine = build_engine(task)
    client = FakeClient([end_turn("All done!")] + optimal_tool_script(task))

    result = HARNESSES["v3"].run_agent(task, engine, build_registry(), client, max_steps=40)
    assert engine.payment_submitted
    assert result.stopped_reason == "verified"
