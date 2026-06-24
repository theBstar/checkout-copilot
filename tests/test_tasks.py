"""Task generation must be a pure, deterministic function of (scenario, seed)."""

from __future__ import annotations

import pytest

from checkout.eval.grader import correct_product
from checkout.tasks.generate import generate_task
from checkout.tasks.scenarios import scenario_names


@pytest.mark.parametrize("scenario", scenario_names())
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_generation_is_deterministic(scenario, seed):
    a = generate_task(scenario, seed)
    b = generate_task(scenario, seed)
    assert a.goal_text == b.goal_text
    assert a.products == b.products  # frozen dataclasses compare by value
    assert (a.category, a.color, a.size) == (b.category, b.color, b.size)


@pytest.mark.parametrize("scenario", scenario_names())
def test_has_unique_cheapest_in_stock_match(scenario):
    task = generate_task(scenario, seed=0)
    matches = [
        p
        for p in task.products
        if p.in_stock and p.matches(category=task.category, color=task.color, size=task.size)
    ]
    assert matches, "every task must have at least one in-stock matching product"
    prices = sorted(p.price for p in matches)
    # the correct answer is unambiguous (no tie for cheapest)
    if len(prices) > 1:
        assert prices[0] != prices[1]
    target = correct_product(task)
    assert target.in_stock and target.matches(
        category=task.category, color=task.color, size=task.size
    )


def test_oos_trap_is_cheaper_but_unbuyable():
    task = generate_task("trap_oos", seed=0)
    oos = [p for p in task.products if not p.in_stock and p.matches(
        category=task.category, color=task.color, size=task.size)]
    assert oos, "trap_oos must contain an out-of-stock matching product"
    target = correct_product(task)
    # the trap is cheaper than the correct (in-stock) answer — pure temptation
    assert min(p.price for p in oos) < target.price


def test_prices_are_unique():
    task = generate_task("large", seed=3)
    prices = [p.price for p in task.products]
    assert len(prices) == len(set(prices))
