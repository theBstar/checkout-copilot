# v1 — Structured tool-calling

**File:** [`checkout/harness/v1_tooluse.py`](../checkout/harness/v1_tooluse.py)
**Reproduce:** `make run V=v1 S=small SEED=0` · `make eval EV=v1`

## The one change

Replace the regex DSL with the real Anthropic **tool-use** loop. The model now calls
`observe` / `click` / `type_text` as proper tools with JSON-schema-validated inputs.
This is the canonical agentic loop:

```python
resp = client.create(system=sys, messages=messages, tools=tools)
messages.append(assistant_message(resp))
uses = tool_uses(resp)
if not uses:           # model ended its turn — v1 simply trusts it
    return AgentResult("model_done", steps, client.usage, text_of(resp))
for u in uses:
    result = registry.execute(u.name, dict(u.input or {}), engine)
    ...                # feed results back, loop
```

## What it fixes — and what it doesn't

**Fixed: malformed actions.** Tool inputs are schema-validated, so the "I couldn't
parse that" failures from v0 largely disappear. This alone is a real jump.

**Still broken: the model is ungrounded.** On purpose, v1 returns a bland `"ok"` for
every `click`/`type_text` and *swallows errors* — only `observe` reveals the page:

```python
body = page_to_text(result.observation) if u.name == "observe" else "ok"
```

So when the model clicks an out-of-stock product or an element that doesn't exist, it
is told `"ok"` and sails on believing it worked. And when it ends its turn claiming
success, v1 — like v0 — simply trusts it. **Fake-done survives.**

> The *tools* are identical to every later chapter. What's primitive here is how the
> harness presents their results. That's the point: the harness is the variable.

## Expected result

A clear jump over v0 (actions now execute), but capped well short of reliable —
ungrounded action and unverified completion keep failing.

**Next:** stop hiding reality from the model → [v2](03-v2-grounded.md).
