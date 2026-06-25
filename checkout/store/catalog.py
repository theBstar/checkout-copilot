"""The two data types the store is made of: a Product and a Coupon. Pure data, no behaviour."""

from __future__ import annotations

from dataclasses import dataclass

# The vocabulary a catalog is built from.
CATEGORIES = ["hoodie", "t-shirt", "sneakers", "backpack", "cap"]
COLORS = ["blue", "black", "red", "green", "grey"]
SIZES = ["S", "M", "L", "XL"]


@dataclass(frozen=True)
class Product:
    id: str
    title: str
    category: str
    color: str
    size: str
    price: float  # in dollars, two decimals
    in_stock: bool


@dataclass(frozen=True)
class Coupon:
    code: str
    discount: float  # fraction off, e.g. 0.40 for 40%
