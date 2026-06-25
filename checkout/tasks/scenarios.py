"""Named "scenarios" — each is a recipe for building a shopping task + its catalog.

A scenario decides how hard the world is: how many things to buy and how much look-alike
clutter fills the catalog. The SAME scenario is used for every harness version, so when a
later version does better, it's the harness — not an easier task.

There are two:
  starter — the gentlest task: buy one red t-shirt, no coupons. Paired with the `demo` version.
  deal    — the real task: buy the cheapest red cap + cheapest red t-shirt as two separate
            orders, each using the best of three discount codes whose amounts are hidden.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    kind: str  # "starter" | "deal" — picks how the task + catalog are built
    n_items: int  # how many distinct products the task asks for
    n_matches: int  # how many in-stock products match each requested item
    n_wrong_attr: int  # per item: same category but wrong colour (tempting look-alikes)
    n_filler: int  # unrelated products that just clutter the catalog


SCENARIOS: dict[str, ScenarioConfig] = {
    # The gentlest task — "does the agent work at all?": buy one red t-shirt, no coupons.
    # Exactly one red t-shirt exists, so there's nothing to get wrong.
    "starter": ScenarioConfig("starter", kind="starter", n_items=1, n_matches=1, n_wrong_attr=2, n_filler=3),
    # The main demo task: buy the cheapest red cap + cheapest red t-shirt as TWO separate
    # orders, each using the best of three discount codes the agent must discover (amounts
    # hidden). Prices > $20 so v2's approval fires on each checkout.
    "deal": ScenarioConfig("deal", kind="deal", n_items=2, n_matches=3, n_wrong_attr=2, n_filler=6),
}


def scenario_names() -> list[str]:
    return list(SCENARIOS)


# Which task each harness version runs. The `demo` version uses the gentle starter task;
# everything else uses the full deal task.
SCENARIO_FOR_VERSION = {"demo": "starter"}


def scenario_for(version: str) -> str:
    return SCENARIO_FOR_VERSION.get(version, "deal")
