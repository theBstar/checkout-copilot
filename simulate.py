"""Benchmark the harness: run every version (demo, v0..v4) across two models, N runs each, and
record the cash cost of each failure. Writes .runs/sim_results.json, which make_report.py turns
into an HTML report.

This is OPTIONAL tooling for reproducing the numbers yourself — it makes real OpenAI calls and
needs a key WITH QUOTA. The demo (`docker compose up`) needs none of this.

Run it (defaults: gpt-3.5-turbo + gpt-4o, 10 runs each = 120 runs):

    make benchmark            # runs simulate.py then make_report.py in the container
    # or directly, inside the container:
    python simulate.py && python make_report.py

Tune it with env vars:

    SIM_MODELS=gpt-3.5-turbo  SIM_RUNS=3  python simulate.py   # quick, cheap smoke test
    SIM_WORKERS=8                                              # parallelism for the non-memory runs

If you see `RateLimitError: 429 insufficient_quota`, the key has no quota left — top it up or
swap it; every run will fail the same way until then.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import checkout.memory as memory_mod
from checkout.eval.grader import _expected_total, grade
from checkout.harness import HARNESSES, MEMORY_VERSIONS
from checkout.model.client import ModelClient
from checkout.model.transcript import Transcript
from checkout.tasks.generate import build_engine, generate_task
from checkout.tasks.scenarios import scenario_for
from checkout.tools import build_registry

# All overridable via env so the same script does a quick or a full sweep.
MODELS = os.environ.get("SIM_MODELS", "gpt-3.5-turbo,gpt-4o").split(",")
VERSIONS = ["demo", "v0", "v1", "v2", "v3", "v4"]
N_RUNS = int(os.environ.get("SIM_RUNS", "10"))
MAX_STEPS = 50  # the deal's optimal path is ~30 steps; 50 gives headroom, bounds runaway loops

OUT = Path(os.environ.get("SIM_OUT", ".runs/sim_results.json"))
OUT.parent.mkdir(parents=True, exist_ok=True)
_lock = threading.Lock()
_results: list[dict] = []
_done = 0
_total = len(MODELS) * len(VERSIONS) * N_RUNS
# As many workers as the sweep can use: one per non-memory job, capped so we don't open an
# absurd number of sockets. Overridable via env for a smaller machine.
MAX_WORKERS = int(os.environ.get("SIM_WORKERS", "16"))


def one_run(model: str, version: str, seed: int) -> dict:
    scenario = scenario_for(version)
    task = generate_task(scenario, seed)
    engine = build_engine(task)
    rec = {"model": model, "version": version, "seed": seed, "scenario": scenario,
           "optimal_total": _expected_total(task)}
    try:
        client = ModelClient(model=model, transcript=Transcript.disabled())
        registry = build_registry(memory=version in MEMORY_VERSIONS)
        HARNESSES[version].run_agent(
            task, engine, registry, client, max_steps=MAX_STEPS, approve=lambda s: True,
        )
        sc = grade(engine, task)
        rec.update(
            passed=sc.passed, order_placed=sc.order_placed,
            correct_product=sc.correct_product, no_overbuy=sc.no_overbuy,
            coupon_applied=sc.coupon_applied, total_correct=sc.total_correct,
            num_orders=len(engine.orders), actual_total=engine.order_total, error=None,
        )
    except Exception as exc:  # never let one bad run sink the whole sweep
        rec.update(passed=False, order_placed=False, correct_product=0.0, no_overbuy=0.0,
                   coupon_applied=0.0, total_correct=0.0, num_orders=0, actual_total=None,
                   error=f"{type(exc).__name__}: {exc}")
        traceback.print_exc()
    return rec


def collect(rec: dict) -> None:
    global _done
    with _lock:
        _results.append(rec)
        _done += 1
        print(f"[{_done}/{_total}] {rec['model']:>13} {rec['version']:<4} seed{rec['seed']} "
              f"-> passed={rec['passed']} orders={rec.get('num_orders')} "
              f"paid={rec.get('actual_total')} opt={rec['optimal_total']:.2f}", flush=True)
        OUT.write_text(json.dumps(_results, indent=2))


def main() -> None:
    # Phase A: every non-memory version, in parallel (these never touch the memory file).
    jobs = [(m, v, s) for m in MODELS for v in VERSIONS if v not in MEMORY_VERSIONS
            for s in range(N_RUNS)]
    print(f"Phase A: {len(jobs)} parallel runs", flush=True)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        for rec in pool.map(lambda j: one_run(*j), jobs):
            collect(rec)

    # Phase B: v4 sequentially per model, with isolated memory that accumulates (learning).
    for m in MODELS:
        memory_mod.MEMORY_PATH = Path(tempfile.mkdtemp()) / "mem.json"  # fresh memory per model
        print(f"Phase B: v4 on {m} (isolated memory {memory_mod.MEMORY_PATH})", flush=True)
        for s in range(N_RUNS):
            collect(one_run(m, "v4", s))

    OUT.write_text(json.dumps(_results, indent=2))
    print(f"DONE — {_done} runs -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
