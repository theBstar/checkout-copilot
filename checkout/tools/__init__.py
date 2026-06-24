"""Browser-like tools over the store engine, plus a tiny tool registry.

The set of tools and their effects is IDENTICAL across every harness version — the
harness is the only independent variable. What changes between chapters is how the
loop *uses* these tools (does it feed observations back? verify? keep a ledger?).
"""

from .errors import ToolResult
from .registry import ToolRegistry, ToolSpec
from .browser_tools import build_registry

__all__ = ["ToolResult", "ToolRegistry", "ToolSpec", "build_registry"]
