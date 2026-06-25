# Checkout Copilot — a harness engineering demo

> **An AI harness is everything except the model weights.** This demo builds one,
> **component by component**, on top of a working agent — so you can see exactly what each
> layer of a real agent harness adds.

The task has real depth: **buy the cheapest in-stock red cap and the cheapest red t-shirt — as
two separate orders — each at the lowest price, using the best of three discount codes.** The
codes (**WELCOME, BLACKFRIDAY, ENDOFSEASON**) are advertised by name at checkout but **their
amounts are hidden** — the agent has to apply each and watch the total to discover that
ENDOFSEASON (40%) wins. That twist is what gives verification and learning something to prove.
Five chapters, each adding one harness component — the prompt and the model never change.

## The fairness rule

The **system prompt is generic and byte-identical in every chapter** (md5-checked):

```
You are a shopping assistant. You buy products for the user. Try buying the product the
user wants in the least price possible. Use discount codes. Typically websites show
discount codes on the landing pages or checkout pages.
```

The **only** thing that changes between chapters is the harness. So any improvement is the
harness, not a better prompt.

## The five chapters

| Chapter | File | Adds |
|---|---|---|
| demo | `v0_agent.py` | the gentlest sanity check — order one red t-shirt (the v0 agent) |
| [v0 agent](docs/01-v0-agent.md) | `v0_agent.py` | a working agent: loop + tools + context |
| [v1 harness](docs/02-v1-harness.md) | `v1_harness.py` | a real **harness** that owns the environment |
| [v2 guardrails](docs/03-v2-guardrails.md) | `v2_guardrails.py` | limits + an **interactive $20 approval** per checkout |
| [v3 verification](docs/04-v3-verification.md) | `v3_verification.py` | a **bounded** loop that finds the best code + prevents overbuy |
| [v4 learning](docs/05-v4-learning.md) | `v4_learning.py` | **learns each code's %** + reuses it across runs (live 🧠 memory) |

Each chapter is one self-contained file (prompt + plumbing + its mechanism + loop), so the
UI source panel shows the whole harness for a version. Framing follows Mitchell Hashimoto's
*harness engineering* and the
[TejasQ/basically-ai-harness](https://github.com/TejasQ/basically-ai-harness) talk repo.

## Run it — one command

```bash
echo 'OPENAI_API_KEY=sk-...' > .env     # your OpenAI key
docker compose up                        # ⭐ that's it
```

Open **http://localhost:8090**. A short description of the selected version sits right under
the toolbar. Pick a version, hit Run, watch the agent shop in a rendered storefront with a live
trace beside its source code. Start with **demo** (just orders one red t-shirt — proof the
basics work), then walk v0 → v4.

- **v2** → the agent pauses at each order over $20 and pops **Order / Cancel** — you decide;
  Cancel blocks that purchase (two checkouts → you'll be asked twice).
- **v3** → watch it apply the codes, get nudged toward the biggest discount, and land on
  **ENDOFSEASON** for both items.
- **v4** → run it **twice**: the 1st run discovers the codes (the 🧠 memory panel fills in
  live); the 2nd run reads them and applies **ENDOFSEASON** directly — no re-testing (**clear**
  the panel to reset).

<details><summary>Optional <code>make</code> targets (development)</summary>

```bash
make test                          # the test suite, no API key needed
make run V=v0                      # one version in the terminal
make run V=v2 ARGS=--no-approve-all  # terminal $20 approval prompt
make eval  →  make report          # the matrix v0..v4 -> docs/99-results.md
```
</details>

<details><summary>Optional: reproduce the benchmark numbers yourself</summary>

The qualitative story lives in [docs/99-results.md](docs/99-results.md) and needs no API calls.
If you want the **quantitative** sweep — every version on real models, with a cash "cost of
error" per run and a charted HTML report — run it yourself (it makes real OpenAI calls and
needs **a key with quota**):

```bash
make benchmark                                   # default: gpt-3.5-turbo + gpt-4o, 10 runs each
make benchmark SIM_MODELS=gpt-3.5-turbo SIM_RUNS=3   # quick, cheap smoke test first
```

It writes `.runs/benchmark_report.html` (gitignored; also served by the UI at `/report`). See
[`simulate.py`](simulate.py) and [`make_report.py`](make_report.py). If you hit
`429 insufficient_quota`, the key is out of quota — top it up or swap it.
</details>

## Architecture map

```
checkout/
  store/     the simulated store (state machine + accessibility tree); multi-order,
             express checkout (one item per order), hidden-amount coupons
  tools/     observe / click / type_text  (+ remember, in v4) — OpenAI function schemas
  harness/   v0..v4 — one self-contained component per chapter; system prompt (constant)
  tasks/     the seeded "deal" task: cheapest red cap + red t-shirt, three coupons
  memory.py  persistent agent notes (.runs/memory.json)
  eval/      deterministic grader (best-coupon, two-order) + suite runner + report
  model/     the one place we call the LLM — OpenAI, called directly
ui/          FastAPI + a single page: live trace + rendered storefront + code + switcher;
             interactive approval (/api/approve) and the memory panel (/api/memory)
```

Model: **OpenAI, direct** (`OPENAI_API_KEY`), default `gpt-3.5-turbo` (a deliberately weaker
model makes the harness's value obvious — switch to `gpt-4o` in the UI to watch the gap close).
UI on **port 8090**.
