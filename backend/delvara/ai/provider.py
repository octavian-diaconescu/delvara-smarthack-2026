"""LLM provider interface (owner: explain).

Configured only through ``DELVARA_LLM_*`` env vars. With no key the app uses
``NullProvider`` and every explanation comes from the templates.
Contract stub: ``get_provider`` always returns ``NullProvider``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str = "none"
    enabled: bool = False

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Return the model's reply. Never send hostnames or MACs."""


class NullProvider(LLMProvider):
    name = "none"
    enabled = False

    def complete(self, system: str, user: str) -> str:
        raise RuntimeError("LLM disabled (DELVARA_LLM_PROVIDER=none or no key)")


def get_provider() -> LLMProvider:
    return NullProvider()
