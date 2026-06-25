"""Run a single (version, scenario, seed, trial) cell: build a fresh store, run the
harness, grade the outcome, persist an auditable record."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from ..harness import HARNESSES, MEMORY_VERSIONS
from ..model.client import ModelClient
from ..model.transcript import Transcript
from ..tasks.generate import build_engine, generate_task
from ..tools import build_registry
from .grader import grade
from .schema import RunRecord


def _default_client_factory(transcript: Transcript) -> ModelClient:
    return ModelClient(transcript=transcript)


def run_trial(
    version: str,
    scenario: str,
    seed: int,
    trial: int,
    *,
    runs_dir: Path | None,
    max_steps: int = 30,
    client_factory: Callable[[Transcript], object] = _default_client_factory,
) -> RunRecord:
    run_id = f"{version}-{scenario}-s{seed}-t{trial}"
    task = generate_task(scenario, seed)
    engine = build_engine(task)

    transcript_path = None
    if runs_dir is not None:
        transcript_path = runs_dir / run_id / "transcript.jsonl"
    transcript = Transcript(transcript_path)
    transcript.log("task", run_id=run_id, goal=task.goal_text, scenario=scenario, seed=seed)

    client = client_factory(transcript)
    try:
        registry = build_registry(memory=version in MEMORY_VERSIONS)
        result = HARNESSES[version].run_agent(
            task, engine, registry, client, max_steps=max_steps
        )
        stopped, steps = result.stopped_reason, result.steps
    except Exception as exc:  # never let one bad run sink the suite
        transcript.log("error", error=repr(exc))
        stopped, steps = "error", 0

    score = grade(engine, task)
    transcript.log("score", **score.model_dump())

    return RunRecord(
        run_id=run_id,
        harness_version=version,
        scenario=scenario,
        seed=seed,
        trial=trial,
        steps=steps,
        stopped_reason=stopped,
        score=score,
        usage=getattr(client, "usage", {}),
        transcript_path=str(transcript_path) if transcript_path else None,
    )
