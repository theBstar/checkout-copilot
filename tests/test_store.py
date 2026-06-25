"""The store state machine: transitions, action validation, grounded errors."""

from __future__ import annotations

import pytest

from checkout.store import render
from checkout.store.actions import ActionError, click, type_text
from checkout.store.catalog import Product
from checkout.store.engine import StoreEngine
from checkout.tasks.generate import build_engine, generate_task


def test_full_action_driven_purchase_on_starter():
    """Drive a purchase entirely through click/type_text (the agent's surface)."""
    task = generate_task("starter", seed=0)
    engine = build_engine(task)

    # pick any in-stock product visible on the results page
    page = render(engine)
    view_ids = [
        e.id for e in page.elements
        if e.id.startswith("view_") and e.state.get("in_stock")
    ]
    assert view_ids
    target_view = view_ids[0]

    click(engine, target_view)
    click(engine, "add_to_cart")
    click(engine, "nav_cart")
    click(engine, "checkout")
    type_text(engine, "ship_name", task.ship_name)
    type_text(engine, "ship_address", task.ship_address)
    page = click(engine, "place_order")

    assert engine.payment_submitted
    assert page.name == "confirmation"
    assert engine.order_id is not None


def test_click_missing_element_errors_with_available_list():
    engine = build_engine(generate_task("starter", seed=0))
    with pytest.raises(ActionError) as exc:
        click(engine, "buy_now")  # does not exist
    assert "No element 'buy_now'" in str(exc.value)
    assert "Available elements" in str(exc.value)


def test_place_order_blocked_until_shipping_filled():
    engine = build_engine(generate_task("starter", seed=0))
    page = render(engine)
    target_view = next(
        e.id for e in page.elements
        if e.id.startswith("view_") and e.state.get("in_stock")
    )
    click(engine, target_view)
    click(engine, "add_to_cart")
    click(engine, "nav_cart")
    click(engine, "checkout")
    with pytest.raises(ActionError) as exc:
        click(engine, "place_order")  # shipping blank
    assert "ship_name is blank" in str(exc.value)
    assert not engine.payment_submitted


def test_invalid_coupon_is_rejected():
    engine = build_engine(generate_task("deal", seed=0))
    page = render(engine)
    target_view = next(
        e.id for e in page.elements
        if e.id.startswith("view_") and e.state.get("in_stock")
    )
    click(engine, target_view)
    click(engine, "add_to_cart")
    click(engine, "nav_cart")
    click(engine, "checkout")  # promo codes live on the checkout page now
    type_text(engine, "coupon_box", "NOPE")
    with pytest.raises(ActionError) as exc:
        click(engine, "apply_coupon")
    assert "not valid" in str(exc.value)
    assert engine.applied_coupon is None


def test_two_orders_in_two_checkouts():
    """The deal flow: place one order, the cart empties + coupon clears, then place another."""
    engine = build_engine(generate_task("deal", seed=0))

    def buy(view_id, code):
        click(engine, view_id)
        click(engine, "add_to_cart")
        click(engine, "nav_cart")
        click(engine, "checkout")
        type_text(engine, "coupon_box", code)
        click(engine, "apply_coupon")
        type_text(engine, "ship_name", "Alex Doe")
        type_text(engine, "ship_address", "1 Test Street")
        click(engine, "place_order")

    views = [e.id for e in render(engine).elements
             if e.id.startswith("view_") and e.state.get("in_stock")]
    buy(views[0], "WELCOME")
    assert engine.cart == [] and engine.applied_coupon is None  # checkout cleared both
    click(engine, "nav_search")
    views = [e.id for e in render(engine).elements
             if e.id.startswith("view_") and e.state.get("in_stock")]
    buy(views[0], "ENDOFSEASON")

    assert len(engine.orders) == 2
    assert engine.orders[0].coupon == "WELCOME" and engine.orders[1].coupon == "ENDOFSEASON"


def test_out_of_stock_add_is_disabled():
    """An out-of-stock product shows a disabled Add button, and trying to add it errors."""
    oos = Product("p0", "Red Cap", "cap", "red", "M", 19.99, in_stock=False)
    engine = StoreEngine.from_lists([oos], [])
    click(engine, "view_p0")
    add = render(engine).get("add_to_cart")
    assert add.state.get("disabled") is True
    with pytest.raises(ActionError) as exc:
        click(engine, "add_to_cart")
    assert "out of stock" in str(exc.value).lower()
