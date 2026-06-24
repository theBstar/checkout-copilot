"""Run the evaluation matrix: versions × scenarios × seeds × trials.

Every version runs the IDENTICAL grid (same denominator) — that's what makes the
vX → % comparison honest. Trials are run concurrently (API calls are IO-bound) but
each trial is fully isolated in its own engine + client.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from ..model.transcript import Transcript
from ..tasks.scenarios import scenario_names
from .runner import _default_client_factory, run_trial
from .schema import RunRecord, SuiteResult


def parse_versions(s: str) -> list[str]:
    return [v.strip() for v in s.split(",") if v.strip()]


def parse_scenarios(s: str) -> list[str]:
    if s.strip() == "all":
        return scenario_names()
    return [x.strip() for x in s.split(",") if x.strip()]


def parse_seeds(s: str) -> list[int]:
    s = s.strip()
    if "-" in s and "," not in s:
        lo, hi = s.split("-")
        return list(range(int(lo), int(hi) + 1))
    return [int(x) for x in s.split(",") if x.strip()]


def run_suite(
    versions: list[str],
    scenarios: list[str],
    seeds: list[int],
    trials: int,
    *,
    runs_dir: Path | None,
    max_steps: int = 30,
    workers: int = 4,
    client_factory: Callable[[Transcript], object] = _default_client_factory,
    progress: Callable[[RunRecord], None] | None = None,
) -> SuiteResult:
    cells = [
        (v, sc, seed, t)
        for v in versions
        for sc in scenarios
        for seed in seeds
        for t in range(trials)
    ]

    def _run(cell) -> RunRecord:
        v, sc, seed, t = cell
        rec = run_trial(
            v, sc, seed, t,
            runs_dir=runs_dir, max_steps=max_steps, client_factory=client_factory,
        )
        if progress:
            progress(rec)
        return rec

    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            records = list(pool.map(_run, cells))
    else:
        records = [_run(c) for c in cells]

    result = SuiteResult(
        versions=versions, scenarios=scenarios, seeds=seeds, trials=trials, records=records
    )
    if runs_dir is not None:
        runs_dir.mkdir(parents=True, exist_ok=True)
        (runs_dir / "suite.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return result


def load_latest_suite(runs_dir: Path) -> SuiteResult:
    data = json.loads((runs_dir / "suite.json").read_text(encoding="utf-8"))
    return SuiteResult.model_validate(data)
