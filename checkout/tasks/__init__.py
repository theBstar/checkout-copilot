"""Task generation — the seeded 'fixtures' of the eval.

A Task is a shopping goal plus the deterministic catalog it must be solved against.
Same (scenario, seed) -> byte-identical task, every time.
"""

from .generate import Task, build_engine, generate_task
from .scenarios import SCENARIOS, scenario_names

__all__ = ["Task", "generate_task", "build_engine", "SCENARIOS", "scenario_names"]
