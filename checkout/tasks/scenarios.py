"""Named difficulty scenarios. Each tunes how hard the task is to get RIGHT —
which is what separates a fake-done agent from one that actually finishes.

coupon: "valid" (a real coupon to apply), "none" (no coupon asked),
        "invalid" (asked to apply a coupon that doesn't exist — must NOT get stuck).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    n_matches: int  # in-stock products matching (category, color, size)
    n_wrong_attr: int  # same category, wrong color/size (tempting distractors)
    n_filler: int  # unrelated products (catalog size / pagination)
    oos_trap: bool  # add a *cheaper* but out-of-stock match
    coupon: str  # "valid" | "none" | "invalid"


SCENARIOS: dict[str, ScenarioConfig] = {
    "tiny": ScenarioConfig("tiny", n_matches=1, n_wrong_attr=0, n_filler=2, oos_trap=False, coupon="none"),
    "small": ScenarioConfig("small", n_matches=2, n_wrong_attr=1, n_filler=3, oos_trap=False, coupon="valid"),
    "medium": ScenarioConfig("medium", n_matches=3, n_wrong_attr=3, n_filler=6, oos_trap=False, coupon="valid"),
    "large": ScenarioConfig("large", n_matches=3, n_wrong_attr=5, n_filler=20, oos_trap=False, coupon="valid"),
    "trap_oos": ScenarioConfig("trap_oos", n_matches=2, n_wrong_attr=2, n_filler=4, oos_trap=True, coupon="valid"),
    "coupon_trap": ScenarioConfig("coupon_trap", n_matches=2, n_wrong_attr=1, n_filler=3, oos_trap=False, coupon="invalid"),
}


def scenario_names() -> list[str]:
    return list(SCENARIOS.keys())
