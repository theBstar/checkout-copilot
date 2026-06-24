"""v0 — the naive text loop.

No real tools. The model writes pseudo-actions as prose; a regex tries to parse
them; we execute what parses and SWALLOW every error. We trust the model when it
says DONE. This is the strawman that exposes the two classic failures:
  - malformed / unparseable actions
  - fake-done: the model announces success having placed no order.
"""

from __future__ import annotations

import re

from ..store.actions import ActionError
from ..store.actions import click as do_click
from ..store.actions import type_text as do_type
from ..store.pages import render
from .base import AgentResult, page_to_text, system_prompt, text_of

V0_EXTRA = """\
Respond with EXACTLY ONE next action, on its own line, in one of these forms:
  ACTION: click(element_id)
  ACTION: type(element_id, "text to type")
  DONE        (only when the order is fully placed)
Do not explain. Just the single action line."""

_CLICK_RE = re.compile(r'click\(\s*[\'"]?([A-Za-z0-9_]+)[\'"]?\s*\)')
_TYPE_RE = re.compile(r'type\(\s*[\'"]?([A-Za-z0-9_]+)[\'"]?\s*,\s*"(.*?)"\s*\)')
_DONE_RE = re.compile(r'\bDONE\b')


def _parse(text: str):
    m = _TYPE_RE.search(text)
    if m:
        return ("type", m.group(1), m.group(2))
    m = _CLICK_RE.search(text)
    if m:
        return ("click", m.group(1), None)
    if _DONE_RE.search(text):
        return ("done", None, None)
    return None  # unparseable — a wasted step, no feedback


def run_agent(task, engine, registry, client, max_steps=20, **_):
    sys = system_prompt(task, V0_EXTRA)
    messages = [
        {
            "role": "user",
            "content": (
                f"Task: {task.goal_text}\n\n"
                f"Current page:\n{page_to_text(render(engine).to_dict())}\n\n"
                f"Give the single next action."
            ),
        }
    ]
    steps = 0
    for _step in range(max_steps):
        resp = client.create(system=sys, messages=messages, tools=None)
        text = text_of(resp)
        messages.append({"role": "assistant", "content": text or "(no action)"})

        action = _parse(text)
        if action is None or action[0] == "done":
            return AgentResult("model_done", steps, client.usage, text)

        steps += 1
        kind, el, val = action
        try:  # naive: execute and ignore whether it actually worked
            if kind == "click":
                do_click(engine, el)
            elif kind == "type":
                do_type(engine, el, val)
        except ActionError:
            pass  # swallowed — the model is never told it failed

        messages.append(
            {
                "role": "user",
                "content": (
                    f"Current page:\n{page_to_text(render(engine).to_dict())}\n\n"
                    f"Next action or DONE."
                ),
            }
        )
    return AgentResult("step_cap", steps, client.usage, "")
