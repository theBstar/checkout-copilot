# v2 — guardrails (with interactive approval)

**File:** [`checkout/harness/v2_guardrails.py`](../checkout/harness/v2_guardrails.py)
**Reproduce:** pick **v2** in the UI (you'll get an Order / Cancel prompt per checkout) ·
`make run V=v2 --no-approve-all` in the terminal

## Limits the model cannot bypass

Two kinds of deterministic guardrail:

- **structural** — a hard cap on iterations, so a confused agent can't loop or spend forever.
- **a spend gate** — **any order over $20 requires human review.** Before such a payment the
  harness pauses, shows a dry-run of what will be charged, and waits for a human decision.

```python
is_payment = tc.function.name == "click" and args.get("element_id") == "place_order"
if is_payment and engine.total() > APPROVAL_THRESHOLD:   # $20
    if not approve(order_summary(engine)):
        messages.append(tool_message(tc.id, "Payment was cancelled by the user. The order was NOT placed. Stop."))
        continue
result = registry.execute(tc.function.name, args, engine)
```

## It's actually interactive — and it fires per checkout

This isn't a rubber stamp. In the UI, when the agent tries to pay, the run **pauses** and
pops **Order / Cancel** buttons; the agent literally waits for your click (over SSE, with a
180s timeout → auto-cancel). Because the task is **two separate orders**, you'll be asked
**twice** — once per checkout (each cap/t-shirt order clears $20). Verified live:

- **Order** → the payment goes through, that order is placed.
- **Cancel** → the harness blocks it, **no order is placed.**

This is the human-in-the-loop control that matters for irreversible actions — and it's
valuable on **100%** of runs, no matter how capable the model is. The model proposes; the
human disposes.

What v2 still can't see is whether the agent picked the *best* discount or bought the *right*
items — guardrails gate spend, not correctness. That's next.

**Next:** check the agent's work, not just its spend → [v3](04-v3-verification.md).
