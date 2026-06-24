# 00 — Overview: what is a harness, and why does it decide success?

A language model is not an agent. By itself it produces text. The **harness** is
everything around it that turns text into reliable action:

- the **loop** that calls the model, runs its tool calls, and feeds results back,
- the **tools** and how their results are presented (the agent's senses),
- **grounding** — making the model react to what actually happened,
- **verification** — checking the world before believing the model's "done,"
- **context management** — keeping the goal sharp over long tasks,
- the **safety envelope** — approval and sandboxing around irreversible actions.

The popular framing is "the model is the product." In practice, especially for
web/computer-use agents, **the harness is where reliability is won or lost.** This
demo makes that claim measurable.

## The experiment

- **One task, many times.** Buy the cheapest in-stock product matching a few
  constraints, optionally apply a coupon, and actually check out.
- **One model, held constant and weak.** Anthropic's smallest tier (`claude-haiku-4-5`),
  `temperature=0`. We never change the model. We never change the tools' powers.
- **The harness is the only variable.** Six versions, each adding one capability.
- **A deterministic grader** scores each outcome, with one hard gate: *did an order
  actually get placed?* No amount of confident prose earns points if the cart was
  never paid.

## The failure that motivates everything: fake-done

The weak model, in a naive harness, repeatedly does this:

> "I've found the perfect hoodie and placed your order. Order confirmed! 🎉"

…having clicked nothing. This is **fake-done**: the model reports success it didn't
achieve. It's not a model that's lying so much as a harness that never checked. The
headline chapter ([v3](04-v3-verify.md)) fixes it with a verification loop — and the
success rate jumps.

## The store (so the eval is honest)

The agent shops in a **simulated store**: a deterministic state machine that renders
an *accessibility tree* (a list of elements with ids) and accepts three tools —
`observe`, `click`, `type_text`. This mirrors how a real browser agent works, but it
is fully reproducible, so the only nondeterminism in the whole experiment is the
model's own sampling (which we pin with `temperature=0` and average over trials).

Each task is generated from a `(scenario, seed)` pair and comes with distractors and
traps: cheaper items in the wrong size, a cheaper-but-out-of-stock "trap," an invalid
coupon you must not get stuck on. See `make task S=medium SEED=0`.

## Reading order

1. [v0 — naive text loop](01-v0-naive.md)
2. [v1 — structured tool-calling](02-v1-tooluse.md)
3. [v2 — grounded observations](03-v2-grounded.md)
4. [v3 — verification loop](04-v3-verify.md) ← the headline
5. [v4 — constraint ledger + compaction](05-v4-ledger.md)
6. [v5 — approval modes + dry-run + sandbox](06-v5-codex.md)
7. [Results](99-results.md)

Each chapter: the failure mode, the one change (with the code), and how to reproduce
the numbers yourself.
