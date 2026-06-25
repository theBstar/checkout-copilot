"""Shared test helpers: a reference solver that drives the engine to the optimal order."""

from __future__ import annotations

from checkout.eval.grader import correct_products, expected_coupon
from checkout.store.engine import StoreEngine
from checkout.tasks.generate import Task, build_engine


def solve_optimally(task: Task) -> StoreEngine:
    """Drive the engine to the perfect outcome: buy every requested item at its cheapest match
    with the best discount code. In "best" mode each item is its own order (two checkouts)."""
    engine = build_engine(task)
    code = expected_coupon(task)

    def buy(targets) -> None:
        for t in targets:
            engine.view_product(t.id)
            engine.add_to_cart()
        engine.go_checkout()
        if code:
            engine.coupon_value = code
            engine.apply_coupon()
        engine.ship_name_value = task.ship_name
        engine.ship_address_value = task.ship_address
        engine.place_order()

    targets = correct_products(task)
    if task.coupon_mode == "best":
        for t in targets:
            buy([t])  # one order per item — two separate checkouts
    else:
        buy(targets)
    return engine
