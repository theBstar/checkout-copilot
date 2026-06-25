"""Stream a live run as events — WITHOUT touching the five chapter files.

We wrap the injected model client + tool registry so every model turn and tool call emits
an event. The $20 approval (v2+) is interactive: the harness's approve callback emits an
`approval_request` and BLOCKS on a per-run queue until the UI POSTs a decision to
/api/approve. Verification messages (CHECKPOINT / REVIEW) are detected from the flow.
"""

from __future__ import annotations

import json
import queue
from typing import Callable

from checkout import config
from checkout.eval.grader import correct_products, grade
from checkout.harness import HARNESSES, MEMORY_VERSIONS
from checkout.harness.v4_learning import render_scratchpad
from checkout.memory import load_memory
from checkout.model.client import ModelClient
from checkout.model.transcript import Transcript
from checkout.tasks.generate import build_engine, generate_task
from checkout.tools import build_registry

Emit = Callable[..., None]

# run_id -> queue carrying the human's approve/cancel decision (resolved by POST /api/approve)
APPROVALS: dict[str, "queue.Queue[str]"] = {}
APPROVAL_TIMEOUT_S = 180


def _safe_json(s: str | None) -> dict:
    try:
        return json.loads(s or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def make_approver(run_id: str, emit: Emit):
    """Approve callback for v2+: ask the UI and block until the human answers."""
    def approve(summary: str) -> bool:
        emit("approval_request", text=summary, run_id=run_id)
        q = APPROVALS.get(run_id)
        if q is None:
            return True
        try:
            decision = q.get(timeout=APPROVAL_TIMEOUT_S)
        except queue.Empty:
            emit("approval_timeout")
            return False
        emit("approval_resolved", decision=decision)
        return decision == "order"

    return approve


class EventClient:
    """Wraps ModelClient.create() (OpenAI shape) to emit 'model_turn' + harness interventions."""

    def __init__(self, inner: ModelClient, emit: Emit):
        self.inner = inner
        self.emit = emit
        self._turn = 0
        self._seen = 0

    @property
    def usage(self) -> dict:
        return self.inner.usage

    def create(self, *, system, messages, tools=None):
        if self._turn > 0:
            for m in messages[self._seen:]:
                role, content = m.get("role"), m.get("content")
                if role == "user" and isinstance(content, str) and "CHECKPOINT:" in content:
                    self.emit("verify", text=content)
                elif role == "tool" and isinstance(content, str) and "REVIEW BEFORE PAYING" in content:
                    self.emit("critic", text=content)
        self._seen = len(messages)

        resp = self.inner.create(system=system, messages=messages, tools=tools)
        self._turn += 1

        msg = resp.choices[0].message
        calls = [
            {"name": tc.function.name, "input": _safe_json(tc.function.arguments)}
            for tc in (msg.tool_calls or [])
        ]
        self.emit("model_turn", text=(msg.content or "").strip(), calls=calls,
                  stop_reason=resp.choices[0].finish_reason)
        return resp


class EventRegistry:
    """Wraps ToolRegistry.execute() to emit a 'tool' event with the grounded result — and,
    for v4, a 'scratchpad' event afterwards so the UI shows the agent's live working memory."""

    def __init__(self, inner, emit: Emit, scratchpad_fn=None):
        self.inner = inner
        self.emit = emit
        self.scratchpad_fn = scratchpad_fn

    def to_openai_schema(self):
        return self.inner.to_openai_schema()

    def names(self):
        return self.inner.names()

    def execute(self, name, tool_input, engine):
        result = self.inner.execute(name, tool_input, engine)
        obs = result.observation or {}
        self.emit("tool", name=name, input=tool_input, ok=result.ok, is_error=result.is_error,
                  summary=result.summary, page=obs.get("page"), elements=obs.get("elements", []))
        if self.scratchpad_fn:
            self.emit("scratchpad", text=self.scratchpad_fn(engine))
        return result


def run_to_emitter(version, scenario, seed, emit: Emit, model=None, run_id=None) -> None:
    """Run one (version, scenario, seed) and push events to `emit`."""
    model = model or config.WEAK_MODEL
    task = generate_task(scenario, seed)
    engine = build_engine(task)
    targets = correct_products(task)

    emit("task", version=version, scenario=scenario, seed=seed, run_id=run_id,
         goal=task.goal_text,
         targets=[{"id": t.id, "title": t.title, "size": t.size, "price": t.price} for t in targets],
         catalog_size=len(task.products), model=model)

    # v4 keeps a live "scratchpad" (learned codes + item checklist); show it from the start.
    scratch_fn = (lambda eng: render_scratchpad(task, eng)) if version == "v4" else None
    if scratch_fn:
        emit("scratchpad", text=scratch_fn(engine))
    else:
        emit("memory", notes=load_memory())

    client = EventClient(ModelClient(model=model, transcript=Transcript.disabled()), emit)
    registry = EventRegistry(build_registry(memory=version in MEMORY_VERSIONS), emit, scratch_fn)

    kwargs: dict = {}
    if version in ("v2", "v3", "v4") and run_id:
        APPROVALS[run_id] = queue.Queue()
        kwargs["approve"] = make_approver(run_id, emit)

    try:
        result = HARNESSES[version].run_agent(
            task, engine, registry, client, max_steps=config.DEFAULT_MAX_STEPS, **kwargs
        )
    finally:
        APPROVALS.pop(run_id, None)

    score = grade(engine, task)
    emit("score", passed=score.passed, order_placed=score.order_placed, composite=score.composite,
         detail=score.detail,
         breakdown={"correct_product": score.correct_product, "constraints_met": score.constraints_met,
                    "coupon_applied": score.coupon_applied, "no_overbuy": score.no_overbuy,
                    "total_correct": score.total_correct},
         stopped_reason=result.stopped_reason, steps=result.steps, usage=client.usage)
    # v4's panel is the live scratchpad (codes + checklist) — refresh that, not the flat notes
    # list, so the finished run doesn't clobber the checklist the user was watching.
    if scratch_fn:
        emit("scratchpad", text=scratch_fn(engine))
    else:
        emit("memory", notes=load_memory())
    emit("done", stopped_reason=result.stopped_reason)
