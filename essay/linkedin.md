# A working AI agent is the easy part. The harness is the job.

*Building the anatomy of an agent harness from scratch — one component at a time.*

---

Spin up an "agent" today and it mostly works on the first try. Give GPT-4o-mini a shopping
task and a few tools — look at the page, click, type — and it'll search a store it's never
seen, add things to a cart, and check out. No heroics.

So why does anyone talk about **harness engineering**? Because "it mostly works" is the
*start* of the problem, not the end. The gap between a demo that works once and a system you'd
let touch real money, run unattended, and improve over time — that gap is the harness. *An AI
harness is everything except the model weights.*

I built a tiny one from scratch to make the parts concrete. Same system prompt throughout
(byte-identical, md5-checked), same model, one task with enough depth to be interesting:

> **Buy the cheapest red cap and the cheapest red t-shirt — as two separate orders — each at
> the lowest price, using the best of three discount codes.**

The twist: the codes (WELCOME, BLACKFRIDAY, ENDOFSEASON) are shown by name at checkout, but
**their amounts are hidden.** The agent doesn't know ENDOFSEASON is the biggest. It has to
apply each and watch the total drop to find out. That one design choice is what makes the
harness layers earn their keep.

## v0 — a working agent

A loop, the tools, a bit of context management. It shops and checks out. Genuinely works.
This is where most "look, an agent!" demos stop. It's also where the real questions begin: it
doesn't own its environment, it has no spend limit, and — the visible one here — it never
checks its own work. With the discounts hidden, a bare loop happily pays with the first code
it tries and leaves money on the table.

## v1 — a harness, not just a loop

The same agent, now wrapped so it *owns its environment* — set up, run, and **guaranteed
teardown**. It's also where environment-level rules live: this store runs an express checkout,
one item per order, so the two-order shape of the task is *enforced by the environment*, not
left to the model's goodwill. That's the harness engineer's first instinct — when behavior
matters, make the environment guarantee it, don't hope the model complies.

## v2 — guardrails, and the one that's actually interactive

Deterministic limits the model can't talk its way past: a hard iteration cap, and the good
one — **any order over $20 has to be approved by a human.** Not a logged warning. In the UI
the agent **pauses mid-run and pops Order / Cancel**, and waits for you. Two checkouts means
you're asked twice. Click Cancel and that purchase is blocked.

This layer's value doesn't care how smart the model is. You'll never want an agent spending
real money unsupervised, no matter how good it gets. The model proposes; a human disposes.

## v3 — verification (the one this task is built for)

Guardrails gate spend but say nothing about *correctness*. v3 checks the work: are both items
bought? any duplicates? and — the key one — **is the best discount applied?** Since the
amounts are hidden, it can't say "use ENDOFSEASON"; it nudges the agent to *explore*: "a
bigger discount may be available — try the other codes and keep the lowest total." The agent
tries them, lands on ENDOFSEASON, reuses it on the second order, and stops. Optimal, every run.

I built an earlier version of this wrong: my verifier was **unbounded**, blocking payment until
the cart was perfect and refusing to let the agent finish — so on a hard run it **thrashed to
the step cap and bought nothing.** The fix is the real lesson: verification has to be
**bounded** — improve the odds, then get out of the way. A harness that deadlocks the task in
the name of correctness is worse than no harness. (Two more touches: verify *before* you bug
the human for approval, and stop the agent the moment it's actually done.)

## v4 — learning

The last thing that separates a script from an agent: it gets better. v4 gives the agent a
`remember` tool, injects past notes into context, and persists them to disk. The hidden-discount
task is perfect for it — discovering that ENDOFSEASON wins is a durable, reusable fact. Run it
twice and the second run **starts knowing** what the first one learned, and applies the best
code immediately instead of rediscovering it. The value of memory shows up *across* runs —
which is exactly what learning means.

## The takeaway

Picking a smarter model gives you a better v0. It does nothing for v1 through v4 — the
environment ownership, the human-in-the-loop control, the bounded verification that finds the
optimal answer without deadlocking, the memory that compounds. Those are **engineering**:
things you design, test, and own.

If you're building agents, the model is increasingly the easy 20%. The harness — what it's
allowed to do unsupervised, what you verify before you trust it, how it gets better — is the
other 80%, and it's the part that's actually yours.

---

*Built from scratch in Python, OpenAI tool-calling, runs entirely in Docker with a live
visual demo (rendered storefront, per-checkout approval, a memory panel) on one command.
Same system prompt across all five chapters. Framing owes a lot to Mitchell Hashimoto's
writing on harness engineering and TejasQ's `basically-ai-harness` talk repo. Repo + writeup
in the comments.*
