# v1 — a harness, not just a loop

**File:** [`checkout/harness/v1_harness.py`](../checkout/harness/v1_harness.py)
**Reproduce:** `make run V=v1` · or pick **v1** in the UI

## The line between a loop and a harness

v0 is a loop that uses an environment it was handed. v1 wraps that loop in a real
**harness** that *owns* the environment: it runs the whole interaction inside a `try/finally`
so the session is **always** cleaned up — even on error — and it always returns a clean
result no matter how the loop ends.

```python
try:
    for _ in range(max_steps):
        ...   # the same agent loop as v0
finally:
    # the harness owns the environment: always release the session.
    # (In a real browser harness this is where the page/session is closed.)
    engine.search_value = engine.coupon_value = ""
```

## Why this is its own chapter

For an in-memory store the teardown is small, so v1 behaves almost identically to v0 — the
point is **architectural, not behavioral.** "A loop with tools" is not a harness; a harness
*owns the environment lifecycle* (open it, bind tools to it, run inside it, guarantee
cleanup). It's the foundation every later component plugs into — the spend gate, the
verification, the memory all live in this owned lifecycle.

It's also where environment-level rules live. This store, for instance, runs an **express
checkout: one item per order** — so the two-order shape of the task is enforced by the
environment, not left to the model's goodwill. That's the harness engineer's first move:
when behavior matters, make the environment guarantee it.

This mirrors the reference repo's split between `5-loop.ts` (the loop) and `6-harness.ts`
(the harness that owns the browser session).

**Next:** add limits the model can't bypass → [v2](03-v2-guardrails.md).
