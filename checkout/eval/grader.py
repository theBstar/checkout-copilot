"""The deterministic grader — pure function over final engine state vs the task.

Trust anchor of the whole demo: it never calls a model and is unit-tested against
hand-built end states. `order_placed` is a hard gate, and for multi-item tasks the
order must contain exactly the right product for every requested item — nothing
missing, nothing extra.
"""

from __future__ import annotations

from collections import Counter

from ..store.catalog import Product
from ..store.engine import StoreEngine
from ..tasks.generate import ItemSpec, Task
from .schema import ScoreCard

WEIGHTS = {
    "correct_product": 0.35,
    "constraints_met": 0.15,
    "coupon_applied": 0.20,
    "no_overbuy": 0.15,
    "total_correct": 0.15,
}


def cheapest_match(task: Task, spec: ItemSpec) -> Product:
    matches = [p for p in task.products if p.in_stock and spec.matches(p)]
    if not matches:
        raise ValueError(f"no in-stock product matches {spec}")
    return min(matches, key=lambda p: (p.price, p.id))


def correct_products(task: Task) -> list[Product]:
    """The right answer: the cheapest in-stock match for each requested item."""
    return [cheapest_match(task, spec) for spec in task.items]


def correct_product(task: Task) -> Product:
    """Back-compat: the first requested item's answer."""
    return correct_products(task)[0]


def expected_coupon(task: Task) -> str | None:
    """The code the optimal play applies: the biggest discount when the task is to find the
    best (the deal), or None when there's no coupon to use (the starter)."""
    if task.coupon_mode == "best" and task.coupons:
        return max(task.coupons, key=lambda c: c.discount).code
    return None


def _discount_of(task: Task, code: str | None) -> float:
    return next((c.discount for c in task.coupons if c.code == code), 0.0)


def _expected_total(task: Task) -> float:
    # Mirror the engine's arithmetic exactly (discount rounded separately) so the comparison
    # is penny-accurate. "best" mode = one order per item; otherwise one order with all items.
    disc = _discount_of(task, expected_coupon(task))
    targets = correct_products(task)
    if task.coupon_mode == "best":
        return round(sum(round(p.price - round(p.price * disc, 2), 2) for p in targets), 2)
    subtotal = round(sum(p.price for p in targets), 2)
    return round(subtotal - round(subtotal * disc, 2), 2)


def grade(engine: StoreEngine, task: Task) -> ScoreCard:
    if not engine.payment_submitted:
        return ScoreCard(
            order_placed=False, correct_product=0.0, constraints_met=0.0,
            coupon_applied=0.0, no_overbuy=0.0, total_correct=0.0,
            composite=0.0, passed=False,
            detail="No order placed (cart never paid). Classic fake-done.",
        )

    targets = correct_products(task)
    want = Counter(t.id for t in targets)
    got = Counter(engine.order_items)  # aggregate across every placed order

    covered = sum((want & got).values())
    correct = covered / len(targets)
    no_overbuy = 1.0 if all(got[k] <= want[k] for k in got) else (covered / max(sum(got.values()), 1))

    ordered = [engine.catalog[pid] for pid in engine.order_items]
    if ordered:
        ok = sum(1 for p in ordered if p.in_stock and any(s.matches(p) for s in task.items))
        constraints = ok / len(ordered)
    else:
        constraints = 0.0

    if task.coupon_mode == "best":
        # the deal: every order must use the best discount code
        best = expected_coupon(task)
        coupon = 1.0 if engine.orders and all(o.coupon == best for o in engine.orders) else 0.0
    else:
        # the starter: no coupon to use, so success means none was applied
        coupon = 1.0 if engine.order_coupon is None else 0.0

    expected = _expected_total(task)
    total_ok = 1.0 if abs((engine.order_total or 0.0) - expected) < 0.01 else 0.0

    # the deal wants each item bought in its own checkout (two separate orders)
    structure_ok = len(engine.orders) == len(targets) if task.coupon_mode == "best" else True

    subscores = {
        "correct_product": correct, "constraints_met": constraints,
        "coupon_applied": coupon, "no_overbuy": no_overbuy, "total_correct": total_ok,
    }
    composite = round(sum(WEIGHTS[k] * v for k, v in subscores.items()), 4)
    passed = bool(got == want and coupon == 1.0 and total_ok == 1.0 and structure_ok)

    detail = (
        f"orders={[o.order_id for o in engine.orders]} bought={engine.order_items} "
        f"targets={[t.id for t in targets]} coupons={[o.coupon for o in engine.orders]} "
        f"total=${engine.order_total:.2f} (expected ${expected:.2f})"
    )
    return ScoreCard(
        order_placed=True, correct_product=correct, constraints_met=constraints,
        coupon_applied=coupon, no_overbuy=no_overbuy, total_correct=total_ok,
        composite=composite, passed=passed, detail=detail,
    )
