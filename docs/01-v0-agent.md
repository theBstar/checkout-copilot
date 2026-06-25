# v0 — a working agent

**File:** [`checkout/harness/v0_agent.py`](../checkout/harness/v0_agent.py)
**Reproduce:** `make run V=v0` · or pick **v0** in the UI

## Not a strawman — the starting point

v0 is already a functional agent: the shopping system prompt, the tools (`observe` /
`click` / `type_text`), an agent loop that feeds tool results back, and basic **context
management** (compaction of stale page dumps).

```python
for _ in range(max_steps):
    resp = client.create(system=SYSTEM, messages=compact(messages), tools=tools)
    messages.append(assistant_message(resp))
    tcs = tool_calls(resp)
    if not tcs:
        return AgentResult("model_done", steps, client.usage, text_of(resp))
    for tc in tcs:
        result = registry.execute(tc.function.name, tool_args(tc), engine)
        messages.append(tool_message(tc.id, grounded_result_text(result)))
```

The prompt says nothing specific about *this* store. Given the task and the tools, the agent
calls `observe`, sees the catalog, buys the red cap (its own checkout), then the red t-shirt
(a second checkout — the store enforces one item per order), and tries a discount code along
the way. It genuinely completes the purchase.

## What it doesn't have

It's just a loop. It doesn't *own* its environment, it has no spend guardrail, and — most
visibly on this task — **it doesn't check its own work.** With the discount amounts hidden, a
plain loop will often apply the first code it tries (say WELCOME, 20%) and pay, leaving money
on the table; with nothing watching for "done," it can also buy a duplicate. Those are the
next chapters — each adds exactly one harness component, on top of this same agent, with the
same prompt.

**Next:** make it a real harness → [v1](02-v1-harness.md).
