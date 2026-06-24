"""A scripted, duck-typed stand-in for ModelClient — lets us exercise the agent
loops deterministically with zero API calls."""

from __future__ import annotations


class FakeBlock:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def model_dump(self):
        return dict(self.__dict__)


def text_block(t: str) -> FakeBlock:
    return FakeBlock(type="text", text=t)


def tool_block(block_id: str, name: str, tool_input: dict) -> FakeBlock:
    return FakeBlock(type="tool_use", id=block_id, name=name, input=tool_input)


class _Usage:
    input_tokens = 1
    output_tokens = 1


class FakeResp:
    def __init__(self, content, stop_reason):
        self.content = content
        self.stop_reason = stop_reason
        self.usage = _Usage()


class FakeClient:
    """Returns pre-scripted responses, one per create() call."""

    def __init__(self, script: list[FakeResp]):
        self._script = list(script)
        self.calls = 0

    def create(self, *, system, messages, tools=None):
        self.calls += 1
        if not self._script:
            # nothing left to say -> end the turn
            return FakeResp([text_block("done")], "end_turn")
        return self._script.pop(0)

    @property
    def usage(self) -> dict:
        return {"calls": self.calls, "input_tokens": 0, "output_tokens": 0}


def tool_turn(name: str, tool_input: dict, block_id: str = "t") -> FakeResp:
    return FakeResp([tool_block(block_id, name, tool_input)], "tool_use")


def end_turn(text: str = "All done!") -> FakeResp:
    return FakeResp([text_block(text)], "end_turn")


def optimal_tool_script(task) -> list[FakeResp]:
    """A perfect sequence of tool calls that buys the correct product."""
    from checkout.eval.grader import correct_product

    target = correct_product(task)
    valid_codes = {c.code for c in task.coupons}

    steps = [
        tool_turn("click", {"element_id": f"view_{target.id}"}),
        tool_turn("click", {"element_id": "add_to_cart"}),
        tool_turn("click", {"element_id": "nav_cart"}),
    ]
    if task.coupon_code in valid_codes:
        steps.append(tool_turn("type_text", {"element_id": "coupon_box", "text": task.coupon_code}))
        steps.append(tool_turn("click", {"element_id": "apply_coupon"}))
    steps += [
        tool_turn("click", {"element_id": "checkout"}),
        tool_turn("type_text", {"element_id": "ship_name", "text": task.ship_name}),
        tool_turn("type_text", {"element_id": "ship_address", "text": task.ship_address}),
        tool_turn("click", {"element_id": "place_order"}),
        end_turn(),
    ]
    return steps
