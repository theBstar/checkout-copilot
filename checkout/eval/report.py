"""Render a SuiteResult into the punchline: a vX → success-rate table + ASCII chart."""

from __future__ import annotations

from .schema import SuiteResult

CHAPTER_TITLES = {
    "demo": "demo — order one red t-shirt",
    "v0": "agent (loop + tools + context)",
    "v1": "+ harness (owns environment)",
    "v2": "+ guardrails ($20 approval)",
    "v3": "+ verification",
    "v4": "+ learning (memory)",
}

# One beginner-friendly sentence per version, shown under the toolbar in the UI.
CHAPTER_DESCRIPTIONS = {
    "demo": "The simplest possible task: a working agent buys a single red t-shirt. Proof the loop, the tools, and checkout all work — before we make the task harder.",
    "v0": "The same agent on the real task — buy two items as two orders and find the best of three hidden discount codes. It works, but with no safety net it can grab a so-so coupon or overbuy.",
    "v1": "Wraps the loop in a harness that owns the environment: it sets up, runs, and always cleans up — and it's where store rules live (here: one item per checkout).",
    "v2": "Adds guardrails the model can't bypass — including a human Order/Cancel approval on every order over $20. You'll be asked once per checkout.",
    "v3": "Checks the agent's work before trusting it: both items bought, no duplicates, and the biggest discount applied — nudging it along, but bounded so it never gets stuck.",
    "v4": "Learning: the moment the agent discovers a code's % at checkout, the harness saves it and feeds it back next run — so it stops re-testing codes and gets faster over time.",
}


def _bar(pct: float, width: int = 30) -> str:
    filled = round(pct * width)
    return "█" * filled + "·" * (width - filled)


def render_report(result: SuiteResult) -> str:
    n_per_version = len(result.scenarios) * len(result.seeds) * result.trials
    lines: list[str] = []
    lines.append("# Results — harness engineering vs. a constant weak model\n")
    lines.append(
        f"Model held constant at the weak tier; only the harness changes. "
        f"Each version run over **{n_per_version} tasks** "
        f"({len(result.scenarios)} scenarios × {len(result.seeds)} seeds × {result.trials} trials), "
        f"identical grid for every version.\n"
    )

    # headline table
    lines.append("## Success rate by harness version\n")
    lines.append("| Version | Capability added | Success rate |")
    lines.append("|---|---|---|")
    for v in result.versions:
        rate = result.success_rate(v)
        title = CHAPTER_TITLES.get(v, "")
        lines.append(f"| `{v}` | {title} | {rate:.0%} |")
    lines.append("")

    # ascii chart
    lines.append("```")
    for v in result.versions:
        rate = result.success_rate(v)
        lines.append(f"{v:>3} {_bar(rate)} {rate:5.0%}  {CHAPTER_TITLES.get(v,'')}")
    lines.append("```\n")

    # per-scenario breakdown
    lines.append("## Success rate by scenario\n")
    header = "| Version | " + " | ".join(result.scenarios) + " |"
    sep = "|---|" + "---|" * len(result.scenarios)
    lines.append(header)
    lines.append(sep)
    for v in result.versions:
        by = result.by_scenario(v)
        cells = " | ".join(f"{by.get(sc, 0.0):.0%}" for sc in result.scenarios)
        lines.append(f"| `{v}` | {cells} |")
    lines.append("")

    return "\n".join(lines)
