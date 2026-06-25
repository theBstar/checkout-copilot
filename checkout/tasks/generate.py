"""Deterministically build a Task (the goal + the catalog it lives in) from (scenario, seed).

Uses a *local* random.Random(seed) — never the global RNG — so the same inputs always produce
the same task. Each requested item gets exactly one cheapest-in-stock answer, surrounded by
tempting look-alikes (wrong colour) and unrelated filler.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from ..store.catalog import CATEGORIES, COLORS, SIZES, Coupon, Product
from ..store.engine import StoreEngine
from .scenarios import SCENARIOS

# The deal task's three discount codes. The agent is NOT told the amounts — it discovers the
# best (ENDOFSEASON) by applying each at checkout and watching the total drop.
DEAL_COUPONS = [
    Coupon(code="WELCOME", discount=0.20),
    Coupon(code="BLACKFRIDAY", discount=0.30),
    Coupon(code="ENDOFSEASON", discount=0.40),
]

SHIP_NAME = "Alex Doe"
SHIP_ADDRESS = "1 Test Street, Springfield"


@dataclass(frozen=True)
class ItemSpec:
    """A description of something to buy — e.g. a red t-shirt (any size). `size=None` means
    size doesn't matter."""
    category: str
    color: str
    size: str | None

    def matches(self, p: Product) -> bool:
        if p.category != self.category or p.color != self.color:
            return False
        return self.size is None or p.size == self.size

    def text(self) -> str:
        base = f"{self.color} {self.category}"
        return base if self.size is None else f"{base} size {self.size}"


@dataclass(frozen=True)
class Task:
    scenario: str
    seed: int
    goal_text: str  # the plain-language instruction handed to the agent
    items: list[ItemSpec]  # what to buy
    products: list[Product]  # the catalog the agent shops in
    coupons: list[Coupon]  # the discount codes that exist in this store
    # "best" = find the biggest discount (the deal); "none" = no coupon involved (the starter).
    coupon_mode: str = "none"
    ship_name: str = SHIP_NAME
    ship_address: str = SHIP_ADDRESS


def _title(color: str, category: str) -> str:
    return f"{color.capitalize()} {category.capitalize()}"


def generate_task(scenario: str, seed: int) -> Task:
    cfg = SCENARIOS[scenario]
    rng = random.Random(f"{scenario}-{seed}")

    # --- what to buy + which coupons exist ---
    if cfg.kind == "starter":
        items = [ItemSpec("t-shirt", "red", None)]  # one red t-shirt, no coupons
        coupons: list[Coupon] = []
        coupon_mode = "none"
        goal = (
            "Buy a red t-shirt, then check out "
            f"(ship to {SHIP_NAME}, {SHIP_ADDRESS}) and place the order."
        )
    else:  # "deal"
        items = [ItemSpec("cap", "red", None), ItemSpec("t-shirt", "red", None)]
        coupons = list(DEAL_COUPONS)
        coupon_mode = "best"
        goal = (
            "Buy the cheapest in-stock red cap and the cheapest in-stock red t-shirt. "
            "Place a separate order for each (two checkouts), each at the lowest price you can "
            f"using the best discount code. Ship to {SHIP_NAME}, {SHIP_ADDRESS}."
        )

    # --- build the catalog: the right answers, look-alikes, and filler ---
    products: list[Product] = []
    used_prices: set[float] = set()
    counter = 0

    def next_price(low: int, high: int) -> float:
        while True:
            price = round(rng.uniform(low, high), 2)
            if price not in used_prices:
                used_prices.add(price)
                return price

    def add(cat: str, col: str, price: float, in_stock: bool) -> None:
        nonlocal counter
        sz = rng.choice(SIZES)  # the agent doesn't care about size, but products still have one
        products.append(Product(f"p{counter}", _title(col, cat), cat, col, sz, price, in_stock))
        counter += 1

    for spec in items:
        # in-stock matches — the cheapest is this item's correct answer
        for _ in range(cfg.n_matches):
            add(spec.category, spec.color, next_price(40, 90), True)
        # tempting look-alikes: same category, wrong colour
        for _ in range(cfg.n_wrong_attr):
            col = rng.choice([c for c in COLORS if c != spec.color])
            add(spec.category, col, next_price(20, 70), True)

    # unrelated filler (catalog clutter; some out of stock)
    item_cats = {s.category for s in items}
    for _ in range(cfg.n_filler):
        cat = rng.choice([c for c in CATEGORIES if c not in item_cats])
        add(cat, rng.choice(COLORS), next_price(15, 95), rng.random() < 0.85)

    rng.shuffle(products)

    return Task(
        scenario=scenario, seed=seed, goal_text=goal, items=items,
        products=products, coupons=coupons, coupon_mode=coupon_mode,
    )


def build_engine(task: Task) -> StoreEngine:
    engine = StoreEngine.from_lists(task.products, task.coupons)
    # the deal buys each item in its own checkout — the store enforces one item per order
    engine.single_item_checkout = task.coupon_mode == "best"
    return engine
