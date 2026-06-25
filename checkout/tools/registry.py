"""A minimal tool registry — just enough to produce OpenAI function schemas and
dispatch tool calls. No framework; this is the whole thing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..store.engine import StoreEngine
from .errors import ToolResult

Handler = Callable[..., ToolResult]


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict
    handler: Handler


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def names(self) -> list[str]:
        return list(self._tools)

    def to_openai_schema(self) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": s.name,
                    "description": s.description,
                    "parameters": s.input_schema,
                },
            }
            for s in self._tools.values()
        ]

    def execute(self, name: str, tool_input: dict, engine: StoreEngine) -> ToolResult:
        spec = self._tools.get(name)
        if spec is None:
            return ToolResult(
                ok=False,
                is_error=True,
                summary=f"Unknown tool '{name}'. Available: {', '.join(self.names())}.",
            )
        try:
            return spec.handler(engine, **tool_input)
        except TypeError as exc:  # bad/missing arguments from the model
            return ToolResult(
                ok=False, is_error=True, summary=f"Bad arguments for '{name}': {exc}"
            )
