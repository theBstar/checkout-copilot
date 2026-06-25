"""v3 — a verification loop. Self-contained.

Guardrails (v2) stop runaway and gate spend, but say nothing about whether the answer is
*right*. v3 adds verification:
  - completion check: don't accept "done" until an order was actually placed;
  - pre-pay correctness: before paying, check the cart matches the request (right cheapest
    item, coupon applied).

Crucially both are **bounded** — at most a couple of corrective nudges / pre-pay blocks,
then the harness accepts the agent's state. (An *unbounded* verify is what made the earlier
build thrash to the step cap and place no order at all.)

Builds on v2 (guardrails) — keeps the $20 spend gate.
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
APPROVAL_THRESHOLD = 20.0
MAX_NUDGES = 2
MAX_PREPAY_BLOCKS = 3  # per checkout — enough to try the promo codes and land on the best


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


def order_summary(engine) -> str:
    items = ", ".join(f"{engine.catalog[pid].title} ${engine.catalog[pid].price:.2f}" for pid in engine.cart)
    return (f"[REVIEW] This order totals ${engine.total():.2f} (over ${APPROVAL_THRESHOLD:.0f}): "
            f"items=[{items}] coupon={engine.applied_coupon or 'none'}. Approve to place it.")


# --- verification (bounded) ---
def ordered_pids(engine) -> list[str]:
    return [pid for o in engine.orders for pid in o.items]


def completion_gap(engine, task) -> str | None:
    """Done only when every requested item has actually been bought (across all orders)."""
    bought = ordered_pids(engine)
    missing = [s for s in task.items if not any(s.matches(engine.catalog[b]) for b in bought)]
    if not missing:
        return None
    names = " and ".join(s.text() for s in missing)
    if engine.cart:
        return f"you still need to buy: {names} — finish the current checkout, then order the rest"
    return f"you still need to buy: {names} (place a separate order for each)"


def overbuy_block(engine, task, element_id) -> str | None:
    """Hard stop on buying something already covered: everything done, or a duplicate of an
    already-ordered item. (Unbounded — the right move is always to stop / buy the other item.)"""
    bought = ordered_pids(engine)
    done = [s for s in task.items if any(s.matches(engine.catalog[b]) for b in bought)]
    if len(done) == len(task.items):
        return "Everything requested is already bought — you're done. Stop."
    candidates = engine.cart if element_id == "place_order" else (
        [engine.current_pid] if engine.current_pid else [])
    for pid in candidates:
        p = engine.catalog.get(pid)
        if p and any(s.matches(p) for s in done):
            return "You already ordered that item — buy the OTHER requested item instead, not a duplicate."
    return None


def correctness_issue(engine, task) -> str | None:
    """Pre-pay check on the CURRENT cart (this checkout): the item is a requested one, the
    cheapest of its kind, not already bought, and the best discount code is applied."""
    if not engine.cart:
        return "the cart is empty — nothing to pay for"
    issues: list[str] = []
    bought = ordered_pids(engine)
    for pid in engine.cart:
        p = engine.catalog[pid]
        spec = next((s for s in task.items if s.matches(p)), None)
        if spec is None:
            issues.append(f"'{p.title}' is not one of the requested items")
            continue
        if any(spec.matches(engine.catalog[b]) for b in bought):
            issues.append(f"you already ordered the {spec.text()} — don't buy it again")
            continue
        avail = [q for q in engine.catalog.values() if q.in_stock and spec.matches(q)]
        cheapest = min(avail, key=lambda q: (q.price, q.id))
        if p.id != cheapest.id and p.price > cheapest.price + 1e-6:
            issues.append(f"a cheaper {spec.text()} is available: {cheapest.title} at ${cheapest.price:.2f}")
    if task.coupons:  # the agent must discover which code is biggest by trying them
        best = max(task.coupons, key=lambda c: c.discount)
        applied = next((c.discount for c in task.coupons if c.code == engine.applied_coupon), 0.0)
        if applied < best.discount:
            cur = engine.applied_coupon or "no code"
            issues.append(f"'{cur}' is not the biggest discount available — apply a DIFFERENT "
                          "promo code, compare the totals, and keep the lowest before paying")
    return "; ".join(issues) if issues else None


def run_agent(task, engine, registry, client, max_steps=30, approve=None, **_):
    approve = approve or (lambda summary: True)
    tools = registry.to_openai_schema()
    messages = [goal_message(task)]
    steps = nudges = prepay_blocks = orders_done = 0
    try:
        for _step in range(max_steps):
            if len(engine.orders) > orders_done:  # a new checkout started — reset its pre-pay budget
                orders_done = len(engine.orders)
                prepay_blocks = 0
            resp = client.create(system=SYSTEM, messages=compact(messages), tools=tools)
            messages.append(assistant_message(resp))

            tcs = tool_calls(resp)
            if not tcs:
                gap = completion_gap(engine, task)
                if gap is None:
                    return AgentResult("verified", steps, client.usage, text_of(resp))
                if nudges >= MAX_NUDGES:  # bounded — accept and stop, never thrash
                    return AgentResult("model_done", steps, client.usage, text_of(resp))
                nudges += 1
                messages.append({"role": "user", "content": f"CHECKPOINT: the task is not complete — {gap}. Continue."})
                continue

            for tc in tcs:
                steps += 1
                args = tool_args(tc)
                eid = args.get("element_id")
                # don't let it buy duplicates or keep buying once everything's purchased
                if tc.function.name == "click" and eid in ("add_to_cart", "place_order"):
                    blk = overbuy_block(engine, task, eid)
                    if blk:
                        messages.append(tool_message(tc.id, blk))
                        continue
                if tc.function.name == "click" and eid == "place_order":
                    # verify correctness BEFORE bothering the human (bounded pre-pay verify)
                    issue = correctness_issue(engine, task)
                    if issue and prepay_blocks < MAX_PREPAY_BLOCKS:
                        prepay_blocks += 1
                        messages.append(tool_message(tc.id, f"REVIEW BEFORE PAYING: {issue}. Fix it before placing the order."))
                        continue
                    # then the spend gate
                    if engine.total() > APPROVAL_THRESHOLD and not approve(order_summary(engine)):
                        messages.append(tool_message(tc.id, "Payment was cancelled by the user. The order was NOT placed. Stop."))
                        continue
                result = registry.execute(tc.function.name, args, engine)
                messages.append(tool_message(tc.id, grounded_result_text(result)))

        return AgentResult("step_cap", steps, client.usage, "")
    finally:
        engine.search_value = engine.coupon_value = ""
