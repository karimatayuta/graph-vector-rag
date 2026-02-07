"""統合LLMクライアント経由のライブLLMエンドポイント疎通テスト."""

from __future__ import annotations

import os

import pytest

from src.config import get_settings
from src.repository.llm.client import LLMClient


@pytest.mark.external
def test_LLM疎通確認_実接続() -> None:
    """現在の .env 設定を使って実際のLLMエンドポイントにリクエストを送る.

    実行方法:
        uv run --extra dev python -m pytest tests/test_llm_connectivity.py -q -s

    任意の環境変数:
        LLM_CONNECTIVITY_PROMPT="Reply with 'ok'"
    """
    settings = get_settings().llm
    client = LLMClient(settings)

    if client.service in ("openrouter", "openai"):
        assert settings.api_key.strip(), (
            f"LLM_API_KEY is empty for service '{client.service}'. "
            "Set a valid API key in .env."
        )

    prompt = os.getenv(
        "LLM_CONNECTIVITY_PROMPT",
        "Reply in one short sentence that includes the word 'connected'.",
    )

    response = client.invoke(
        prompt=prompt,
        temperature=0.0,
        max_tokens=64,
    )
    assert isinstance(response, str)
    assert response.strip(), "LLM response was empty"

    print(f"service={client.service}")
    print(f"api_base={settings.api_base}")
    print(f"model={settings.model}")
    print(f"response={response.strip()[:200]}")
