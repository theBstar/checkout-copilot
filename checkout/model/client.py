"""Thin wrapper around the Anthropic SDK.

The model is held constant (Haiku) and temperature pinned to 0 — the *only* thing
that changes between chapters is the harness, never the model. The client also
tallies token usage and streams every request/response into the transcript.

A duck-typed client (same `.create(...)` signature) can be swapped in for tests,
so we can exercise the agent loops without spending tokens.
"""

from __future__ import annotations

import time
from typing import Any

from .. import config
from .transcript import Transcript


class ModelClient:
    def __init__(
        self,
        model: str = config.WEAK_MODEL,
        temperature: float = config.TEMPERATURE,
        max_tokens: int = config.MAX_TOKENS,
        transcript: Transcript | None = None,
        max_retries: int = 4,
    ):
        # imported lazily so unit tests (and FakeClient users) need no anthropic install
        import anthropic

        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.transcript = transcript or Transcript.disabled()
        self.max_retries = max_retries
        self._anthropic = anthropic
        self._client = anthropic.Anthropic()
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def create(
        self,
        *,
        system: str,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> Any:
        kwargs: dict[str, Any] = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system,
            messages=messages,
        )
        if tools:
            kwargs["tools"] = tools

        self.transcript.log("request", system=system, messages=messages, tools=tools)

        resp = self._with_retries(kwargs)

        self.calls += 1
        self.input_tokens += resp.usage.input_tokens
        self.output_tokens += resp.usage.output_tokens
        self.transcript.log(
            "response",
            stop_reason=resp.stop_reason,
            content=[b.model_dump() for b in resp.content],
            usage={"in": resp.usage.input_tokens, "out": resp.usage.output_tokens},
        )
        return resp

    def _with_retries(self, kwargs: dict) -> Any:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return self._client.messages.create(**kwargs)
            except (
                self._anthropic.RateLimitError,
                self._anthropic.APIConnectionError,
                self._anthropic.InternalServerError,
            ) as exc:
                last_exc = exc
                sleep = 2**attempt
                self.transcript.log("retry", attempt=attempt, error=str(exc), sleep=sleep)
                time.sleep(sleep)
        assert last_exc is not None
        raise last_exc

    @property
    def usage(self) -> dict:
        return {
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }
