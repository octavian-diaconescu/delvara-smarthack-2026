"""Plan 02 X6: provider selection and the OpenAI-compatible client."""

from __future__ import annotations

import json

import httpx
import pytest

from delvara.ai.provider import (
    LLMError,
    NullProvider,
    OpenAICompatibleProvider,
    get_provider,
)

FULL_ENV = {
    "DELVARA_LLM_PROVIDER": "openai_compatible",
    "DELVARA_LLM_BASE_URL": "https://llm.example/v1/",
    "DELVARA_LLM_MODEL": "test-model",
    "DELVARA_LLM_API_KEY": "test-key",
    "DELVARA_LLM_TIMEOUT_S": "3",
}


@pytest.mark.parametrize(
    "missing",
    ["DELVARA_LLM_BASE_URL", "DELVARA_LLM_MODEL", "DELVARA_LLM_API_KEY"],
)
def test_anything_missing_gives_null_provider(missing):
    env = {**FULL_ENV, missing: ""}
    assert isinstance(get_provider(env), NullProvider)


def test_provider_none_gives_null_provider():
    assert isinstance(get_provider({**FULL_ENV, "DELVARA_LLM_PROVIDER": "none"}), NullProvider)
    assert isinstance(get_provider({}), NullProvider)


def test_full_env_gives_openai_compatible():
    provider = get_provider(FULL_ENV)
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.enabled
    assert provider.url == "https://llm.example/v1/chat/completions"
    assert "test-key" not in repr(provider)


def test_null_provider_raises():
    with pytest.raises(LLMError):
        NullProvider().complete("s", "u")


def _provider(handler) -> OpenAICompatibleProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenAICompatibleProvider("https://llm.example/v1", "test-key", "m", 3, client)


def test_request_shape_and_reply():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": " hi "}}]})

    assert _provider(handler).complete("sys", "usr", max_tokens=50) == "hi"
    assert seen["url"] == "https://llm.example/v1/chat/completions"
    assert seen["auth"] == "Bearer test-key"
    assert seen["body"]["model"] == "m"
    assert seen["body"]["temperature"] == 0
    assert seen["body"]["max_tokens"] == 50
    assert seen["body"]["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "usr"},
    ]


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow", request=r)),
        lambda r: httpx.Response(500, json={}),
        lambda r: httpx.Response(200, json={"choices": []}),
        lambda r: httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
        lambda r: httpx.Response(200, text="not json"),
    ],
    ids=["timeout", "http-500", "no-choices", "empty", "not-json"],
)
def test_failures_raise_llm_error(handler):
    with pytest.raises(LLMError):
        _provider(handler).complete("s", "u")
