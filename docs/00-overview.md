# 00 — Overview: the anatomy of an agent harness

A language model is not an agent. The **harness** is everything around the weights — the
loop, the tools, the context you feed it, the guardrails, the verification, the memory —
that turns a model into something you can trust to do real work. *"An AI harness is
everything except the model weights."*

This demo builds one **component by component**, on top of a *working* agent, on a task with
enough depth that each layer has real work to do:

> **Buy the cheapest in-stock red cap and the cheapest in-stock red t-shirt — as two separate
> orders — each at the lowest price, using the best of three discount codes.**

The catch: the three codes (**WELCOME, BLACKFRIDAY, ENDOFSEASON**) are advertised by name at
checkout, but **their amounts are hidden.** The agent doesn't know ENDOFSEASON is the biggest
(40%) — it has to *apply each and watch the total drop* to find out. That single twist turns a
shopping errand into a real optimization, and it's what gives verification and learning
something to prove.

## The fairness rule

The **system prompt is generic and byte-identical in every chapter** (md5-checked):

```
You are a shopping assistant. You buy products for the user. Try buying the product the
user wants in the least price possible. Use discount codes. Typically websites show
discount codes on the landing pages or checkout pages.
```

The task is stated as a plain request. **The only thing that changes between chapters is the
harness.** So any improvement you see is the harness, not a better prompt.

## The five chapters

1. [v0 — agent](01-v0-agent.md): a working agent — prompt + tools + loop + context. It shops
   and checks out, but with no verification it can grab a so-so coupon or overbuy.
2. [v1 — harness](02-v1-harness.md): the same agent, wrapped in a real **harness** that *owns
   the environment* (setup → run → guaranteed teardown).
3. [v2 — guardrails](03-v2-guardrails.md): deterministic limits the model can't bypass —
   including a **spend gate**: every order over **$20 needs human review** (the UI pops
   **Order / Cancel** per checkout and the agent waits for you).
4. [v3 — verification](04-v3-verification.md): a **bounded** loop that checks the work — both
   items bought, no duplicates, and *"a bigger discount may be available, try the other
   codes"* — nudging the agent onto **ENDOFSEASON** without ever thrashing.
5. [v4 — learning](05-v4-learning.md): a `remember` tool + memory that **persists across
   runs** — the agent discovers ENDOFSEASON is best once, writes it down, and applies it
   straight away next time.

The three classic core components — **context (v0), guardrails (v2), verification (v3)** —
plus the two that make it production-shaped: **environment ownership (v1)** and **learning
(v4)**. Framing follows Mitchell Hashimoto's *harness engineering* and the
[TejasQ/basically-ai-harness](https://github.com/TejasQ/basically-ai-harness) talk repo:
*"whenever an agent makes a mistake, you engineer the environment so it won't make that
mistake again."*

## How to read it

Run it: `docker compose up` → **http://localhost:8090**. A one-line description of each version
sits under the toolbar. Start with the **demo** version (the simplest task — just order one red
t-shirt — to see the bare agent work), then pick v0 → v4, hit Run, and watch the agent shop in a
rendered storefront with a live trace beside its source. Try **v2** (you'll approve each
checkout) and **v4** (run it twice — the 2nd run reads the coupon lesson the 1st one wrote).
Model: OpenAI, default `gpt-3.5-turbo` (weak on purpose — switch to `gpt-4o` to watch the gap
close).

Then the chapters in order, and the [essay](../essay/linkedin.md) for the argument.
