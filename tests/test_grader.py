"""Grader correctness — we must trust the number before trusting any model."""

from __future__ import annotations

import pytest

from checkout.eval.grader import correct_product, grade
from checkout.tasks.generate import build_engine, generate_task
from checkout.tasks.scenarios import scenario_names

from .helpers import solve_optimally


@pytest.mark.parametrize("scenario", scenario_names())
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_optimal_solution_passes(scenario, seed):
    task = generate_task(scenario, seed)
    engine = solve_optimally(task)
    score = grade(engine, task)
    assert score.passed, f"{scenario}/{seed}: {score.detail}"
    assert score.composite == pytest.approx(1.0)


def test_fake_done_scores_zero():
    """The whole point: never clicking Pay = zero, no matter what the agent claims."""
    task = generate_task("deal", seed=0)
    engine = build_engine(task)  # untouched — nothing happened
    score = grade(engine, task)
    assert not score.order_placed
    assert not score.passed
    assert score.composite == 0.0


def test_wrong_product_fails_even_if_ordered():
    task = generate_task("starter", seed=0)
    engine = build_engine(task)
    # order a product that is NOT the correct one
    target = correct_product(task)
    wrong = next(p for p in task.products if p.id != target.id)
    engine.view_product(wrong.id)
    engine.add_to_cart()
    engine.ship_name_value = task.ship_name
    engine.ship_address_value = task.ship_address
    engine.place_order()
    score = grade(engine, task)
    assert score.order_placed  # they did place an order...
    assert not score.passed  # ...but the wrong one
    assert score.correct_product == 0.0


def test_overbuy_fails():
    task = generate_task("starter", seed=0)
    engine = build_engine(task)
    target = correct_product(task)
    extra = next(p for p in task.products if p.id != target.id and p.in_stock)
    engine.view_product(target.id)
    engine.add_to_cart()
    engine.view_product(extra.id)
    engine.add_to_cart()
    engine.ship_name_value = task.ship_name
    engine.ship_address_value = task.ship_address
    engine.place_order()
    score = grade(engine, task)
    assert score.correct_product == 1.0  # the right item is in there
    assert score.no_overbuy < 1.0  # but so is an extra
    assert not score.passed


def test_starter_passes_without_a_coupon():
    """The starter has no coupons — success means an order placed with none applied."""
    task = generate_task("starter", seed=0)
    engine = solve_optimally(task)
    score = grade(engine, task)
    assert engine.order_coupon is None
    assert score.coupon_applied == 1.0
    assert score.passed


def test_deal_requires_the_best_coupon():
    """The deal: applying a weaker code than the best fails the coupon subscore."""
    from checkout.eval.grader import correct_products

    task = generate_task("deal", seed=0)
    engine = build_engine(task)
    for target in correct_products(task):
        engine.view_product(target.id)
        engine.add_to_cart()
        engine.go_checkout()
        engine.coupon_value = "WELCOME"  # a real code, but not the biggest (ENDOFSEASON)
        engine.apply_coupon()
        engine.ship_name_value = task.ship_name
        engine.ship_address_value = task.ship_address
        engine.place_order()
    score = grade(engine, task)
    assert score.coupon_applied == 0.0
    assert not score.passed
