"""repository.embedding HTTP バックエンドの invoke 契約テスト."""

from __future__ import annotations

from typing import Any

import pytest

from src.config import get_settings
from src.repository.embedding.client import HTTPEmbeddingBackend
from src.repository.embedding.core import EmbeddingBackend, EmbeddingService


class _DummyBackend(EmbeddingBackend):
    def __init__(self) -> None:
        self.checked = False

    @property
    def service(self) -> EmbeddingService:
        return EmbeddingService.HTTP

    @property
    def model(self) -> str:
        return "dummy"

    @property
    def dimension(self) -> int:
        return 2

    def check_server_available(self) -> None:
        self.checked = True

    def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
        return [0.1, 0.2]

    def invoke_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
    ) -> list[list[float]]:
        return [[0.1, 0.2] for _ in texts]


class _DummyResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError("http error")

    def json(self) -> dict[str, Any]:
        return self._payload


class _DummyClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def __enter__(self) -> "_DummyClient":
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        return None

    def get(self, url: str) -> _DummyResponse:
        self.calls.append(("GET", url, None))
        return _DummyResponse(200, {"status": "healthy"})

    def post(self, url: str, json: dict[str, Any]) -> _DummyResponse:
        self.calls.append(("POST", url, json))
        if url.endswith("/embed/batch"):
            return _DummyResponse(200, {"embeddings": [[0.1, 0.2], [0.3, 0.4]]})
        return _DummyResponse(200, {"embedding": [0.1, 0.2]})


def test_http_backend_invoke_and_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    """invoke/invoke_batch が期待するHTTPエンドポイントとペイロードを呼び出すことを検証する.

    単一テキストの埋め込みは /embed エンドポイントに POST され、
    バッチ処理は /embed/batch エンドポイントに POST されます。
    それぞれのリクエストボディに正しいフィールドが含まれることを確認します。
    """
    dummy = _DummyClient()

    def _client_factory(*args: object, **kwargs: object) -> _DummyClient:
        return dummy

    monkeypatch.setattr("src.repository.embedding.client.httpx.Client", _client_factory)

    backend = HTTPEmbeddingBackend(server_url="http://localhost:8100")

    single = backend.invoke("hello", is_query=True)
    batch = backend.invoke_batch(["a", "b"], is_query=False)

    assert single == [0.1, 0.2]
    assert batch == [[0.1, 0.2], [0.3, 0.4]]

    assert dummy.calls[0] == (
        "POST",
        "http://localhost:8100/embed",
        {"text": "hello", "is_query": True},
    )
    assert dummy.calls[1] == (
        "POST",
        "http://localhost:8100/embed/batch",
        {"texts": ["a", "b"], "is_query": False},
    )


def test_http_backend_healthcheck_raises_when_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """check_server_available がHTTP非200レスポンスで ConnectionError を発生させることを検証する.

    サーバーが利用不可の場合に早期に失敗させることで、
    埋め込み処理中の不明瞭なエラーを防ぎます。
    """

    class _FailingClient(_DummyClient):
        def get(self, url: str) -> _DummyResponse:
            return _DummyResponse(503, {"status": "down"})

    def _client_factory(*args: object, **kwargs: object) -> _FailingClient:
        return _FailingClient()

    monkeypatch.setattr("src.repository.embedding.client.httpx.Client", _client_factory)

    backend = HTTPEmbeddingBackend(server_url="http://localhost:8100")
    with pytest.raises(ConnectionError):
        backend.check_server_available()


def test_embedding_client_exposes_public_healthcheck(monkeypatch: pytest.MonkeyPatch) -> None:
    """EmbeddingClient がバックエンドのヘルスチェックを公開APIとして提供することを検証する.

    EmbeddingClient の check_server_available() を呼ぶと、
    内部バックエンドの同名メソッドに委譲されることを確認します。
    """
    from src.repository.embedding.client import EmbeddingClient

    # 前のテストからのリークを避けるため、シングルトンをリセットする
    monkeypatch.setattr(EmbeddingClient, "_instance", None)

    client = EmbeddingClient()
    dummy_backend = _DummyBackend()
    monkeypatch.setattr(client, "_backend", dummy_backend)

    client.check_server_available()

    assert dummy_backend.checked is True


def test_embedding_client_uses_env_default_cache_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """EmbeddingClient のキャッシュサイズが .env の既定値を使うことを検証する."""
    from src.repository.embedding.client import EmbeddingClient

    monkeypatch.setenv("EMBEDDING_CACHE_SIZE", "7")
    monkeypatch.setattr(EmbeddingClient, "_instance", None)

    client = EmbeddingClient(settings=get_settings().embedding)

    assert client._cache_size == 7
