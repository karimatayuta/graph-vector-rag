"""LLMClient invoke 委譲のテスト."""

from __future__ import annotations

import pytest

from src.config import LLMSettings, get_settings
from src.repository.llm.client import LLMClient


def test_llm_client_invoke_delegates_to_backend() -> None:
    """LLMClient.invoke が prompt/messages を backend.invoke に委譲することを検証する.

    LLMClient はバックエンド実装の薄いラッパーです。このテストでは、
    prompt と system_prompt が正しいメッセージ形式に変換され、
    temperature や max_tokens などのパラメータがそのままバックエンドに渡されることを確認します。
    """
    client = LLMClient(
        LLMSettings(
            LLM_SERVICE="openai",
            LLM_API_BASE="https://api.openai.com/v1",
            LLM_API_KEY="k",
            LLM_MODEL="gpt-4o-mini",
        )
    )

    captured: dict[str, object] = {}

    def _fake_invoke(
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs: object,
    ) -> str:
        captured["messages"] = messages
        captured["temperature"] = temperature
        captured["max_tokens"] = max_tokens
        captured["kwargs"] = kwargs
        return "ok"

    client._backend.invoke = _fake_invoke  # type: ignore[method-assign]

    response = client.invoke(
        prompt="hello",
        system_prompt="sys",
        temperature=0.2,
        max_tokens=32,
        top_p=0.9,
    )

    assert response == "ok"
    assert captured["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hello"},
    ]
    assert captured["temperature"] == 0.2
    assert captured["max_tokens"] == 32
    assert captured["kwargs"] == {"top_p": 0.9}


def test_llm_client_invoke_uses_env_defaults_when_temperature_and_tokens_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """invoke の温度と最大トークンが .env 由来のデフォルト値を使うことを検証する."""
    monkeypatch.setenv("LLM_SERVICE", "openai")
    monkeypatch.setenv("LLM_API_BASE", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("LLM_DEFAULT_TEMPERATURE", "0.15")
    monkeypatch.setenv("LLM_DEFAULT_MAX_TOKENS", "333")

    client = LLMClient(get_settings().llm)
    captured: dict[str, object] = {}

    def _fake_invoke(
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs: object,
    ) -> str:
        captured["messages"] = messages
        captured["temperature"] = temperature
        captured["max_tokens"] = max_tokens
        captured["kwargs"] = kwargs
        return "ok"

    client._backend.invoke = _fake_invoke  # type: ignore[method-assign]

    response = client.invoke(prompt="hello")

    assert response == "ok"
    assert captured["messages"] == [{"role": "user", "content": "hello"}]
    assert captured["temperature"] == 0.15
    assert captured["max_tokens"] == 333
    assert captured["kwargs"] == {}
