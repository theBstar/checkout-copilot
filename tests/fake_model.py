"""A scripted, duck-typed stand-in for ModelClient — exercises the agent loops with
zero API calls. Mimics the OpenAI chat-completions response shape the harness reads."""

from __future__ import annotations

import json


class _Function:
    def __init__(self, name: str, arguments: str):
        self.name = name
        self.arguments = arguments


class _ToolCall:
    def __init__(self, call_id: str, name: str, arguments: str):
        self.id = call_id
        self.type = "function"
        self.function = _Function(name, arguments)


class _Message:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls


class _Choice:
    def __init__(self, message, finish_reason):
        self.message = message
        self.finish_reason = finish_reason


class _Usage:
    prompt_tokens = 1
    completion_tokens = 1


class FakeResp:
    def __init__(self, message, finish_reason):
        self.choices = [_Choice(message, finish_reason)]
        self.usage = _Usage()


def text_turn(text: str) -> FakeResp:
    return FakeResp(_Message(content=text), "stop")


def end_turn(text: str = "All done!") -> FakeResp:
    return text_turn(text)


def tool_turn(name: str, args: dict, call_id: str = "call_0") -> FakeResp:
    tc = _ToolCall(call_id, name, json.dumps(args))
    return FakeResp(_Message(content=None, tool_calls=[tc]), "tool_calls")


class FakeClient:
    """Returns pre-scripted responses, one per create() call."""

    def __init__(self, script: list[FakeResp]):
        self._script = list(script)
        self.calls = 0

    def create(self, *, system, messages, tools=None):
        self.calls += 1
        if not self._script:
            return text_turn("done")
        return self._script.pop(0)

    @property
    def usage(self) -> dict:
        return {"calls": self.calls, "input_tokens": 0, "output_tokens": 0}


def optimal_tool_script(task) -> list[FakeResp]:
    """A perfect sequence of tool calls that buys every requested item at the best price.
    Coupons are applied at CHECKOUT; in "best" mode each item is its own order (two checkouts)."""
    from checkout.eval.grader import correct_products, expected_coupon

    code = expected_coupon(task)
    steps: list[FakeResp] = []
    i = 0

    def call(name, args):
        nonlocal i
        i += 1
        return tool_turn(name, args, call_id=f"call_{i}")

    def add(spec, target):
        return [
            call("click", {"element_id": "nav_search"}),  # back to results (also from a confirmation page)
            call("type_text", {"element_id": "search_box", "text": f"{spec.color} {spec.category}"}),
            call("click", {"element_id": "search_btn"}),
            call("click", {"element_id": f"view_{target.id}"}),
            call("click", {"element_id": "add_to_cart"}),
        ]

    def checkout():
        s = [call("click", {"element_id": "nav_cart"}), call("click", {"element_id": "checkout"})]
        if code:  # promo codes live on the checkout page now
            s.append(call("type_text", {"element_id": "coupon_box", "text": code}))
            s.append(call("click", {"element_id": "apply_coupon"}))
        s += [
            call("type_text", {"element_id": "ship_name", "text": task.ship_name}),
            call("type_text", {"element_id": "ship_address", "text": task.ship_address}),
            call("click", {"element_id": "place_order"}),
        ]
        return s

    pairs = list(zip(task.items, correct_products(task)))
    if task.coupon_mode == "best":
        for spec, target in pairs:  # one checkout per item
            steps += add(spec, target) + checkout()
    else:
        for spec, target in pairs:
            steps += add(spec, target)
        steps += checkout()
    steps.append(end_turn())
    return steps
