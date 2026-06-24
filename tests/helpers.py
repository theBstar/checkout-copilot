"""Shared test helpers: a reference solver that drives the engine to the optimal order."""

from __future__ import annotations

from checkout.eval.grader import correct_product
from checkout.store.engine import StoreEngine
from checkout.tasks.generate import Task, build_engine


def solve_optimally(task: Task) -> StoreEngine:
    """Drive the engine to the perfect outcome via its transition methods."""
    engine = build_engine(task)
    target = correct_product(task)

    engine.view_product(target.id)
    engine.add_to_cart()
    engine.go_cart()

    valid_codes = {c.code for c in task.coupons}
    if task.coupon_code in valid_codes:
        engine.coupon_value = task.coupon_code
        engine.apply_coupon()

    engine.go_checkout()
    engine.ship_name_value = task.ship_name
    engine.ship_address_value = task.ship_address
    engine.place_order()
    return engine
