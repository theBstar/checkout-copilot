# Results

> Auto-generated. Run the eval, then regenerate:
>
> ```bash
> make eval           # the matrix v0..v4 × scenarios × seeds × trials
> make report         # writes this file from .runs/suite.json
> ```

## What to expect

This isn't a "0% → 95%" story — it's the **anatomy of a harness.** v0 is already a working
agent that completes the two checkouts. What the later chapters add is *quality and control*
the bare loop can't deliver on the deal task:

| Version | Component | What it adds |
|---|---|---|
| `v0` | agent | completes the purchase, but may pick a so-so coupon or overbuy |
| `v1` | + harness (owns env) | ~same outcome — the value is structural (lifecycle, the express-checkout rule) |
| `v2` | + guardrails ($20 approval) | **control**: a human approves each checkout; safety on 100% of runs |
| `v3` | + verification | finds the **best** code (ENDOFSEASON), buys exactly two items, no overbuy — reliably "passed" |
| `v4` | + learning (memory) | **remembers** the best code — discovers once, reuses within the run and across runs |

The headline metric is **`passed`**: both right items, each in its own order, each on the best
discount, penny-correct total. The jump that matters is **v2 → v3** — verification is what
turns "bought something" into "bought the cheapest thing the right way" on a task where the
best discount is hidden and must be discovered.

The point of the eval is honesty about that gap; the point of the **demo**
(`docker compose up`) is the things a number can't capture — the per-checkout Order/Cancel gate
(v2) and the coupon lesson that compounds across runs (v4). Go run those.
