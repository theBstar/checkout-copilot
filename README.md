# Checkout Copilot — a harness engineering demo

> **Thesis:** keep the *model* constant and deliberately weak, and show that
> **harness engineering alone** turns it from "confidently reports done without
> doing the work" into "reliably gets the job done."

A weak model is asked to do a relatable web task — *"buy the cheapest in-stock blue
hoodie in size M, apply coupon SAVE10, and check out."* A naive harness lets it
flail: it invents products, clicks buttons that aren't there, and cheerfully
announces **"Order placed!"** having never clicked Pay (**fake-done**).

We then rebuild the harness from scratch, one capability per chapter, following the
shape of **[OpenAI Codex CLI](https://github.com/openai/codex)** (tool-calling loop →
grounding → verification → context management → approval modes + sandbox). The
**same weak model** climbs from near-zero to reliable. We measure every step.

```
v0  ██████████····················  naive text loop
v1  ████████████████··············  structured tool-calling
v2  ████████████████████··········  grounded observations
v3  ███████████████████████████···  verification loop   ← kills fake-done
v4  ████████████████████████████··  constraint ledger
v5  ████████████████████████████··  approval + sandbox
```
*(illustrative — run `make eval` to fill in your measured numbers in [docs/99-results.md](docs/99-results.md))*

## Why this is interesting

In real-world agents (browser/computer-use especially) the model is rarely the
bottleneck — the **harness** is. This repo is a small, measurable proof of that,
and a from-scratch tour of the techniques that matter.

## Everything runs in Docker

```bash
cp .env.example .env && $EDITOR .env       # add ANTHROPIC_API_KEY
make build                                  # build the image
make test                                   # pytest in the container (no API key needed)

make task S=medium SEED=0                    # print a task + its store (no model)
make run  V=v3 S=medium SEED=0               # watch one chapter shop + check out
make run  V=v5 S=small APPROVAL=on-request   # you approve the payment
make eval                                    # the full matrix v0..v5
make report                                  # regenerate docs/99-results.md
```

## How to read it

Start with **[docs/00-overview.md](docs/00-overview.md)**, then the chapters in order.
Each chapter maps to exactly one file under [`checkout/harness/`](checkout/harness/)
and changes exactly one thing:

| Chapter | File | Adds | Kills |
|---|---|---|---|
| [v0](docs/01-v0-naive.md) | `v0_naive.py` | naive text loop | (the strawman) |
| [v1](docs/02-v1-tooluse.md) | `v1_tooluse.py` | structured tool-calling | malformed actions |
| [v2](docs/03-v2-grounded.md) | `v2_grounded.py` | grounded observations | acting on an imagined page |
| [v3](docs/04-v3-verify.md) | `v3_verify.py` | **verification loop** | **fake-done** |
| [v4](docs/05-v4-ledger.md) | `v4_ledger.py` | constraint ledger + compaction | long-task drift |
| [v5](docs/06-v5-codex.md) | `v5_codex.py` | approval modes + dry-run + sandbox | unsafe/irreversible actions |

The full writeup essay is in [essay/linkedin.md](essay/linkedin.md).

## Architecture map

```
checkout/
  store/     the simulated web store (deterministic state machine + accessibility tree)
  tools/     observe / click / type_text  (mirror a real browser agent; identical across chapters)
  harness/   v0..v5 — the pedagogical core, one readable loop per chapter
  tasks/     seeded task + catalog generation (the eval "fixtures")
  eval/      deterministic grader + suite runner + report
  model/     the one place we call the LLM (Haiku, temperature 0)
```

The store is simulated (not a real browser) so the eval is reproducible. The tool
interface mirrors a real browser agent, so swapping in Playwright later is a
back-end change behind the same three tools.
