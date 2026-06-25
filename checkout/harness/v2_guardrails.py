"""v2 — guardrails. Self-contained.

Adds deterministic constraints the model cannot bypass. Two kinds:
  - structural: a hard cap on iterations (a runaway agent can't loop or spend forever).
  - a spend gate: **any order over $20 requires human review.** Before such a payment the
    harness pauses, shows a dry-run of what will be charged, and asks for approval. In the
    UI this pops Order / Cancel buttons and the agent waits for the click; in the eval the
    callback auto-approves.

Builds on v1 (the harness owns the environment).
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
APPROVAL_THRESHOLD = 20.0  # orders over this require human review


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


# --- the spend guardrail ---
def order_summary(engine) -> str:
    items = ", ".join(f"{engine.catalog[pid].title} ${engine.catalog[pid].price:.2f}" for pid in engine.cart)
    return (f"[REVIEW] This order totals ${engine.total():.2f} (over ${APPROVAL_THRESHOLD:.0f}): "
            f"items=[{items}] coupon={engine.applied_coupon or 'none'}. Approve to place it.")


def run_agent(task, engine, registry, client, max_steps=30, approve=None, **_):
    approve = approve or (lambda summary: True)  # eval default: auto-approve
    tools = registry.to_openai_schema()
    messages = [goal_message(task)]
    steps = 0
    try:
        for _step in range(max_steps):  # structural guardrail: hard iteration cap
            resp = client.create(system=SYSTEM, messages=compact(messages), tools=tools)
            messages.append(assistant_message(resp))

            tcs = tool_calls(resp)
            if not tcs:
                return AgentResult("model_done", steps, client.usage, text_of(resp))

            for tc in tcs:
                steps += 1
                args = tool_args(tc)
                is_payment = tc.function.name == "click" and args.get("element_id") == "place_order"
                if is_payment and engine.total() > APPROVAL_THRESHOLD:
                    if not approve(order_summary(engine)):
                        messages.append(tool_message(
                            tc.id, "Payment was cancelled by the user. The order was NOT placed. Stop."))
                        continue
                result = registry.execute(tc.function.name, args, engine)
                messages.append(tool_message(tc.id, grounded_result_text(result)))

        return AgentResult("step_cap", steps, client.usage, "")
    finally:
        engine.search_value = engine.coupon_value = ""
