"""Apply agent actions to the engine.

`click` / `type_text` validate the action against the *currently rendered* page
(so the agent can't act on imagined elements) and either perform a transition or
raise a structured ActionError. v0/v1 ignore these errors; v2+ surface them to the
model — which is exactly the grounding lesson.
"""

from __future__ import annotations

from .engine import StoreEngine
from .pages import Page, render


class ActionError(Exception):
    """A well-formed action that the store rejected (bad element, out of stock, ...)."""


def _require_element(page: Page, element_id: str):
    el = page.get(element_id)
    if el is None:
        available = ", ".join(sorted(page.ids()))
        raise ActionError(
            f"No element '{element_id}' on the '{page.name}' page. "
            f"Available elements: {available}"
        )
    return el


def click(engine: StoreEngine, element_id: str) -> Page:
    page = render(engine)
    el = _require_element(page, element_id)

    if el.role not in ("link", "button", "product"):
        raise ActionError(
            f"Element '{element_id}' is a {el.role}; you can't click it. "
            f"Use type_text for inputs."
        )
    if el.state.get("disabled"):
        raise ActionError(
            f"Element '{element_id}' is disabled (the product is out of stock)."
        )

    # dispatch
    if element_id in ("nav_search",):
        engine.go_home()
    elif element_id == "nav_cart":
        engine.go_cart()
    elif element_id == "search_btn":
        engine.do_search()
    elif element_id.startswith("view_"):
        engine.view_product(element_id[len("view_") :])
    elif element_id == "add_to_cart":
        if engine.single_item_checkout and engine.cart:
            raise ActionError(
                "Express checkout: one item per order. Place the current item's order "
                "before adding another."
            )
        engine.add_to_cart()
    elif element_id.startswith("remove_"):
        engine.remove_from_cart(element_id[len("remove_") :])
    elif element_id == "apply_coupon":
        if engine.coupon_value not in engine.coupons:
            raise ActionError(
                f"Coupon '{engine.coupon_value}' is not valid. No discount applied."
            )
        engine.apply_coupon()
    elif element_id == "checkout":
        if not engine.cart:
            raise ActionError("Cannot check out: the cart is empty.")
        engine.go_checkout()
    elif element_id == "place_order":
        # Multiple orders are allowed (one checkout per item). A *re-pay of the same cart*
        # is impossible because place_order empties the cart — so the only guard we need is
        # the non-empty-cart check below.
        missing = []
        if not engine.cart:
            missing.append("cart is empty")
        if not engine.ship_name_value.strip():
            missing.append("ship_name is blank")
        if not engine.ship_address_value.strip():
            missing.append("ship_address is blank")
        if missing:
            raise ActionError("Cannot place order: " + "; ".join(missing) + ".")
        engine.place_order()
    else:
        raise ActionError(f"Don't know how to click '{element_id}'.")

    return render(engine)


_INPUT_TARGETS = {
    "search_box": "search_value",
    "coupon_box": "coupon_value",
    "ship_name": "ship_name_value",
    "ship_address": "ship_address_value",
}


def type_text(engine: StoreEngine, element_id: str, text: str) -> Page:
    page = render(engine)
    el = _require_element(page, element_id)
    if el.role != "input":
        raise ActionError(f"Element '{element_id}' is a {el.role}, not a text input.")
    attr = _INPUT_TARGETS.get(element_id)
    if attr is None:  # defensive — every rendered input is in the map
        raise ActionError(f"Element '{element_id}' does not accept text.")
    setattr(engine, attr, text)
    return render(engine)
