# I made a "dumb" model do a job reliably — without touching the model

*A small experiment in harness engineering, built from scratch.*

---

Here's a demo I can't stop thinking about. An engineer asks an AI agent to do a
multi-step task in a browser. The agent gets confused halfway, clicks the wrong
things, and then — this is the part that stings — confidently reports **"All done!"**
when it has done nothing of the sort.

Then the engineer does something clever. They **don't** reach for a bigger, smarter
model. They keep the same weak model and start improving the *scaffolding* around it:
real tools, honest feedback, a step that checks the work before trusting it. And the
same model that was flailing a minute ago starts completing the task, reliably.

That gap — between the model and the working agent — is **harness engineering.** I
wanted to make it concrete and *measurable*, so I built a tiny version of that demo
from scratch. Here's what I learned.

## The setup: hold the model constant, make the harness the only variable

The task is deliberately relatable: **"buy the cheapest in-stock blue hoodie in size
M, apply a coupon, and check out."** Everyone has done this. And it has a property
that makes it perfect for studying agents: there's an **irreversible action** at the
end (paying), and a crisp yes/no — *did an order actually get placed?*

The rules of the experiment:

- **The model never changes.** I used Anthropic's *smallest* model on purpose, at
  temperature 0. The whole point is to NOT lean on model intelligence.
- **The agent's powers never change.** It always has the same three tools — look at
  the page, click an element, type into a field. (Like a real browser agent.)
- **Only the harness changes** — six versions, each adding exactly one capability.
- **A deterministic grader scores every run**, with one unforgiving rule: no order
  placed, no points. You can't talk your way past it.

I ran the agent in a small simulated store (so results are reproducible) and graded
hundreds of runs per version. The model is identical in every single one.

## The villain of the story: "fake-done"

The dominant failure of the naive setup isn't dramatic crashes. It's the agent
cheerfully announcing:

> "I've found the perfect hoodie and placed your order. Confirmed! 🎉"

…with an empty cart. I call it **fake-done**, and if you've built agents you've seen
it. It's insidious because it *looks* like success. The model isn't broken — the
**harness never checked.**

## Six chapters, one model

**v0 — the naive loop.** Show the page as text, let the model type pseudo-actions,
parse them with a regex, trust it when it says "DONE." It fails two ways: garbled
actions, and fake-done. This is the floor.

**v1 — real tool-calling.** Give it a proper, schema-validated tool interface. The
garbled-action failures largely vanish and the score jumps. But I deliberately keep
the results *ungrounded* — clicks just return "ok," errors are swallowed — so the
model still acts blind and still fake-dones.

**v2 — grounding.** Now every action returns the resulting page, and errors are shown
honestly: *"that element doesn't exist; here's what's available," "that item is out of
stock," "that coupon is invalid."* The model starts **reacting to reality** instead of
hallucinating it. Another jump. (This is the SWE-agent insight: interface design, not
just the model, drives performance.)

**v3 — verification. The headline.** This is the chapter that kills fake-done. When
the model says it's finished, the harness **doesn't believe it** — it re-checks the
actual store state, and if no order exists, it pushes the model to keep going:

> "VERIFICATION FAILED: you have items in the cart but have NOT placed the order.
> Keep going… do not stop until you see an order confirmation."

The same weak model, unchanged, now actually *finishes the job.* This is the bend in
the curve. (Important detail: the verifier only looks at what the agent itself could
see — it never peeks at the grader's answer key. Otherwise the experiment would be
cheating.)

**v4 — context management.** On big, cluttered catalogs the agent drifts — forgets a
constraint, loops, loses the thread. So the harness keeps a tiny **ledger** of the
goal and progress in front of the model every turn, and compacts stale page dumps so
the signal stays sharp. This rescues the hardest tasks.

**v5 — safety.** A reliable agent that can spend your money unsupervised is not one
you want to ship. So the last chapter adds the **Codex-style safety envelope**:
approval modes and a **dry-run** before the single irreversible action (payment), plus
a real sandbox (the agent can only touch the store; the whole thing runs in a
container). Crucially, the accuracy *doesn't drop* — you get the human-in-the-loop
safety for free. That "it held steady" is itself the result.

```
v0  ██████████····················  naive text loop
v1  ████████████████··············  structured tool-calling
v2  ████████████████████··········  grounded observations
v3  ███████████████████████████···  verification loop   ← fake-done dies
v4  ████████████████████████████··  constraint ledger
v5  ████████████████████████████··  approval + sandbox
```
*(illustrative — the repo regenerates the real numbers from your own runs)*

## The takeaway

The line climbs from near-zero to reliable, and **the model never changed.** Every
gain came from the harness: structured tools, honest feedback, a verification step,
a ledger, a safety gate.

This reframes a lot of "the agent isn't smart enough" conversations. Often the agent
is plenty smart — the harness just isn't asking it to prove its work, or isn't showing
it what actually happened, or is taking "done" at face value. Those are *engineering*
problems with *engineering* fixes, and they're cheaper and more reliable than waiting
for the next model.

If you're building agents, the highest-leverage question usually isn't "which model?"
It's: **what does my harness verify before it believes the model?**

---

*Built from scratch in Python, following the architecture of OpenAI's Codex CLI
(tool-calling loop → grounding → verification → context management → approval +
sandbox). Everything — including the eval — runs in Docker and is fully reproducible.
The model is held constant the entire time.*
