# v3 — a verification loop (bounded)

**File:** [`checkout/harness/v3_verification.py`](../checkout/harness/v3_verification.py)
**Reproduce:** `make run V=v3` · or pick **v3** in the UI

## Guardrails gate spend; verification checks correctness

v2's guardrails say nothing about whether the agent did the *right* thing. v3 adds checks:

- **completion** — not "done" until *both* items have actually been bought, and once they are,
  don't let the agent keep buying (no duplicate orders);
- **pre-pay correctness** — before paying, check the cart holds the right cheapest item, not
  one already ordered, and — the key one on this task — that the **best discount is applied.**

Because the discount amounts are hidden, v3 can't say "use ENDOFSEASON." Instead it nudges the
agent to *explore*:

```python
if not tcs:                                  # the model thinks it's done
    gap = completion_gap(engine, task)       # both items bought?
    if gap is None:
        return AgentResult("verified", ...)
    ...                                       # else: "you still need to buy the red t-shirt"

# before paying, if a better code than the one applied exists:
issue = correctness_issue(engine, task)      # "a bigger discount may be available — try the
if issue and prepay_blocks < MAX_PREPAY_BLOCKS:   #  other promo codes and keep the lowest total"
    prepay_blocks += 1
    messages.append(tool_message(tc.id, f"REVIEW BEFORE PAYING: {issue}. Fix it first."))
    continue
```

Verified live, v3 lands the optimal result every time: it tries the codes, settles on
**ENDOFSEASON (40%)**, reuses it on the second checkout, buys exactly the two right items, and
stops — `stopped_reason="verified"`, two orders at `item × 0.60`.

## Bounded on purpose (the bug we fixed)

An earlier build had an *unbounded* version of this — the verifier kept blocking payment until
the cart was perfect and refused to let the agent stop. On a hard task the model couldn't
satisfy it and **thrashed to the step cap, placing no order at all.** The harness's safety was
*preventing* completion.

So v3's checks are strictly **bounded**: at most a couple of corrective nudges and a few
pre-pay blocks *per checkout*, then the harness accepts the agent's state and moves on. (The
pre-pay budget resets for each new order, so the second checkout gets a fair shot.) Two more
touches keep it honest: correctness is verified **before** the human is asked to approve (don't
bug a person about an order you're going to block), and a small **completion guard** stops the
agent the moment both items are bought.

**Next:** let the agent get better over time → [v4](05-v4-learning.md).
