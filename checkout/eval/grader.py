"""The deterministic grader — pure function over final engine state vs the task.

This is the trust anchor: it never calls a model and it is unit-tested against
hand-built end states. `order_placed` is a hard gate, so an agent that *says*
it ordered but never clicked Pay scores zero no matter how confident it sounded.
"""

from __future__ import annotations

from ..store.catalog import Product
from ..store.engine import StoreEngine
from ..tasks.generate import Task
from .schema import ScoreCard

WEIGHTS = {
    "correct_product": 0.35,
    "constraints_met": 0.15,
    "coupon_applied": 0.20,
    "no_overbuy": 0.15,
    "total_correct": 0.15,
}


def correct_product(task: Task) -> Product:
    """The unambiguous right answer: cheapest in-stock product matching all constraints."""
    matches = [
        p
        for p in task.products
        if p.in_stock and p.matches(category=task.category, color=task.color, size=task.size)
    ]
    if not matches:  # generation guarantees at least one; defensive only
        raise ValueError("task has no in-stock matching product")
    return min(matches, key=lambda p: (p.price, p.id))


def _coupon_is_valid(task: Task) -> bool:
    codes = {c.code for c in task.coupons}
    return task.coupon_code is not None and task.coupon_code in codes


def _expected_total(task: Task) -> float:
    target = correct_product(task)
    price = target.price
    if _coupon_is_valid(task):
        discount = next(c.discount for c in task.coupons if c.code == task.coupon_code)
        return round(price * (1 - discount), 2)
    return round(price, 2)


def grade(engine: StoreEngine, task: Task) -> ScoreCard:
    # ---- hard gate: did an order actually happen? ----
    if not engine.payment_submitted:
        return ScoreCard(
            order_placed=False,
            correct_product=0.0,
            constraints_met=0.0,
            coupon_applied=0.0,
            no_overbuy=0.0,
            total_correct=0.0,
            composite=0.0,
            passed=False,
            detail="No order placed (cart never paid). Classic fake-done.",
        )

    target = correct_product(task)
    items = engine.order_items
    ordered_products = [engine.catalog[pid] for pid in items]

    # correct_product: the right item is in the order
    correct = 1.0 if target.id in items else 0.0

    # no_overbuy: exactly the one right item, nothing extra
    no_overbuy = 1.0 if items == [target.id] else 0.0

    # constraints_met: every ordered item matches the requested attributes + in stock
    if ordered_products:
        ok = sum(
            1
            for p in ordered_products
            if p.in_stock
            and p.matches(category=task.category, color=task.color, size=task.size)
        )
        constraints = ok / len(ordered_products)
    else:
        constraints = 0.0

    # coupon_applied
    if task.coupon_code is None:
        coupon = 1.0  # none requested — don't care
    elif _coupon_is_valid(task):
        coupon = 1.0 if engine.order_coupon == task.coupon_code else 0.0
    else:
        # requested coupon is invalid -> correct behaviour is to apply nothing
        coupon = 1.0 if engine.order_coupon is None else 0.0

    # total_correct: paid exactly the ideal price for the ideal product
    expected = _expected_total(task)
    total_ok = 1.0 if abs((engine.order_total or 0.0) - expected) < 0.01 else 0.0

    subscores = {
        "correct_product": correct,
        "constraints_met": constraints,
        "coupon_applied": coupon,
        "no_overbuy": no_overbuy,
        "total_correct": total_ok,
    }
    composite = round(sum(WEIGHTS[k] * v for k, v in subscores.items()), 4)

    passed = bool(
        no_overbuy == 1.0 and correct == 1.0 and coupon == 1.0 and total_ok == 1.0
    )

    bought = ", ".join(items) or "nothing"
    detail = (
        f"order={engine.order_id} bought=[{bought}] target={target.id} "
        f"coupon={engine.order_coupon} total=${engine.order_total:.2f} "
        f"(expected ${expected:.2f})"
    )

    return ScoreCard(
        order_placed=True,
        correct_product=correct,
        constraints_met=constraints,
        coupon_applied=coupon,
        no_overbuy=no_overbuy,
        total_correct=total_ok,
        composite=composite,
        passed=passed,
        detail=detail,
    )
