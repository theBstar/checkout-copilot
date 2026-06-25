# v4 — learning (memory)

**File:** [`checkout/harness/v4_learning.py`](../checkout/harness/v4_learning.py)
**Reproduce:** pick **v4** in the UI and **run it twice** · 🧠 memory panel shows the notes

## The agent that gets better over time

The full harness from v3, plus the one thing that lets an agent improve: **memory.** v4 gives
the agent a **scratchpad** — a living bullet list it sees every turn, holding the discount
codes it has saved and a checklist of items with their status. The harness keeps the item
status fresh from the store, but it **never writes the codes for the agent**: the agent
populates those itself with the `remember` tool as it discovers each one.

```python
def render_scratchpad(task, engine):
    lines = ["Items to be ordered:"]           # the task first — what fills the blank memory
    for spec in task.items:                    # status read live from the store, always current
        ordered = any(spec.matches(engine.catalog[b]) for b in ordered_pids(engine))
        lines.append(f" - {spec.text()} - {'ORDERED' if ordered else 'not ordered yet'}")
    codes = load_memory()                      # then the codes the AGENT appends with remember()
    lines += ["", "Discount codes with discount percentage:"]
    lines += [f" - {c}" for c in codes] or [" - (none yet — remember() each one)"]
    return "\n".join(lines)
```

The scratchpad is rewritten in place each turn (a fixed slot right after the goal), so the
model always sees current state without a churn of new messages. Nothing about memory is
hard-coded or pre-seeded — it starts empty and the agent fills it in.

## Seeing it work

Run v4 once, then again. Verified live:

```
run #1 (cold)  →  the agent tries codes, sees each % at checkout, and calls remember(...) to
                  save what it found — e.g. "BLACKFRIDAY = 30% off". It buys both items, passed.
run #2 (warm)  →  starts with its own saved notes in the scratchpad, so it skips re-testing
                  the codes it already knows.
```

Because the agent writes its own memory, what it keeps is up to it — that's the honest version
of "learning." The 🧠 memory panel shows the scratchpad updating **live** (the run streams
`scratchpad` events) as items tick to ORDERED and notes appear; **clear** resets it.

**Back to** [the overview](00-overview.md) · [the results](99-results.md).
