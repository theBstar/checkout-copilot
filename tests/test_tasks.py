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
    assert a.items == b.items


@pytest.mark.parametrize("scenario", scenario_names())
def test_has_unique_cheapest_in_stock_match(scenario):
    task = generate_task(scenario, seed=0)
    spec = task.items[0]  # ItemSpec.matches handles an unconstrained (None) size
    matches = [p for p in task.products if p.in_stock and spec.matches(p)]
    assert matches, "every task must have at least one in-stock matching product"
    prices = sorted(p.price for p in matches)
    # the correct answer is unambiguous (no tie for cheapest)
    if len(prices) > 1:
        assert prices[0] != prices[1]
    target = correct_product(task)
    assert target.in_stock and spec.matches(target)


def test_prices_are_unique():
    task = generate_task("deal", seed=3)
    prices = [p.price for p in task.products]
    assert len(prices) == len(set(prices))
