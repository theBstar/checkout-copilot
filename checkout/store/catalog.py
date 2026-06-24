"""Product + coupon data models. Pure data — no behaviour here."""

from __future__ import annotations

from dataclasses import dataclass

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

    def matches(self, *, category: str, color: str, size: str) -> bool:
        return (
            self.category == category
            and self.color == color
            and self.size == size
        )


@dataclass(frozen=True)
class Coupon:
    code: str
    discount: float  # fraction off, e.g. 0.10 for 10%
