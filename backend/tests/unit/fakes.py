"""A fake LLM provider for tests: records every prompt, replies with a fixed text."""

from __future__ import annotations

from collections.abc import Callable

from delvara.ai.provider import LLMError, LLMProvider


class FakeProvider(LLMProvider):
    name = "fake"
    enabled = True

    def __init__(self, reply: str | Callable[[str, str], str] | Exception = "") -> None:
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system, user, *, max_tokens=1024, temperature=0.0) -> str:
        self.calls.append((system, user))
        if isinstance(self.reply, Exception):
            raise self.reply
        if callable(self.reply):
            return self.reply(system, user)
        return self.reply


def timeout_provider() -> FakeProvider:
    return FakeProvider(LLMError("LLM timeout after 8s"))
