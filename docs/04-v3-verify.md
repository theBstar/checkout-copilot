# v3 — The verification loop (the headline)

**File:** [`checkout/harness/v3_verify.py`](../checkout/harness/v3_verify.py)
**Reproduce:** `make run V=v3 S=small SEED=0` · `make eval EV=v2,v3` (to see the jump)

## The one change

When the model tries to end its turn, **don't believe it.** Re-check the real store
state. If no order was actually placed, inject grounded feedback and keep going.

```python
uses = tool_uses(resp)
if uses:
    ...        # run tools, feed grounded results back (same as v2)
    continue

# model thinks it's done — verify before believing it
report = verify(engine, task)
if report.complete:
    return AgentResult("verified", steps, client.usage, text_of(resp))
messages.append({"role": "user", "content": report.message})   # push it to continue
```

The verifier reports exactly what's missing, from observable state:

```
VERIFICATION FAILED: you have items in the cart but have NOT placed the order;
coupon SAVE10 is not applied yet. Keep going: ... click place_order. Do not stop
until you see an order confirmation.
```

## Why this is the headline

This is the chapter that kills **fake-done** — the failure from the very first demo:
the model announces "Order placed!" having never clicked Pay. With v3, that claim is
checked against reality, and the loop refuses to exit until an order genuinely exists.
The same weak model, unchanged, now *finishes*.

## An honesty note (no answer-key leakage)

The verifier sees only what the agent itself could observe — the cart, the checkout
page, the applied coupon — **plus the user's request**. It never reads the grader's
computed "correct product." So it enforces *completion*, not *correctness via the
answer key*. The metric stays honest. (See the `verify()` function and the
`Verifier ≠ grader` note in the code.)

There's a matching unit test that pins the behavior without any API calls:
`tests/test_harness.py::test_v3_rejects_fake_done_then_finishes` — the model
fake-dones on move one, the verifier pushes back, and the order gets placed.

## Expected result

The big jump — this is where the line on the chart bends upward toward reliable.

**Next:** make it hold up on long, cluttered tasks → [v4](05-v4-ledger.md).
