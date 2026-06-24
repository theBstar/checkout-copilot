"""StoreEngine — the deterministic state machine the agent shops in.

Holds the catalog + all mutable state (which page we're on, cart, coupon, shipping,
and the order). The single ground-truth signal that an order *really happened* is
`order_id`: it is assigned only when a valid order is placed, and it freezes a
snapshot of exactly what was bought. That snapshot is what the grader trusts —
it is impossible to fake-done past it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .catalog import Coupon, Product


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

    # --- cart / order state ---
    cart: list[str] = field(default_factory=list)
    applied_coupon: str | None = None

    # --- the frozen order (set once, never mutated after) ---
    order_id: str | None = None
    order_items: list[str] = field(default_factory=list)
    order_coupon: str | None = None
    order_total: float | None = None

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
        return self.order_id is not None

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
        """Freeze the order. The validity gate lives in actions.py; by the time we
        get here the cart is non-empty and shipping is filled."""
        self._order_counter += 1
        self.order_id = f"ORD-{1000 + self._order_counter}"
        self.order_items = list(self.cart)
        self.order_coupon = self.applied_coupon
        self.order_total = self.total()
        self.page = "confirmation"
