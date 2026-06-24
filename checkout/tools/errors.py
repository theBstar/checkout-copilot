"""ToolResult — the uniform return type every tool produces.

It always carries the grounded `observation` (the resulting page). Whether the
harness actually shows that to the model is the v1-vs-v2 lesson, not a tool change.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ToolResult:
    ok: bool
    summary: str  # short human/agent readable line
    observation: dict | None = None  # the page after the action (grounding)
    is_error: bool = False
    extra: dict = field(default_factory=dict)
