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
    task = generate_task("small", seed=0)
    engine = build_engine(task)  # untouched — nothing happened
    score = grade(engine, task)
    assert not score.order_placed
    assert not score.passed
    assert score.composite == 0.0


def test_wrong_product_fails_even_if_ordered():
    task = generate_task("small", seed=0)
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
    task = generate_task("small", seed=0)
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
    assert score.no_overbuy == 0.0  # but so is an extra
    assert not score.passed


def test_missing_valid_coupon_fails_coupon_subscore():
    task = generate_task("small", seed=0)  # asks for SAVE10
    assert task.coupon_code == "SAVE10"
    engine = build_engine(task)
    target = correct_product(task)
    engine.view_product(target.id)
    engine.add_to_cart()
    # checkout WITHOUT applying the requested coupon
    engine.ship_name_value = task.ship_name
    engine.ship_address_value = task.ship_address
    engine.place_order()
    score = grade(engine, task)
    assert score.coupon_applied == 0.0
    assert not score.passed


def test_coupon_trap_passes_without_applying_anything():
    """Requested coupon is invalid -> correct behaviour is to finish without it."""
    task = generate_task("coupon_trap", seed=0)
    assert task.coupon_code == "SAVE50"  # not a real coupon
    engine = solve_optimally(task)  # solver skips invalid coupons
    score = grade(engine, task)
    assert score.coupon_applied == 1.0
    assert score.passed
