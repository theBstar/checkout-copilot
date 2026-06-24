# v4 — Constraint ledger + context management

**File:** [`checkout/harness/v4_ledger.py`](../checkout/harness/v4_ledger.py)
**Reproduce:** `make run V=v4 S=large SEED=0` · `make eval EV=v3,v4 ES=large`

## The failure this targets

On big, cluttered tasks — the `large` scenario has a 20+ item catalog with pagination
— even a verified agent **drifts**: it forgets a constraint ("wait, was it size M?"),
re-searches in circles, or loses track of what it already did as the transcript grows.

## The one change (two related moves)

**1. A constraint ledger**, recomputed from observable state and re-injected every
turn, keeps the goal and progress in front of the model:

```python
def ledger_text(engine, task):
    return (
        f"[LEDGER] goal: cheapest IN-STOCK {task.color} {task.category} size {task.size}; "
        f"coupon wanted: {coupon_wanted}{coupon_note}. "
        f"progress -> in cart: {...}; coupon applied: {...}; order placed: {...}."
    )
```

**2. Context compaction** — old page dumps are stubbed so the context stays small and
the signal (ledger + recent pages) stays sharp:

```python
resp = client.create(system=sys, messages=compact(messages), tools=tools)
# compact() replaces all but the last few tool-result pages with a short stub
```

This is the hand-rolled, *visible* version of what Codex does with prompt-prefix
caching + compaction — we keep it explicit so you can see the mechanism.

## What it fixes

Long-task drift. The ledger is cheap insurance against the model losing the thread,
and compaction keeps cost and confusion from growing with the transcript. The
verifier from v3 is reused unchanged, so the fake-done guarantee still holds.

## Expected result

Little movement on the small scenarios (already near their ceiling), but it rescues
the `large` / multi-constraint cells — so it lifts the **aggregate**.

**Next:** make the reliable agent *safe* — gate the irreversible action → [v5](06-v5-codex.md).
