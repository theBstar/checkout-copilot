"""StoreEngine — the pretend store the agent shops in.

Think of this as a tiny fake e-commerce site with no real browser: it just tracks state in
memory — which page we're on, what's in the cart, which coupon is applied, the shipping info,
and every order placed. It's *deterministic*: the same inputs always produce the same store,
so runs are reproducible.

The one source of truth that an order REALLY happened is the `orders` list. We only add to it
when a valid order is placed, and each entry is a frozen snapshot of exactly what was bought
(items + coupon + total). The grader trusts only this list — so an agent can't claim "all
done!" without actually having checked out. A session can place several orders (the deal task
buys each item in its own checkout); placing one empties the cart, so the same cart can't be
paid for twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .catalog import Coupon, Product


@dataclass(frozen=True)
class Order:
    """A frozen snapshot of one completed checkout."""
    order_id: str
    items: tuple[str, ...]
    coupon: str | None
    total: float


@dataclass
class StoreEngine:
    catalog: dict[str, Product]
    coupons: dict[str, Coupon]

    # --- navigation / transient UI state ---
    page: str = "results"
    query: str = ""
    current_pid: str | None = None

    # input-box values the agent has typed (consumed by the matching button)
    search_value: str = ""
    coupon_value: str = ""
    ship_name_value: str = ""
    ship_address_value: str = ""

    # express checkout: one item per order (the deal buys each item in its own checkout)
    single_item_checkout: bool = False

    # --- cart / order state ---
    cart: list[str] = field(default_factory=list)
    applied_coupon: str | None = None

    # --- frozen orders (appended once each, never mutated after) ---
    orders: list[Order] = field(default_factory=list)

    _order_counter: int = 0

    # ---- construction ----
    @classmethod
    def from_lists(
        cls, products: list[Product], coupons: list[Coupon]
    ) -> "StoreEngine":
        return cls(
            catalog={p.id: p for p in products},
            coupons={c.code: c for c in coupons},
        )

    # ---- derived views ----
    @property
    def payment_submitted(self) -> bool:
        return bool(self.orders)

    @property
    def last_order(self) -> Order | None:
        return self.orders[-1] if self.orders else None

    # back-compat single-order accessors (aggregate across all placed orders)
    @property
    def order_id(self) -> str | None:
        return self.orders[-1].order_id if self.orders else None

    @property
    def order_items(self) -> list[str]:
        return [pid for o in self.orders for pid in o.items]

    @property
    def order_coupon(self) -> str | None:
        return self.orders[-1].coupon if self.orders else None

    @property
    def order_total(self) -> float | None:
        return round(sum(o.total for o in self.orders), 2) if self.orders else None

    def search_results(self) -> list[Product]:
        """Products matching the current query (substring over title/category/color)."""
        q = self.query.strip().lower()
        products = sorted(self.catalog.values(), key=lambda p: (p.price, p.id))
        if not q:
            return products
        terms = q.split()
        return [
            p
            for p in products
            if all(
                t in f"{p.title} {p.category} {p.color} {p.size}".lower()
                for t in terms
            )
        ]

    def current_product(self) -> Product | None:
        return self.catalog.get(self.current_pid) if self.current_pid else None

    def subtotal(self) -> float:
        return round(sum(self.catalog[pid].price for pid in self.cart), 2)

    def discount_amount(self) -> float:
        if not self.applied_coupon:
            return 0.0
        frac = self.coupons[self.applied_coupon].discount
        return round(self.subtotal() * frac, 2)

    def total(self) -> float:
        return round(self.subtotal() - self.discount_amount(), 2)

    # ---- transitions (called by actions.py after the element is validated) ----
    def do_search(self) -> None:
        self.query = self.search_value
        self.page = "results"

    def view_product(self, pid: str) -> None:
        self.current_pid = pid
        self.page = "product"

    def add_to_cart(self) -> None:
        self.cart.append(self.current_pid)

    def go_home(self) -> None:
        self.page = "results"

    def go_cart(self) -> None:
        self.page = "cart"

    def remove_from_cart(self, pid: str) -> None:
        if pid in self.cart:
            self.cart.remove(pid)

    def apply_coupon(self) -> None:
        self.applied_coupon = self.coupon_value

    def go_checkout(self) -> None:
        self.page = "checkout"

    def place_order(self) -> None:
        """Freeze one order and append it. The validity gate lives in actions.py; by the
        time we get here the cart is non-empty and shipping is filled. Placing empties the
        cart and clears the coupon, so the next checkout starts clean (and the same cart
        can't be paid for twice)."""
        self._order_counter += 1
        self.orders.append(Order(
            order_id=f"ORD-{1000 + self._order_counter}",
            items=tuple(self.cart),
            coupon=self.applied_coupon,
            total=self.total(),
        ))
        self.cart = []
        self.applied_coupon = None
        self.coupon_value = ""
        self.page = "confirmation"
