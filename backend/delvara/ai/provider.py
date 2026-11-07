"""LLM provider interface (owner: explain).

Configured only through ``DELVARA_LLM_*`` env vars. With no key the app uses
``NullProvider`` and every explanation comes from the templates.

    DELVARA_LLM_PROVIDER   none | openai_compatible
    DELVARA_LLM_BASE_URL   e.g. https://generativelanguage.googleapis.com/v1beta/openai
    DELVARA_LLM_MODEL      the model id
    DELVARA_LLM_API_KEY    never committed (.env is git-ignored)
    DELVARA_LLM_TIMEOUT_S  seconds per call (default 8)

What callers may send: no hostnames, no MAC addresses, no IP addresses, no raw banner
text (NFR-02; the pair's privacy decision). The provider itself only moves strings.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Mapping

import httpx

DEFAULT_TIMEOUT_S = 8.0
DEFAULT_MAX_TOKENS = 1024


class LLMError(RuntimeError):
    """Any provider failure (network, timeout, HTTP error, unexpected reply)."""


class LLMProvider(ABC):
    name: str = "none"
    enabled: bool = False

    @abstractmethod
    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = 0.0,
    ) -> str:
        """Return the model's reply. Never send hostnames, MACs or IPs."""


class NullProvider(LLMProvider):
    name = "none"
    enabled = False

    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = 0.0,
    ) -> str:
        raise LLMError("LLM disabled (DELVARA_LLM_PROVIDER=none or no key)")


class OpenAICompatibleProvider(LLMProvider):
    """``POST {base_url}/chat/completions`` with a bearer key (OpenAI, Gemini, others)."""

    name = "openai_compatible"
    enabled = True

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        client: httpx.Client | None = None,
    ) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self._api_key = api_key
        self._timeout = timeout_s
        self._client = client

    def __repr__(self) -> str:  # never show the key
        return f"OpenAICompatibleProvider(url={self.url!r}, model={self.model!r})"

    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = 0.0,
    ) -> str:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        try:
            if self._client is not None:
                response = self._client.post(
                    self.url, json=body, headers=headers, timeout=self._timeout
                )
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(self.url, json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException as exc:
            raise LLMError(f"LLM timeout after {self._timeout}s") from exc
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"LLM HTTP {exc.response.status_code}") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMError(f"LLM call failed: {type(exc).__name__}") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("LLM reply has no message content") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMError("LLM reply is empty")
        return content.strip()


def get_provider(env: Mapping[str, str] | None = None) -> LLMProvider:
    """The configured provider, or ``NullProvider`` when anything is missing."""
    env = os.environ if env is None else env
    kind = env.get("DELVARA_LLM_PROVIDER", "none").strip().lower().replace("-", "_")
    base_url = env.get("DELVARA_LLM_BASE_URL", "").strip()
    model = env.get("DELVARA_LLM_MODEL", "").strip()
    key = env.get("DELVARA_LLM_API_KEY", "").strip()
    if kind != "openai_compatible" or not (base_url and model and key):
        return NullProvider()
    try:
        timeout = float(env.get("DELVARA_LLM_TIMEOUT_S") or DEFAULT_TIMEOUT_S)
    except ValueError:
        timeout = DEFAULT_TIMEOUT_S
    return OpenAICompatibleProvider(base_url, key, model, timeout_s=timeout)
