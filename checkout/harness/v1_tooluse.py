"""v1 — real structured tool-calling.

The canonical Anthropic agentic loop: call the model with tools, run each tool_use,
feed results back, repeat until the model ends its turn. Schema-validated JSON inputs
kill the malformed-action failure from v0.

But the results are deliberately UNGROUNDED: click/type just say "ok" and errors are
swallowed. Only `observe` reveals the page. So the model still acts on an imagined
state and still fake-dones — which sets up v2.
"""

from __future__ import annotations

from .base import (
    AgentResult,
    assistant_message,
    goal_message,
    page_to_text,
    system_prompt,
    text_of,
    tool_uses,
)


def run_agent(task, engine, registry, client, max_steps=30, **_):
    sys = system_prompt(task)
    tools = registry.to_anthropic_schema()
    messages = [goal_message(task)]
    steps = 0

    for _step in range(max_steps):
        resp = client.create(system=sys, messages=messages, tools=tools)
        messages.append(assistant_message(resp))

        uses = tool_uses(resp)
        if not uses:  # model ended its turn — v1 simply trusts it
            return AgentResult("model_done", steps, client.usage, text_of(resp))

        results = []
        for u in uses:
            steps += 1
            result = registry.execute(u.name, dict(u.input or {}), engine)
            # ungrounded: you can see only if you explicitly observe; actions say "ok"
            body = page_to_text(result.observation) if u.name == "observe" else "ok"
            results.append(
                {"type": "tool_result", "tool_use_id": u.id, "content": body}
            )
        messages.append({"role": "user", "content": results})

    return AgentResult("step_cap", steps, client.usage, "")
