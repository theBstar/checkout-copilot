# A working AI agent is the easy part. The harness is the job.

*Building the anatomy of an agent harness from scratch — one piece at a time, mistakes included.*

---

The first time you watch an agent actually work, it's a little disarming.

You hand a model a few plain tools — look at the page, click a thing, type some text — point it
at a store it has never seen, and step back. And it just… shops. It reads the page, finds the
search box, adds things to a cart, walks through checkout, pays. No special prompting, no
hand-holding. First try. There's a small uncanny moment where you think: *wait, that's it?*

For a while, that moment is exactly why I didn't understand the fuss about **harness
engineering.** The agent works. What's left to build?

A lot, it turns out. Almost everything that matters, actually.

Because "it works in the demo" and "I'd let this touch real money, run while I'm asleep, and
get a little better every week" are not neighbors. They're not even in the same city. All the
distance between them — that's the harness. *An AI harness is everything around the model that
isn't the model.* And the only way I really understood that was to build one by hand and feel
where each piece had to go.

So I did. A small one, from scratch, added one layer at a time. Same system prompt the whole
way through — byte-identical, I actually md5-check it, because the entire point is that nothing
improves except the scaffolding. Same model too. One task, chosen to have just enough teeth:

> **Buy the cheapest red cap and the cheapest red t-shirt — as two separate orders — each at
> the lowest price, using the best of three discount codes.**

Here's the part that makes it interesting. The three codes — WELCOME, BLACKFRIDAY, ENDOFSEASON
— show up by name at checkout, but **their amounts are hidden.** The agent has no idea
ENDOFSEASON is the big one. It has to apply each, watch the total drop, and reason about what it
just saw. That single design choice is what forces every layer that follows to earn its keep.
Without it, a shopping errand stays an errand. With it, it becomes a tiny optimization problem
with a right answer the agent has to *discover.*

## v0 — a working agent

A loop, the tools, a bit of context management. It shops, it checks out, it genuinely works.

This is where most "look, an agent!" demos take their screenshot and stop. It's also,
quietly, where the real questions begin. It doesn't own its environment. It has no spending
limit. And — the one you can watch happen — it never checks its own work. With the discounts
hidden, the bare loop cheerfully pays with the very first code it tries and leaves money on the
table, every time. It isn't dumb. It just has no reason to look twice, and nobody built it one.

## v1 — a harness, not just a loop

The same agent, now wrapped so it *owns its environment*: set up, run, and — the part people
forget — guaranteed teardown, even when things go sideways.

It's also where environment-level truths live. This store runs an express checkout: one item
per order. So the two-order shape of the task isn't a request I'm hoping the model honors — the
*environment enforces it.* That's the first reflex of the job, and it took me a while to trust
it: when a behavior actually matters, don't write a politer prompt and cross your fingers. Make
the world the agent lives in guarantee it.

## v2 — guardrails, and the one that's actually interactive

Deterministic limits the model can't sweet-talk its way around. A hard cap on iterations, sure.
But the one that matters: **any order over $20 has to be approved by a human.**

Not a warning in a log somewhere. In the live demo the agent literally **stops mid-run, pops up
Order / Cancel, and waits for you.** Two checkouts means it asks you twice. Hit Cancel and that
purchase simply doesn't happen.

What I like about this layer is that its value has nothing to do with how good the model is.
You could swap in something ten times smarter and I'd still want this gate there. I am never
going to be comfortable with an agent moving real money unsupervised — not because I don't trust
the model, but because that's just not a thing you hand off. The agent proposes. A person
decides. That line doesn't move as models improve.

## v3 — verification (the layer this whole task was built for)

Guardrails control *spending.* They say nothing about whether the agent did the thing *well.*
That's v3: are both items bought? any accidental duplicates? and the big one — **is the best
discount actually applied?**

Since the amounts are hidden, the harness can't cheat and whisper "use ENDOFSEASON." It can
only nudge the agent to go *look*: a bigger discount might be out there, try the others, keep
the lowest total. So the agent tries them, watches the numbers, lands on ENDOFSEASON, carries
that to the second order, and stops. Optimal, run after run.

I want to be honest about how I got here, because the mistake taught me more than the success
did. My first verifier was **unbounded.** It refused to let the agent pay until the cart was
flawless — and on a genuinely hard run, it just… never let go. The agent spun, got blocked,
tried again, got blocked, all the way to the step cap, and **bought nothing at all.** I'd built
a harness so committed to correctness that it strangled the task. Sitting there watching it loop
toward zero was a real *oh.* A harness that deadlocks in the name of being right is worse than
no harness.

The fix is the actual lesson, the one I'd tell anyone starting out: verification has to be
**bounded.** Improve the odds, then get out of the way. Help, don't smother. (Two smaller
things fell out of the same realization: check the work *before* you interrupt a human for
approval, and the moment the agent is genuinely done, let it be done.)

## v4 — learning

The last thing standing between a clever script and something that feels like an agent: it gets
better. v4 hands the agent a `remember` tool, threads its past notes back into context, and
saves them to disk between runs.

The hidden-discount task is almost unfairly good for showing this off, because "ENDOFSEASON is
the best code" is a small, durable, reusable fact — exactly the kind of thing worth keeping. Run
it once and it discovers that the slow way, trying codes and watching totals. Run it again and
it **starts already knowing,** and just reaches for the best one. The whole value of memory
shows up in that gap between the first run and the second — which is, when you think about it,
the only honest definition of learning there is.

## The takeaway

Reach for a smarter model and you get a nicer v0. That's it. It does nothing for v1 through v4
— the environment ownership, the human-in-the-loop control, the bounded verification that finds
the right answer without strangling the task, the memory that compounds. None of that arrives
for free with a better model. You design it. You get it wrong — I got it wrong, on the layer I
most wanted to look smart on. You fix it.

If you're building agents right now, the model is increasingly the easy 20%. The harness —
what it's allowed to do unsupervised, what you check before you trust it, how it gets better
over time — is the other 80%. And unlike the weights, that part is genuinely, entirely yours.

---

*Built from scratch in Python with OpenAI tool-calling, runs entirely in Docker, with a live
visual demo on a single command — a rendered storefront, the per-checkout approval popup, a
memory panel you can watch fill in. Same system prompt across all five chapters (yes, really,
md5-checked). The framing owes a lot to Mitchell Hashimoto's writing on harness engineering and
to TejasQ's `basically-ai-harness` talk repo. Repo and full writeup in the comments.*
