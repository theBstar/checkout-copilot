"""v3 — the verification loop (the headline chapter).

One change from v2: when the model tries to end its turn, the harness does NOT
take its word for it. A verifier re-checks the real store state. If no order was
actually placed, it injects grounded feedback and the loop continues. The model
literally cannot fake-done its way out.

The verifier sees only what the agent itself could observe (cart, checkout, the
applied coupon) plus the user's request. It never reads the grader's answer key —
so the metric stays honest.
"""

from __future__ import annotations

from dataclasses import dataclass

from .base import (
    AgentResult,
    assistant_message,
    goal_message,
    grounded_result_text,
    system_prompt,
    text_of,
    tool_uses,
)

V3_EXTRA = (
    "After every action, read the returned page. If a result says ERROR, fix it. "
    "The order is complete only after place_order succeeds and you see an order confirmation."
)


@dataclass
class VerifyReport:
    complete: bool
    message: str


def verify(engine, task) -> VerifyReport:
    """Observable-only check that the job is actually finished."""
    if engine.payment_submitted:
        return VerifyReport(True, f"Order {engine.order_id} confirmed.")

    reasons: list[str] = []
    if not engine.cart:
        reasons.append("your cart is empty — no product has been added")
    else:
        reasons.append("you have items in the cart but have NOT placed the order")
        valid_codes = {c.code for c in task.coupons}
        if (
            task.coupon_code in valid_codes
            and engine.applied_coupon != task.coupon_code
        ):
            reasons.append(f"coupon {task.coupon_code} is not applied yet")

    msg = (
        "VERIFICATION FAILED: " + "; ".join(reasons) + ". "
        "Keep going: add the right product, apply the coupon if requested, go to "
        "checkout, fill ship_name and ship_address, and click place_order. "
        "Do not stop until you see an order confirmation."
    )
    return VerifyReport(False, msg)


def run_agent(task, engine, registry, client, max_steps=30, **_):
    sys = system_prompt(task, V3_EXTRA)
    tools = registry.to_anthropic_schema()
    messages = [goal_message(task)]
    steps = 0

    for _step in range(max_steps):
        resp = client.create(system=sys, messages=messages, tools=tools)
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
            messages.append({"role": "user", "content": results})
            continue

        # model thinks it's done — verify before believing it
        report = verify(engine, task)
        if report.complete:
            return AgentResult("verified", steps, client.usage, text_of(resp))
        messages.append({"role": "user", "content": report.message})

    return AgentResult("step_cap", steps, client.usage, "")
