"""LiteLLM 統合バックエンドルーティングのテスト."""

import pytest

from src.config import LLMSettings, get_settings
from src.repository.llm.client import LLMClient
from src.repository.llm.client import LiteLLMBackend
from src.repository.llm.contracts import LLMService


def test_エルエムスタジオ指定はオープンエーアイ互換ローカルに変換される() -> None:
    """明示的なlmstudioサービスがOpenAI互換のローカルバックエンドにマップされることを確認する。

    LMStudioはOpenAI互換APIを使用するため、LiteLLMが正しいプロバイダを
    使用するようにモデルに'openai/'プレフィックスを付けます。
    """
    settings = LLMSettings(
        LLM_SERVICE="lmstudio",
        LLM_API_BASE="http://192.168.1.10:1234/v1",
        LLM_API_KEY="",
        LLM_MODEL="qwen/qwen3-coder-next",
    )
    backend = LiteLLMBackend(settings)

    params = backend.completion_params()
    assert backend.service == LLMService.LMSTUDIO
    assert params.model == "openai/qwen/qwen3-coder-next"
    assert params.api_base == "http://192.168.1.10:1234/v1"
    assert params.api_key == "not-needed"


def test_オープンエーアイ指定は直接プロバイダ設定になる() -> None:
    """明示的なopenaiサービスがOpenAIスタイルのパラメータを保持することを確認する。

    OpenAIはLiteLLMのデフォルトプロバイダであり、モデルプレフィックスを
    必要とせず、設定をシンプルに保ちます。
    """
    settings = LLMSettings(
        LLM_SERVICE="openai",
        LLM_API_BASE="https://api.openai.com/v1",
        LLM_API_KEY="k",
        LLM_MODEL="gpt-4o-mini",
    )
    backend = LiteLLMBackend(settings)

    params = backend.completion_params()
    assert backend.service == LLMService.OPENAI
    assert params.model == "gpt-4o-mini"
    assert params.api_base == "https://api.openai.com/v1"
    assert params.api_key == "k"


def test_エーピーアイベース接頭辞でエルエムスタジオにルーティングされる() -> None:
    """プレフィックス構文がサービスと一致する際にプレフィックスを削除することを確認する。

    'lmstudio+...'プレフィックスはルーティング規約であり、
    実際のAPIエンドポイントに渡す前に削除されます。
    """
    settings = LLMSettings(
        LLM_SERVICE="lmstudio",
        LLM_API_BASE="lmstudio+http://localhost:1234/v1",
        LLM_API_KEY="k",
        LLM_MODEL="lm_studio/qwen/qwen3-coder-next",
    )
    backend = LiteLLMBackend(settings)

    params = backend.completion_params()
    assert backend.service == LLMService.LMSTUDIO
    assert params.model == "openai/qwen/qwen3-coder-next"
    assert params.api_base == "http://localhost:1234/v1"


def test_オープンルーター指定はオープンルータープロバイダを使う() -> None:
    """OpenRouterサービスがopenrouter/<model>マッピングを使用することを確認する。

    OpenRouterはマルチモデルアクセスのためにAPIアグリゲータを
    経由してルーティングするために'openrouter/'プレフィックスを必要とします。
    """
    settings = LLMSettings(
        LLM_SERVICE="openrouter",
        LLM_API_BASE="https://any-host.example/v1",
        LLM_API_KEY="x",
        LLM_MODEL="anthropic/claude-3.5-sonnet",
    )
    backend = LiteLLMBackend(settings)

    params = backend.completion_params()
    assert backend.service == LLMService.OPENROUTER
    assert params.model == "openrouter/anthropic/claude-3.5-sonnet"
    assert params.api_base is None


def test_サービス指定とエーピーアイベース接頭辞不一致で例外() -> None:
    """サービスとapi_baseプレフィックスが一致しない場合に早期に失敗することを確認する。

    設定の競合を早期に検出することで、リクエストが間違ったプロバイダに
    送られるサイレントなルーティングエラーを防ぎます。
    """
    settings = LLMSettings(
        LLM_SERVICE="lmstudio",
        LLM_API_BASE="openrouter+https://openrouter.ai/api/v1",
        LLM_MODEL="qwen/qwen3-coder-next",
    )
    with pytest.raises(ValueError, match="prefix conflict"):
        LiteLLMBackend(settings)


def test_不正なサービス指定で例外() -> None:
    """不明なサービス名で早期に失敗することを確認する。

    無効なサービス名で迅速に失敗することで、不可解なLiteLLMエラーを防ぎ、
    ユーザーをサポートされているプロバイダへ誘導します。
    """
    settings = LLMSettings(
        LLM_SERVICE="invalid-service",
        LLM_API_BASE="http://localhost:1234/v1",
        LLM_MODEL="any",
    )
    with pytest.raises(ValueError, match="Unsupported LLM service"):
        LiteLLMBackend(settings)


def test_環境変数サービス指定でオープンルーターにルーティング(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLM_SERVICE環境変数がOpenRouterへのルーティングを強制することを確認する。

    環境変数オーバーライドにより、コード変更なしにランタイムで
    プロバイダを切り替えることができ、テストとデプロイに便利です。
    """
    monkeypatch.setenv("LLM_SERVICE", "openrouter")
    monkeypatch.setenv("LLM_API_BASE", "http://localhost:1234/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "anthropic/claude-3.5-sonnet")

    client = LLMClient(get_settings().llm)
    params = client._get_completion_params()

    assert client.service == "openrouter"
    assert params["model"] == "openrouter/anthropic/claude-3.5-sonnet"
    assert params["api_base"] is None


def test_環境変数サービス指定でエルエムスタジオにルーティング(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLM_SERVICE環境変数がLMStudioへのルーティングを強制することを確認する。

    環境変数オーバーライドにより、コード変更なしにランタイムで
    プロバイダを切り替えることができ、テストとデプロイに便利です。
    """
    monkeypatch.setenv("LLM_SERVICE", "lmstudio")
    monkeypatch.setenv("LLM_API_BASE", "http://localhost:1234/v1")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_MODEL", "qwen/qwen3-coder-next")

    client = LLMClient(get_settings().llm)
    params = client._get_completion_params()

    assert client.service == "lmstudio"
    assert params["model"] == "openai/qwen/qwen3-coder-next"
    assert params["api_base"] == "http://localhost:1234/v1"
