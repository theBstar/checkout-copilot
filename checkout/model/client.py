"""Thin wrapper around the OpenAI SDK (called directly, api.openai.com).

`create(system, messages, tools)` keeps a uniform signature so every harness chapter
calls the model the same way. Messages and tools are in OpenAI chat-completions format:
- messages: a list of {role: user|assistant|tool, ...} dicts (system is prepended here),
- tools: OpenAI function schemas, or None (v0 sends no tools — that's the whole point).

A duck-typed client (same `.create(...)` signature) is swapped in for tests, so the
agent loops run without spending tokens.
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
        # imported lazily so unit tests (and FakeClient users) need no openai install
        import openai

        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.transcript = transcript or Transcript.disabled()
        self.max_retries = max_retries
        self._openai = openai
        self._client = openai.OpenAI()  # reads OPENAI_API_KEY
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
        full_messages = [{"role": "system", "content": system}, *messages]
        kwargs: dict[str, Any] = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=full_messages,
        )
        if tools:
            kwargs["tools"] = tools

        self.transcript.log("request", system=system, messages=messages, tools=tools)

        resp = self._with_retries(kwargs)

        self.calls += 1
        usage = resp.usage
        self.input_tokens += getattr(usage, "prompt_tokens", 0) or 0
        self.output_tokens += getattr(usage, "completion_tokens", 0) or 0
        self.transcript.log(
            "response",
            finish_reason=resp.choices[0].finish_reason,
            message=resp.choices[0].message.model_dump(),
            usage={"in": self.input_tokens, "out": self.output_tokens},
        )
        return resp

    def _with_retries(self, kwargs: dict) -> Any:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return self._client.chat.completions.create(**kwargs)
            except (
                self._openai.RateLimitError,
                self._openai.APIConnectionError,
                self._openai.InternalServerError,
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
