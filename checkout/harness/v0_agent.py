"""v0 — a working agent (loop + tools + context). Self-contained.

This is the simplest thing that actually works, and the foundation for every later chapter.
An "agent" here is just a loop:

    1. ask the model what to do, given the goal + the tools + what's happened so far
    2. if it called a tool, run it and feed the result back
    3. repeat until the model says it's done (or we hit a safety cap)

That's it. The model can't see the store directly — it discovers it by calling tools
(`observe` the page, `click` a button, `type_text` into a box) and reading the results we
hand back. The same system prompt is used in EVERY chapter (byte-for-byte identical), so when
a later chapter does better, it's the harness around the model that improved, not the prompt.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

# The system prompt — identical in every chapter. It says nothing about THIS store; the agent
# has to figure the store out by using its tools.
SYSTEM = (
    "You are a shopping assistant. You buy products for the user. "
    "Try buying the product the user wants in the least price possible. "
    "Use discount codes. Typically websites show discount codes on the "
    "landing pages or checkout pages."
)

# Context management: a long run piles up huge page dumps. We keep the last few in full and
# replace older ones with a tiny placeholder, so the model isn't drowning in stale text.
KEEP_LAST_RESULTS = 5
_STUB = "[earlier page omitted — rely on recent pages]"


@dataclass
class AgentResult:
    """What the run produced: why it stopped, how many tool steps it took, token usage,
    and the model's final message."""
    stopped_reason: str
    steps: int
    usage: dict = field(default_factory=dict)
    final_text: str = ""


# --- OpenAI tool-calling plumbing ---
# These small helpers translate between our code and the exact JSON shapes the OpenAI
# chat API uses for tool calling. They're boring on purpose — read run_agent() first.

def goal_message(task) -> dict:
    """The very first message: tell the model what to accomplish."""
    return {"role": "user", "content": (
        f"{task.goal_text}\n\n"
        f"When finished, state the products you bought and the total you paid for each order.")}


def assistant_message(resp) -> dict:
    """Turn the model's reply into a message we can append to the history (carrying along any
    tool calls it made, so the conversation stays consistent)."""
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
    """The tools the model asked us to run this turn (empty list = it thinks it's done)."""
    return resp.choices[0].message.tool_calls or []


def tool_args(tc) -> dict:
    """The tool's arguments arrive as a JSON string; parse it (and shrug off bad JSON)."""
    try:
        return json.loads(tc.function.arguments or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def text_of(resp) -> str:
    return (resp.choices[0].message.content or "").strip()


def page_to_text(obs: dict | None) -> str:
    """Render the current page (an accessibility tree of elements) as plain text the model can
    read — one line per element: its id, what kind of thing it is, and its label."""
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
    """What we feed back after a tool runs: a short summary + the page it landed on. ("Grounded"
    = the model sees the REAL resulting page, so it can't just imagine the store worked.)"""
    head = ("ERROR: " + result.summary) if result.is_error else result.summary
    return head + "\n" + page_to_text(result.observation)


def tool_message(tc_id: str, content: str) -> dict:
    """Wrap a tool's result so the API can match it back to the call the model made."""
    return {"role": "tool", "tool_call_id": tc_id, "content": content}


def compact(messages: list[dict]) -> list[dict]:
    """Keep the conversation from ballooning: replace all but the last few page dumps with a
    tiny placeholder. The recent pages are what matter; old ones just eat context."""
    tool_idx = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    stub = set(tool_idx[:-KEEP_LAST_RESULTS]) if len(tool_idx) > KEEP_LAST_RESULTS else set()
    return [{**m, "content": _STUB} if i in stub else m for i, m in enumerate(messages)]


# --- the agent loop (the heart of it) ---
def run_agent(task, engine, registry, client, max_steps=30, **_):
    tools = registry.to_openai_schema()   # the tool definitions we offer the model
    messages = [goal_message(task)]       # the running conversation; starts with the goal
    steps = 0

    for _step in range(max_steps):        # max_steps is a safety cap so we can't loop forever
        # 1. ask the model what to do next (compact() trims old pages first)
        resp = client.create(system=SYSTEM, messages=compact(messages), tools=tools)
        messages.append(assistant_message(resp))

        # 2. no tool calls? the model believes it's finished — we're done.
        tcs = tool_calls(resp)
        if not tcs:
            return AgentResult("model_done", steps, client.usage, text_of(resp))

        # 3. run each tool the model asked for, and hand the result back for the next turn
        for tc in tcs:
            steps += 1
            result = registry.execute(tc.function.name, tool_args(tc), engine)
            messages.append(tool_message(tc.id, grounded_result_text(result)))

    return AgentResult("step_cap", steps, client.usage, "")  # ran out of steps
