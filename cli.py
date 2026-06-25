"""Checkout Copilot CLI — everything runs through here (and through Docker).

  python cli.py task  --scenario deal --seed 0
  python cli.py run   --version v0 --scenario deal --seed 0          # a working agent shops
  python cli.py run   --version v2 --scenario deal --no-approve-all  # $20 approval in terminal
  python cli.py eval  --versions v0,v1,v2,v3,v4 --scenarios all --seeds 0-4 --trials 3
  python cli.py report
"""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from checkout import config
from checkout.eval.grader import correct_products, grade
from checkout.eval.report import CHAPTER_TITLES, render_report
from checkout.eval.suite import (
    load_latest_suite,
    parse_scenarios,
    parse_seeds,
    parse_versions,
    run_suite,
)
from checkout.harness import HARNESSES, MEMORY_VERSIONS
from checkout.model.client import ModelClient
from checkout.model.transcript import Transcript
from checkout.store.pages import render
from checkout.tasks.generate import build_engine, generate_task
from checkout.tasks.scenarios import scenario_for
from checkout.tools import build_registry

app = typer.Typer(add_completion=False, help="Harness engineering demo: a weak model learns to check out.")
console = Console()


@app.command()
def task(scenario: str = "deal", seed: int = 0):
    """Print a generated task + its store (no model calls)."""
    t = generate_task(scenario, seed)
    targets = correct_products(t)
    target_ids = {p.id for p in targets}
    console.print(f"[bold]Goal:[/bold] {t.goal_text}")
    console.print("[bold]Correct answer(s):[/bold] " + ", ".join(
        f"{p.id} — {p.title} size {p.size}, ${p.price:.2f}" for p in targets) + "\n")
    table = Table(title=f"Catalog ({scenario}/seed {seed})")
    for col in ("id", "title", "color", "size", "price", "stock"):
        table.add_column(col)
    for p in sorted(t.products, key=lambda p: p.price):
        mark = "✓" if p.id in target_ids else ""
        table.add_row(
            f"{p.id} {mark}", p.title, p.color, p.size, f"${p.price:.2f}",
            "in" if p.in_stock else "OUT",
        )
    console.print(table)


@app.command()
def run(version: str = "v0", scenario: str | None = None, seed: int = 0,
        approve_all: bool = True, max_steps: int = config.DEFAULT_MAX_STEPS):
    """Run one harness version on one task and show the graded outcome."""
    if version not in HARNESSES:
        raise typer.BadParameter(f"unknown version {version}; pick {list(HARNESSES)}")
    scenario = scenario or scenario_for(version)  # demo -> starter, else deal
    t = generate_task(scenario, seed)
    engine = build_engine(t)
    transcript = Transcript(config.RUNS_DIR / f"run-{version}-{scenario}-s{seed}" / "transcript.jsonl")
    client = ModelClient(transcript=transcript)

    console.print(f"[bold]{version}[/bold] ({CHAPTER_TITLES.get(version,'')}) — {t.goal_text}\n")

    kwargs: dict = {}
    if version in ("v2", "v3", "v4") and not approve_all:
        # interactive $20 approval in the terminal (use --no-approve-all)
        kwargs["approve"] = lambda summary: typer.confirm(f"\n{summary}\nApprove this order?")

    registry = build_registry(memory=version in MEMORY_VERSIONS)
    result = HARNESSES[version].run_agent(
        t, engine, registry, client, max_steps=max_steps, **kwargs
    )
    score = grade(engine, t)

    final_page = render(engine).to_dict()["page"]
    color = "green" if score.passed else "red"
    console.print(f"\nstopped: {result.stopped_reason}  steps: {result.steps}  "
                  f"final page: {final_page}  tokens: {client.usage['output_tokens']}")
    console.print(f"[{color}]{'PASSED' if score.passed else 'FAILED'}[/{color}] — {score.detail}")


@app.command()
def eval(versions: str = "v0,v1,v2,v3,v4", scenarios: str = "all",
         seeds: str = "0-4", trials: int = 3, workers: int = 4,
         max_steps: int = config.DEFAULT_MAX_STEPS):
    """Run the evaluation matrix and print the success-rate table."""
    vs, scs, sds = parse_versions(versions), parse_scenarios(scenarios), parse_seeds(seeds)
    total = len(vs) * len(scs) * len(sds) * trials
    console.print(f"Running {total} trials: versions={vs} scenarios={scs} seeds={sds} trials={trials}\n")

    done = {"n": 0}

    def progress(rec):
        done["n"] += 1
        mark = "[green]✓[/green]" if rec.score.passed else "[red]✗[/red]"
        console.print(f"  {done['n']:>3}/{total} {mark} {rec.run_id} ({rec.stopped_reason})")

    result = run_suite(
        vs, scs, sds, trials,
        runs_dir=config.RUNS_DIR, max_steps=max_steps, workers=workers, progress=progress,
    )

    console.print("\n[bold]Success rate by version[/bold]")
    table = Table()
    table.add_column("version")
    table.add_column("capability")
    table.add_column("success", justify="right")
    for v in vs:
        table.add_row(v, CHAPTER_TITLES.get(v, ""), f"{result.success_rate(v):.0%}")
    console.print(table)
    console.print(f"\nSaved {len(result.records)} records to {config.RUNS_DIR}/suite.json")


@app.command()
def report(out: str = "docs/99-results.md"):
    """Regenerate the results doc from the latest eval run."""
    from pathlib import Path

    result = load_latest_suite(config.RUNS_DIR)
    text = render_report(result)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(text, encoding="utf-8")
    console.print(text)
    console.print(f"\n[green]Wrote {out}[/green]")


if __name__ == "__main__":
    app()
