"""Render a SuiteResult into the punchline: a vX → success-rate table + ASCII chart."""

from __future__ import annotations

from .schema import SuiteResult

CHAPTER_TITLES = {
    "v0": "naive text loop",
    "v1": "structured tool-calling",
    "v2": "grounded observations",
    "v3": "verification loop",
    "v4": "constraint ledger",
    "v5": "approval + sandbox",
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
