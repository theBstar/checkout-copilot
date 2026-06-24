"""v4 — constraint ledger + context management.

Two related changes from v3, both aimed at long tasks (big catalogs, pagination)
where the model drifts: it forgets a constraint, re-searches in circles, or loses
track of what it already did.

  1. A compact LEDGER (goal constraints + a progress checklist, recomputed from
     observable state) is re-injected every turn.
  2. Old page dumps are compacted to a stub so the context stays small and the
     signal (ledger + recent pages) stays sharp.

Reuses v3's verifier — the fake-done guarantee still holds.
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
from .v3_verify import verify

V4_EXTRA = (
    "A [LEDGER] line after each step tracks your goal and progress. Trust it over "
    "your memory. The order is complete only after place_order succeeds."
)

KEEP_LAST_RESULTS = 3
_STUB = "[earlier page omitted — rely on the LEDGER and recent pages]"


def ledger_text(engine, task) -> str:
    valid_codes = {c.code for c in task.coupons}
    coupon_wanted = task.coupon_code or "none"
    coupon_state = engine.applied_coupon or "none"
    coupon_note = ""
    if task.coupon_code in valid_codes and engine.applied_coupon != task.coupon_code:
        coupon_note = " (still needs applying)"
    return (
        f"[LEDGER] goal: cheapest IN-STOCK {task.color} {task.category} size {task.size}; "
        f"coupon wanted: {coupon_wanted}{coupon_note}. "
        f"progress -> in cart: {'yes' if engine.cart else 'no'}; "
        f"coupon applied: {coupon_state}; "
        f"order placed: {'yes' if engine.payment_submitted else 'no'}."
    )


def compact(messages: list[dict]) -> list[dict]:
    """Return a copy with all but the last KEEP_LAST_RESULTS tool-result turns stubbed."""
    result_turn_idx = [
        i
        for i, m in enumerate(messages)
        if m["role"] == "user"
        and isinstance(m["content"], list)
        and any(
            isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"]
        )
    ]
    stub_before = set(result_turn_idx[:-KEEP_LAST_RESULTS]) if len(result_turn_idx) > KEEP_LAST_RESULTS else set()

    out: list[dict] = []
    for i, m in enumerate(messages):
        if i in stub_before:
            new_content = []
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    new_content.append({**b, "content": _STUB})
                # drop stale ledger text blocks entirely
            out.append({"role": m["role"], "content": new_content})
        else:
            out.append(m)
    return out


def run_agent(task, engine, registry, client, max_steps=30, **_):
    sys = system_prompt(task, V4_EXTRA)
    tools = registry.to_anthropic_schema()
    messages = [goal_message(task)]
    steps = 0

    for _step in range(max_steps):
        resp = client.create(system=sys, messages=compact(messages), tools=tools)
        messages.append(assistant_message(resp))

        uses = tool_uses(resp)
        if uses:
            results = []
            for u in uses:
                steps += 1
                result = registry.execute(u.name, dict(u.input or {}), engine)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": u.id,
                        "content": grounded_result_text(result),
                        "is_error": result.is_error,
                    }
                )
            results.append({"type": "text", "text": ledger_text(engine, task)})
            messages.append({"role": "user", "content": results})
            continue

        report = verify(engine, task)
        if report.complete:
            return AgentResult("verified", steps, client.usage, text_of(resp))
        messages.append(
            {"role": "user", "content": report.message + "\n" + ledger_text(engine, task)}
        )

    return AgentResult("step_cap", steps, client.usage, "")
