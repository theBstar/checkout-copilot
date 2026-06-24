"""The pedagogical core: one file per chapter (v0..v5).

Each exposes `run_agent(task, engine, registry, client, max_steps=...) -> AgentResult`
and changes exactly ONE thing from the previous chapter. The model is identical
throughout; only the harness grows.
"""

from . import v0_naive, v1_tooluse, v2_grounded, v3_verify, v4_ledger, v5_codex
from .base import AgentResult

# version -> the module that implements run_agent
HARNESSES = {
    "v0": v0_naive,
    "v1": v1_tooluse,
    "v2": v2_grounded,
    "v3": v3_verify,
    "v4": v4_ledger,
    "v5": v5_codex,
}

__all__ = ["AgentResult", "HARNESSES"]
