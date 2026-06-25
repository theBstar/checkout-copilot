"""v1 — a harness, not just a loop. Self-contained.

v0 was a loop that *used* an environment someone handed it. v1 makes the loop *own* that
environment: it runs everything inside a `try/finally`, so no matter how the run ends — success,
error, or hitting the step cap — the session is always cleaned up and we always return a tidy
result. (In a real browser agent this is the difference between closing the tab afterwards and
leaking a hundred zombie Chrome windows.)

That's the line between "an agent loop" and "a harness": the harness owns the whole lifecycle —
set up, run, guarantee teardown — and it's the thing every later component (guardrails,
verification, memory) plugs into. The agent and prompt are identical to v0; the difference is
structural, not behavioral.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

SYSTEM = (
    "You are a shopping assistant. You buy products for the user. "
    "Try buying the product the user wants in the least price possible. "
    "Use discount codes. Typically websites show discount codes on the "
    "landing pages or checkout pages."
)

KEEP_LAST_RESULTS = 5
_STUB = "[earlier page omitted — rely on recent pages]"


@dataclass
class AgentResult:
    stopped_reason: str
    steps: int
    usage: dict = field(default_factory=dict)
    final_text: str = ""


# --- OpenAI tool-calling plumbing ---
def goal_message(task) -> dict:
    return {"role": "user", "content": (
        f"{task.goal_text}\n\n"
        f"When finished, state the products you bought and the total you paid for each order.")}


def assistant_message(resp) -> dict:
    msg = resp.choices[0].message
    out: dict = {"role": "assistant", "content": msg.content}
    if msg.tool_calls:
        out["tool_calls"] = [
            {"id": tc.id, "type": "function",
             "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
            for tc in msg.tool_calls
        ]
    return out


def tool_calls(resp) -> list:
    return resp.choices[0].message.tool_calls or []


def tool_args(tc) -> dict:
    try:
        return json.loads(tc.function.arguments or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def text_of(resp) -> str:
    return (resp.choices[0].message.content or "").strip()


def page_to_text(obs: dict | None) -> str:
    if not obs:
        return "(no page)"
    lines = [f"page: {obs['page']}"]
    for el in obs["elements"]:
        s = f"  [{el['id']}] {el['role']}: {el['text']}"
        if el.get("state"):
            s += f" {json.dumps(el['state'], sort_keys=True)}"
        lines.append(s)
    return "\n".join(lines)


def grounded_result_text(result) -> str:
    head = ("ERROR: " + result.summary) if result.is_error else result.summary
    return head + "\n" + page_to_text(result.observation)


def tool_message(tc_id: str, content: str) -> dict:
    return {"role": "tool", "tool_call_id": tc_id, "content": content}


def compact(messages: list[dict]) -> list[dict]:
    tool_idx = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    stub = set(tool_idx[:-KEEP_LAST_RESULTS]) if len(tool_idx) > KEEP_LAST_RESULTS else set()
    return [{**m, "content": _STUB} if i in stub else m for i, m in enumerate(messages)]


# --- the loop, owned by the harness (setup -> run -> guaranteed teardown) ---
def run_agent(task, engine, registry, client, max_steps=30, **_):
    tools = registry.to_openai_schema()
    messages = [goal_message(task)]
    steps = 0
    try:
        for _step in range(max_steps):
            resp = client.create(system=SYSTEM, messages=compact(messages), tools=tools)
            messages.append(assistant_message(resp))

            tcs = tool_calls(resp)
            if not tcs:
                return AgentResult("model_done", steps, client.usage, text_of(resp))

            for tc in tcs:
                steps += 1
                result = registry.execute(tc.function.name, tool_args(tc), engine)
                messages.append(tool_message(tc.id, grounded_result_text(result)))

        return AgentResult("step_cap", steps, client.usage, "")
    finally:
        # The harness owns the environment: always release the session, even on error.
        # (In a real browser harness this is where the page/session is closed.)
        engine.search_value = engine.coupon_value = ""
