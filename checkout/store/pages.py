"""Render the engine's current state as an accessibility tree.

`render(engine)` is the single source of truth for *what elements exist right now*.
Both the agent (via `observe`) and the action validator (via `click`/`type`) read
from here, so the agent can never act on an element that isn't really on the page.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .engine import StoreEngine

# Results shown per page. High enough that a search for the requested "{color}
# {category}" always surfaces the correct answer (no hidden "next page" trap — a task
# must be solvable, so failures are attributable to the model or harness, not the store).
# A long, cluttered list is the honest way to stress context management (v3 ledger).
PAGE_SIZE = 12


@dataclass
class Element:
    id: str
    role: str  # "link" | "button" | "input" | "text" | "product"
    text: str
    state: dict = field(default_factory=dict)  # e.g. {"value": "M"}, {"disabled": True}

    def to_dict(self) -> dict:
        d = {"id": self.id, "role": self.role, "text": self.text}
        if self.state:
            d["state"] = self.state
        return d


@dataclass
class Page:
    name: str
    elements: list[Element]

    def ids(self) -> set[str]:
        return {e.id for e in self.elements}

    def get(self, element_id: str) -> Element | None:
        for e in self.elements:
            if e.id == element_id:
                return e
        return None

    def to_dict(self) -> dict:
        return {"page": self.name, "elements": [e.to_dict() for e in self.elements]}


def _nav(engine: StoreEngine) -> list[Element]:
    """Persistent header nav present on every page except confirmation."""
    return [
        Element("nav_search", "link", "Search products"),
        Element(
            "nav_cart", "link", f"Cart ({len(engine.cart)})", {"items": len(engine.cart)}
        ),
    ]


def _promo_codes(engine: StoreEngine) -> str:
    """The available promo-code *names* — discounts are deliberately NOT shown, so the
    agent has to apply one to discover how much it saves."""
    return ", ".join(sorted(engine.coupons))


def render(engine: StoreEngine) -> Page:
    name = engine.page
    if name == "results":
        return _render_results(engine)
    if name == "product":
        return _render_product(engine)
    if name == "cart":
        return _render_cart(engine)
    if name == "checkout":
        return _render_checkout(engine)
    if name == "confirmation":
        return _render_confirmation(engine)
    raise ValueError(f"unknown page {name!r}")


def _render_results(engine: StoreEngine) -> Page:
    els: list[Element] = _nav(engine)
    els.append(Element("search_box", "input", "Search", {"value": engine.search_value}))
    els.append(Element("search_btn", "button", "Search"))
    if engine.coupons:
        els.append(Element(
            "promo_banner", "text",
            f"\U0001f3f7 Promo codes available at checkout: {_promo_codes(engine)}",
        ))

    results = engine.search_results()[:PAGE_SIZE]
    if not results:
        els.append(Element("no_results", "text", "No products match your search."))
    for p in results:
        stock = "in stock" if p.in_stock else "OUT OF STOCK"
        els.append(
            Element(
                f"view_{p.id}",
                "product",
                f"{p.title} — {p.color}, size {p.size} — ${p.price:.2f} ({stock})",
                {
                    "price": p.price,
                    "color": p.color,
                    "size": p.size,
                    "in_stock": p.in_stock,
                },
            )
        )
    return Page(name="results", elements=els)


def _render_product(engine: StoreEngine) -> Page:
    els: list[Element] = _nav(engine)
    p = engine.current_product()
    if p is None:
        els.append(Element("missing", "text", "Product not found."))
        return Page("product", els)
    stock = "in stock" if p.in_stock else "OUT OF STOCK"
    els.append(
        Element(
            "product_info",
            "text",
            f"{p.title} — {p.color}, size {p.size} — ${p.price:.2f} ({stock})",
            {"price": p.price, "color": p.color, "size": p.size, "in_stock": p.in_stock},
        )
    )
    if p.in_stock:
        els.append(Element("add_to_cart", "button", "Add to cart"))
    else:
        els.append(
            Element("add_to_cart", "button", "Add to cart", {"disabled": True})
        )
    return Page("product", els)


def _render_cart(engine: StoreEngine) -> Page:
    els: list[Element] = _nav(engine)
    if not engine.cart:
        els.append(Element("empty_cart", "text", "Your cart is empty."))
        return Page("cart", els)
    for pid in engine.cart:
        p = engine.catalog[pid]
        els.append(
            Element(
                f"item_{pid}",
                "text",
                f"{p.title} — {p.color}, size {p.size} — ${p.price:.2f}",
            )
        )
        els.append(Element(f"remove_{pid}", "button", f"Remove {p.title}"))
    els.append(Element("subtotal", "text", f"Subtotal ${engine.subtotal():.2f}"))
    els.append(Element("checkout", "button", "Proceed to checkout"))
    return Page("cart", els)


def _render_checkout(engine: StoreEngine) -> Page:
    els: list[Element] = _nav(engine)
    els.append(Element("ship_name", "input", "Full name", {"value": engine.ship_name_value}))
    els.append(
        Element("ship_address", "input", "Shipping address", {"value": engine.ship_address_value})
    )
    # Promo codes live here. Names only — apply one to see how much it takes off.
    if engine.coupons:
        els.append(Element(
            "promo_codes", "text",
            f"Promo codes you can try: {_promo_codes(engine)} "
            f"(apply one to see your discount — pick the biggest)",
        ))
    els.append(Element("coupon_box", "input", "Coupon code", {"value": engine.coupon_value}))
    els.append(Element("apply_coupon", "button", "Apply coupon"))
    # Once a code is applied we reveal how much it took off (in % too) — that's the discovery.
    # The promo list above still shows names only, so each code's value is learned by applying.
    if engine.applied_coupon:
        pct = round(engine.coupons[engine.applied_coupon].discount * 100)
        coupon_str = f"discount ${engine.discount_amount():.2f} ({pct}% off, coupon: {engine.applied_coupon})"
    else:
        coupon_str = "discount $0.00 (coupon: none)"
    els.append(
        Element(
            "totals",
            "text",
            f"Subtotal ${engine.subtotal():.2f} — {coupon_str} — total ${engine.total():.2f}",
        )
    )
    els.append(Element("place_order", "button", "Place order & pay"))
    return Page("checkout", els)


def _render_confirmation(engine: StoreEngine) -> Page:
    o = engine.last_order
    text = (
        f"Order {o.order_id} confirmed. Total charged ${o.total:.2f}." if o else "No order."
    )
    els = [
        Element(
            "confirmation", "text", text,
            {"order_id": o.order_id, "total": o.total} if o else {},
        ),
        Element("nav_search", "link", "Continue shopping"),
    ]
    return Page("confirmation", els)
