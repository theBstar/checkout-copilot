# v0 — The naive text loop

**File:** [`checkout/harness/v0_naive.py`](../checkout/harness/v0_naive.py)
**Reproduce:** `make run V=v0 S=small SEED=0` · `make eval EV=v0`

## The strawman

The simplest thing that could possibly work: show the model the page as text, ask it
for "the next action" in a little pseudo-syntax, parse that with a regex, execute it,
repeat. No real tool API. Errors are swallowed. When the model says `DONE`, we believe
it.

```python
ACTION: click(element_id)
ACTION: type(element_id, "text to type")
DONE        # only when the order is fully placed
```

## What goes wrong

Two failures dominate, and they're the two failures this whole series exists to fix:

1. **Malformed actions.** The weak model writes prose, or `click the blue hoodie`, or
   invents an id. The regex misses it; the step is wasted; nothing happens.
2. **Fake-done.** With nothing forcing completion, the model declares `DONE` after
   adding an item to the cart — or after doing nothing at all — confident the job is
   finished. The grader's hard gate (*was an order actually placed?*) says no.

Because we swallow execution errors, the model is never told that its click hit a
button that doesn't exist. It is flying blind and doesn't know it.

```python
try:  # naive: execute and ignore whether it actually worked
    if kind == "click":
        do_click(engine, el)
    elif kind == "type":
        do_type(engine, el, val)
except ActionError:
    pass  # swallowed — the model is never told it failed
```

## Expected result

Low — typically a small fraction of tasks complete, and many of those by luck. This is
the floor we measure everything else against. See [99-results.md](99-results.md).

**Next:** give the model a real tool interface so its actions are structured and
validated → [v1](02-v1-tooluse.md).
