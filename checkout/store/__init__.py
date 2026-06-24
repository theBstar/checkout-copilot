"""The simulated store: a deterministic state machine with a browser-like surface.

Not a real browser — but the tool interface (observe / click / type) mirrors one,
so every harness lesson transfers and the eval stays perfectly reproducible.
"""

from .catalog import Coupon, Product
from .engine import StoreEngine
from .pages import Element, Page, render

__all__ = ["Product", "Coupon", "StoreEngine", "Page", "Element", "render"]
