"""The agent's surface on the store: observe / click / type_text.

Mirrors a real browser agent (read the accessibility tree, click an element, type
into a field), so swapping the simulated store for Playwright later is a back-end
change behind these same three tools.
"""

from __future__ import annotations

from ..store.actions import ActionError, click, type_text
from ..store.engine import StoreEngine
from ..store.pages import render
from .errors import ToolResult
from .registry import ToolRegistry, ToolSpec


def _observe(engine: StoreEngine) -> ToolResult:
    page = render(engine)
    return ToolResult(ok=True, summary=f"on '{page.name}' page", observation=page.to_dict())


def _click(engine: StoreEngine, element_id: str) -> ToolResult:
    try:
        page = click(engine, element_id)
        return ToolResult(
            ok=True, summary=f"clicked '{element_id}' -> '{page.name}' page",
            observation=page.to_dict(),
        )
    except ActionError as exc:
        return ToolResult(
            ok=False, is_error=True, summary=str(exc),
            observation=render(engine).to_dict(),
        )


def _type_text(engine: StoreEngine, element_id: str, text: str) -> ToolResult:
    try:
        page = type_text(engine, element_id, text)
        return ToolResult(
            ok=True, summary=f"typed into '{element_id}'", observation=page.to_dict(),
        )
    except ActionError as exc:
        return ToolResult(
            ok=False, is_error=True, summary=str(exc),
            observation=render(engine).to_dict(),
        )


TOOLS = [
    ToolSpec(
        name="observe",
        description="Look at the current page. Returns the list of elements (id, role, text) you can interact with.",
        input_schema={"type": "object", "properties": {}, "required": []},
        handler=_observe,
    ),
    ToolSpec(
        name="click",
        description="Click an element by its id (a link, button, or product). Returns the page you land on.",
        input_schema={
            "type": "object",
            "properties": {
                "element_id": {"type": "string", "description": "The id of the element to click."}
            },
            "required": ["element_id"],
        },
        handler=_click,
    ),
    ToolSpec(
        name="type_text",
        description="Type text into an input field by its id (e.g. search_box, coupon_box, ship_name).",
        input_schema={
            "type": "object",
            "properties": {
                "element_id": {"type": "string", "description": "The id of the input field."},
                "text": {"type": "string", "description": "The text to type."},
            },
            "required": ["element_id", "text"],
        },
        handler=_type_text,
    ),
]


def _remember(engine, note: str) -> ToolResult:
    from ..memory import append_memory

    append_memory(note)
    return ToolResult(ok=True, summary=f"saved to memory: {note[:80]}")


REMEMBER = ToolSpec(
    name="remember",
    description=(
        "Save a short note or lesson to your long-term memory so future sessions start with it. "
        "Use it when you learn something reusable (a useful habit, a pitfall to avoid)."
    ),
    input_schema={
        "type": "object",
        "properties": {"note": {"type": "string", "description": "The lesson to remember (one sentence)."}},
        "required": ["note"],
    },
    handler=_remember,
)


def build_registry(memory: bool = False) -> ToolRegistry:
    reg = ToolRegistry()
    for spec in TOOLS:
        reg.register(spec)
    if memory:  # v4 (learning) gets the remember tool
        reg.register(REMEMBER)
    return reg
