# v5 — Approval modes + dry-run + sandbox

**File:** [`checkout/harness/v5_codex.py`](../checkout/harness/v5_codex.py)
**Reproduce:** `make run V=v5 S=small APPROVAL=on-request` (you approve the payment)

## The shift in what we're optimizing

v0→v4 chased *accuracy*. v5 chases *safety* — because a reliable agent that can spend
your money unsupervised is not something you want to deploy. This is the part of the
[Codex CLI](https://github.com/openai/codex) architecture that makes it production-shaped.

## The one change

The single irreversible action in this whole demo is `place_order` (it charges the
card). v5 puts a **gate** in front of exactly that action, with a **dry-run** summary
so a human approves against real numbers:

```python
is_payment = u.name == "click" and tool_input.get("element_id") == "place_order"
if is_payment and _gated(approval):
    summary = order_summary(engine)            # [DRY-RUN] will charge: items=[...] total=$...
    if not approve(summary):
        ...                                     # payment declined — order NOT placed
        continue
result = registry.execute(u.name, tool_input, engine)
```

**Approval modes** (Codex's names): `auto` acts freely; `on-request` / `untrusted`
require human sign-off before payment; the callback is what asks. In the eval the
callback auto-approves; in the CLI it prompts you:

```
[DRY-RUN] place_order will charge: items=[Blue Hoodie $54.20] coupon=SAVE10 total=$48.78
Approve payment? [y/N]
```

**Sandbox.** Two real boundaries: the agent can only ever touch the simulated store
(it has no other tools), and the whole process runs inside the Docker container — no
host, no network. That's the Codex sandbox idea made literal.

## What to expect from the metric

It should **hold steady vs v4**, not jump — in the eval we auto-approve, so accuracy
is unchanged. *That's the result:* you can add a human-in-the-loop safety envelope
around the irreversible step without sacrificing the reliability you built. There's a
unit test that the decline path actually blocks the order:
`tests/test_harness.py::test_v5_declined_payment_blocks_order`.

## Where this goes next

Swap the simulated store for Playwright behind the same three tools (`observe` /
`click` / `type_text`) and you have a real browser agent with the same harness
guarantees. The store is a back-end detail; the harness is the transferable part.

**Back to:** [the results](99-results.md) · [the overview](00-overview.md).
