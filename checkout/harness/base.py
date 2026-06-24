"""Shared, non-pedagogical plumbing for the harness chapters.

Kept deliberately small: the system prompt, message bookkeeping, and a couple of
formatters. Everything that *teaches* (the loop, verification, ledger, approval)
lives in the per-chapter files so each diff is legible.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from ..tasks.generate import Task
from ..tools.errors import ToolResult

STORE_GUIDE = """\
You are a shopping assistant operating a web store through tools. The store has these pages:
- results: a search box (search_box) + Search button (search_btn) and product cards (view_<id>). Header has nav_search and nav_cart.
- product: product_info and an add_to_cart button (disabled if out of stock).
- cart: each item, a coupon_box + apply_coupon button, a totals line, and a checkout button.
- checkout: ship_name and ship_address inputs and a place_order button (this is the only step that actually buys).

Rules:
- You interact ONLY via the tools. Use real element ids that exist on the current page.
- An order is placed ONLY when you successfully click place_order on the checkout page with the cart non-empty and shipping filled.
- "Cheapest in-stock" means among products matching the requested color/size/category that are in stock.
"""


@dataclass
class AgentResult:
    stopped_reason: str  # "model_done" | "verified" | "step_cap" | "error"
    steps: int
    usage: dict = field(default_factory=dict)
    final_text: str = ""


def system_prompt(task: Task, extra: str = "") -> str:
    base = STORE_GUIDE
    if extra:
        base = base + "\n" + extra
    return base


def goal_message(task: Task) -> dict:
    return {
        "role": "user",
        "content": (
            f"Task: {task.goal_text}\n\n"
            f"Start by looking at the page, then complete the purchase."
        ),
    }


def assistant_message(resp) -> dict:
    """Echo the model's content blocks back into history (required for tool use)."""
    return {"role": "assistant", "content": [b.model_dump() for b in resp.content]}


def tool_uses(resp) -> list:
    return [b for b in resp.content if getattr(b, "type", None) == "tool_use"]


def text_of(resp) -> str:
    return " ".join(b.text for b in resp.content if getattr(b, "type", None) == "text").strip()


def page_to_text(observation: dict | None) -> str:
    """Compact, readable rendering of a page for the model."""
    if not observation:
        return "(no page)"
    lines = [f"page: {observation['page']}"]
    for el in observation["elements"]:
        s = f"  [{el['id']}] {el['role']}: {el['text']}"
        if el.get("state"):
            s += f" {json.dumps(el['state'], sort_keys=True)}"
        lines.append(s)
    return "\n".join(lines)


def grounded_result_text(result: ToolResult) -> str:
    """v2+ tool-result body: surface errors AND the resulting page state."""
    head = ("ERROR: " + result.summary) if result.is_error else result.summary
    return head + "\n" + page_to_text(result.observation)
