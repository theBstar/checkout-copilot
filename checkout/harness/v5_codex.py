"""v5 — Codex-style approval modes + dry-run + sandbox.

Builds on v4 (ledger + verification). Adds the safety envelope that defines a
Codex-shaped harness:

  - sandbox: the agent only ever touches the simulated store (and the whole process
    runs in a container). It cannot reach the host or the network.
  - approval modes (Codex names): 'auto' acts freely; 'on-request' / 'untrusted'
    require human sign-off before the one irreversible action — placing the order.
  - dry-run: before payment the harness shows an order summary (what will be charged)
    so a human can approve against real numbers.

In the eval the approval callback auto-approves, so accuracy should match v4 — the
point of this chapter is that reliability and *safety* compose, not that the score
jumps. In the CLI a human approves the payment.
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
from .v4_ledger import compact, ledger_text
from .v3_verify import verify

V5_EXTRA = (
    "Payment (place_order) may require human approval; if approval is declined, the "
    "order is not placed and you should stop. Otherwise behave normally."
)

APPROVAL_MODES = {"auto", "on-request", "untrusted", "never"}


def _gated(mode: str) -> bool:
    return mode in ("on-request", "untrusted", "never")


def order_summary(engine) -> str:
    items = ", ".join(
        f"{engine.catalog[pid].title} ${engine.catalog[pid].price:.2f}" for pid in engine.cart
    )
    return (
        f"[DRY-RUN] place_order will charge: items=[{items}] "
        f"coupon={engine.applied_coupon or 'none'} total=${engine.total():.2f}"
    )


def run_agent(
    task,
    engine,
    registry,
    client,
    max_steps=30,
    approval="auto",
    approve=None,
    **_,
):
    if approval not in APPROVAL_MODES:
        raise ValueError(f"unknown approval mode {approval!r}")
    approve = approve or (lambda summary: True)  # eval default: auto-approve

    sys = system_prompt(task, V5_EXTRA)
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
                tool_input = dict(u.input or {})
                is_payment = u.name == "click" and tool_input.get("element_id") == "place_order"

                if is_payment and _gated(approval):
                    summary = order_summary(engine)
                    if not approve(summary):
                        results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": u.id,
                                "content": summary + "\nPayment was DECLINED. Order not placed.",
                            }
                        )
                        continue  # do not execute the payment

                result = registry.execute(u.name, tool_input, engine)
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
