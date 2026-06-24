# v2 — Grounded observations + error feedback

**File:** [`checkout/harness/v2_grounded.py`](../checkout/harness/v2_grounded.py)
**Reproduce:** `make run V=v2 S=small SEED=0` · `make eval EV=v2`

## The one change

Every tool result now carries **the resulting page** and **surfaces errors** instead
of swallowing them. One line of difference from v1:

```python
results.append({
    "type": "tool_result",
    "tool_use_id": u.id,
    "content": grounded_result_text(result),   # page state + "ERROR: ..." when it failed
    "is_error": result.is_error,
})
```

Now the model sees the truth:

```
ERROR: No element 'buy_now' on the 'product' page. Available elements: add_to_cart, nav_cart, nav_search, product_info
ERROR: Element 'add_to_cart' is disabled (the product is out of stock).
ERROR: Coupon 'SAVE50' is not valid. No discount applied.
```

## What it fixes

The model can finally **react to reality**: retry with a valid element id, pick a
different (in-stock) product when one is out of stock, notice a coupon didn't apply.
The "acting on an imagined DOM" failure from v1 largely goes away. This is the
[SWE-agent](https://arxiv.org/abs/2405.15793) lesson in miniature — *interface design,
not just the model, drives performance.*

## What it doesn't fix

v2 still **trusts the model about being done.** When it ends its turn, we accept it.
So the model that navigates well but stops one click short of `place_order` — cart
full, shipping typed, but never paid — still scores **zero**. Fake-done is now the
*dominant* remaining failure, which is exactly why the next chapter targets it.

## Expected result

A solid improvement over v1, but a ceiling remains: premature "done" is still
unchecked.

**Next:** stop trusting "done" — verify it → [v3](04-v3-verify.md).
