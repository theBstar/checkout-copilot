"""v2 — grounded observations + error feedback.

One change from v1: every tool result now carries the resulting page AND surfaces
errors (is_error + the structured message: "No element 'buy_now' ...", "out of
stock", "coupon not valid"). The model can finally react to reality instead of
hallucinating a DOM. It still trusts itself about being DONE — that's v3's job.
"""

from __future__ import annotations

from .base import (
    AgentResult,
    assistant_message,
    goal_message,
    grounded_result_text,
    system_prompt,
    text_of,
    tool_uses,
)

V2_EXTRA = (
    "After every action, read the returned page. If a result says ERROR, fix it "
    "before moving on. Verify what actually happened — do not assume."
)


def run_agent(task, engine, registry, client, max_steps=30, **_):
    sys = system_prompt(task, V2_EXTRA)
    tools = registry.to_anthropic_schema()
    messages = [goal_message(task)]
    steps = 0

    for _step in range(max_steps):
        resp = client.create(system=sys, messages=messages, tools=tools)
        messages.append(assistant_message(resp))

        uses = tool_uses(resp)
        if not uses:
            return AgentResult("model_done", steps, client.usage, text_of(resp))

        results = []
        for u in uses:
            steps += 1
            result = registry.execute(u.name, dict(u.input or {}), engine)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": u.id,
                    "content": grounded_result_text(result),  # <-- grounded
                    "is_error": result.is_error,
                }
            )
        messages.append({"role": "user", "content": results})

    return AgentResult("step_cap", steps, client.usage, "")
