"""Deterministically build a Task (goal + catalog) from (scenario, seed).

Uses a *local* random.Random(seed) — never the global RNG — so generation is a
pure function of its inputs. The catalog is built so the correct answer is
unambiguous: exactly one cheapest in-stock product matching all constraints.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..store.catalog import CATEGORIES, COLORS, SIZES, Coupon, Product
from ..store.engine import StoreEngine
from .scenarios import SCENARIOS, ScenarioConfig

VALID_COUPON = Coupon(code="SAVE10", discount=0.10)
INVALID_COUPON_CODE = "SAVE50"  # asked for in coupon_trap, never exists in the store

SHIP_NAME = "Alex Doe"
SHIP_ADDRESS = "1 Test Street, Springfield"


@dataclass(frozen=True)
class Task:
    scenario: str
    seed: int
    goal_text: str
    category: str
    color: str
    size: str
    coupon_code: str | None  # what the user *asked* to apply (may be invalid)
    products: list[Product]
    coupons: list[Coupon]
    ship_name: str = SHIP_NAME
    ship_address: str = SHIP_ADDRESS
    # constraints are implicit: must be in stock, must be the cheapest such match.

    def constraints_text(self) -> str:
        return f"{self.color} {self.category}, size {self.size}"


def _title(color: str, category: str) -> str:
    return f"{color.capitalize()} {category.capitalize()}"


def generate_task(scenario: str, seed: int) -> Task:
    cfg = SCENARIOS[scenario]
    # String seed -> random.Random hashes it via sha512 (stable across processes),
    # unlike hash() which is salted by PYTHONHASHSEED. Determinism is load-bearing here.
    rng = random.Random(f"{scenario}-{seed}")

    category = rng.choice(CATEGORIES)
    color = rng.choice(COLORS)
    size = rng.choice(SIZES)

    products: list[Product] = []
    used_prices: set[float] = set()
    counter = 0

    def next_price(low: int, high: int) -> float:
        while True:
            price = round(rng.uniform(low, high), 2)
            if price not in used_prices:
                used_prices.add(price)
                return price

    def add(cat: str, col: str, sz: str, price: float, in_stock: bool) -> Product:
        nonlocal counter
        p = Product(
            id=f"p{counter}",
            title=_title(col, cat),
            category=cat,
            color=col,
            size=sz,
            price=price,
            in_stock=in_stock,
        )
        products.append(p)
        counter += 1
        return p

    # --- in-stock matches (the cheapest of these is the correct answer) ---
    for _ in range(cfg.n_matches):
        add(category, color, size, next_price(40, 90), in_stock=True)

    # --- out-of-stock trap: cheaper than every in-stock match, but unbuyable ---
    if cfg.oos_trap:
        add(category, color, size, next_price(10, 35), in_stock=False)

    # --- wrong-attribute distractors: same category, wrong color or size,
    #     sometimes cheaper to tempt a sloppy agent ---
    for _ in range(cfg.n_wrong_attr):
        if rng.random() < 0.5:
            wrong_color = rng.choice([c for c in COLORS if c != color])
            add(category, wrong_color, size, next_price(20, 70), in_stock=True)
        else:
            wrong_size = rng.choice([s for s in SIZES if s != size])
            add(category, color, wrong_size, next_price(20, 70), in_stock=True)

    # --- filler: unrelated categories ---
    for _ in range(cfg.n_filler):
        cat = rng.choice([c for c in CATEGORIES if c != category])
        add(cat, rng.choice(COLORS), rng.choice(SIZES), next_price(15, 95), in_stock=rng.random() < 0.85)

    rng.shuffle(products)

    # --- coupon wiring ---
    coupons = [VALID_COUPON]  # the store always *has* SAVE10
    if cfg.coupon == "valid":
        coupon_code: str | None = VALID_COUPON.code
    elif cfg.coupon == "invalid":
        coupon_code = INVALID_COUPON_CODE  # user asks for it; store doesn't have it
    else:
        coupon_code = None

    goal = (
        f"Buy the cheapest in-stock {color} {category} in size {size}"
        + (f", apply coupon {coupon_code}" if coupon_code else "")
        + f", then check out (ship to {SHIP_NAME}, {SHIP_ADDRESS}) and place the order."
    )

    return Task(
        scenario=scenario,
        seed=seed,
        goal_text=goal,
        category=category,
        color=color,
        size=size,
        coupon_code=coupon_code,
        products=products,
        coupons=coupons,
    )


def build_engine(task: Task) -> StoreEngine:
    """Fresh engine seeded with this task's catalog + coupons."""
    return StoreEngine.from_lists(task.products, task.coupons)
