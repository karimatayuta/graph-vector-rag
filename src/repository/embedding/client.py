"""Embedding リポジトリのクライアント実装."""

from __future__ import annotations

import hashlib
import logging
from collections import OrderedDict
from typing import ClassVar

import httpx

from ...config import EmbeddingSettings, get_settings
from .core import EmbeddingBackend, EmbeddingService

logger = logging.getLogger(__name__)


class HTTPEmbeddingBackend(EmbeddingBackend):
    """Embedding FastAPI サーバーを呼び出す HTTP バックエンド."""

    def __init__(
        self,
        settings: EmbeddingSettings | None = None,
        server_url: str | None = None,
    ) -> None:
        if settings is None:
            settings = get_settings().embedding
        self._settings = settings
        self._server_url = (
            server_url
            or settings.server_url
        )

    @property
    def service(self) -> EmbeddingService:
        """解決済みの Embedding サービスターゲット."""
        return EmbeddingService.HTTP

    @property
    def model(self) -> str:
        """設定済みの Embedding モデル名."""
        return self._settings.model_name

    @property
    def dimension(self) -> int:
        """Embedding ベクトルの次元数."""
        return int(self._settings.dimension)

    @property
    def server_url(self) -> str:
        """Embedding サーバーのエンドポイント."""
        return self._server_url

    def check_server_available(self) -> None:
        """Embedding サーバーの稼働状態を確認する."""
        try:
            with httpx.Client(timeout=self._settings.healthcheck_timeout_seconds) as client:
                response = client.get(f"{self._server_url}/health")
                if response.status_code == 200:
                    return
        except Exception:
            pass

        raise ConnectionError(
            f"Embedding server is not available at {self._server_url}. "
            "Start the server first:\n"
            "  uv run python -m src.embedding_server"
        )

    def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
        """HTTP API 経由で単一テキストの Embedding を生成する."""
        with httpx.Client(timeout=self._settings.invoke_timeout_seconds) as client:
            response = client.post(
                f"{self._server_url}/embed",
                json={"text": text, "is_query": is_query},
            )
            response.raise_for_status()
            return response.json()["embedding"]

    def invoke_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
    ) -> list[list[float]]:
        """HTTP API 経由で複数テキストの Embedding を一括生成する."""
        with httpx.Client(timeout=self._settings.batch_invoke_timeout_seconds) as client:
            response = client.post(
                f"{self._server_url}/embed/batch",
                json={"texts": texts, "is_query": is_query},
            )
            response.raise_for_status()
            return response.json()["embeddings"]


class EmbeddingClient:
    """リポジトリの invoke 契約に沿った Embedding ファサード."""

    _instance: ClassVar["EmbeddingClient | None"] = None

    MODEL_NAME: ClassVar[str] = "cl-nagoya/ruri-v3-310m"
    DIMENSION: ClassVar[int] = 768

    # キャッシュ設定
    DEFAULT_CACHE_SIZE: ClassVar[int] = 1000

    def __new__(
        cls,
        server_url: str | None = None,
        settings: EmbeddingSettings | None = None,
        cache_size: int | None = None,
    ) -> "EmbeddingClient":
        """軽量な再利用のための Singleton パターン."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(
        self,
        server_url: str | None = None,
        settings: EmbeddingSettings | None = None,
        cache_size: int | None = None,
    ) -> None:
        if getattr(self, "_initialized", False):
            return

        if settings is None:
            settings = get_settings().embedding

        self._backend = HTTPEmbeddingBackend(settings=settings, server_url=server_url)
        self._cache_size = cache_size or settings.cache_size
        self._cache: OrderedDict[str, list[float]] = OrderedDict()
        self._cache_hits = 0
        self._cache_misses = 0
        self._initialized = True

    def _hash_text(self, text: str, is_query: bool = False) -> str:
        """テキストとクエリ種別からキャッシュキーを生成する."""
        prefix = "query:" if is_query else "document:"
        return hashlib.md5(f"{prefix}{text}".encode()).hexdigest()

    def _get_from_cache(self, cache_key: str) -> list[float] | None:
        """キャッシュに Embedding が存在すれば取得する."""
        if cache_key in self._cache:
            # 末尾に移動（最近使用済みとしてマーク）
            self._cache.move_to_end(cache_key)
            self._cache_hits += 1
            logger.debug(f"Cache hit for key: {cache_key[:8]}...")
            return self._cache[cache_key]
        self._cache_misses += 1
        return None

    def _store_in_cache(self, cache_key: str, embedding: list[float]) -> None:
        """LRU 方式で Embedding をキャッシュに格納する."""
        self._cache[cache_key] = embedding
        # 末尾に移動（最近使用済みとしてマーク）
        self._cache.move_to_end(cache_key)
        # 容量超過時は最も古いエントリを削除
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
            logger.debug(f"Cache evicted, size: {len(self._cache)}")

    def clear_cache(self) -> None:
        """キャッシュ済みの Embedding をすべてクリアする."""
        self._cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0
        logger.info("Embedding cache cleared")

    def get_cache_stats(self) -> dict[str, int | float]:
        """キャッシュの統計情報を取得する."""
        total_requests = self._cache_hits + self._cache_misses
        hit_rate = self._cache_hits / total_requests if total_requests > 0 else 0.0
        return {
            "size": len(self._cache),
            "max_size": self._cache_size,
            "hits": self._cache_hits,
            "misses": self._cache_misses,
            "hit_rate": hit_rate,
        }

    @property
    def backend(self) -> EmbeddingBackend:
        """解決済みの Embedding バックエンド."""
        return self._backend

    @property
    def dimension(self) -> int:
        """Embedding ベクトルの次元数."""
        return self._backend.dimension

    @property
    def model_name(self) -> str:
        """設定済みの Embedding モデル名."""
        return self._backend.model

    def check_server_available(self) -> None:
        """Embedding バックエンドの稼働確認を公開する."""
        self._backend.check_server_available()

    def _check_server_available(self) -> None:
        """後方互換のためのヘルスチェックヘルパー."""
        self.check_server_available()

    def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
        """単一テキストの Embedding API を呼び出す."""
        cache_key = self._hash_text(text, is_query)
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            return cached

        embedding = self._backend.invoke(text, is_query=is_query)
        self._store_in_cache(cache_key, embedding)
        return embedding

    def invoke_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
    ) -> list[list[float]]:
        """複数テキストの Embedding API を一括呼び出しする."""
        if not texts:
            return []

        # 各テキストのキャッシュを確認
        cache_keys = [self._hash_text(text, is_query) for text in texts]
        results: list[list[float] | None] = [
            self._get_from_cache(key) for key in cache_keys
        ]

        # キャッシュされていないテキストとそのインデックスを特定
        uncached_indices = [i for i, emb in enumerate(results) if emb is None]
        uncached_texts = [texts[i] for i in uncached_indices]

        # キャッシュされていないテキストのみバッチ呼び出し
        if uncached_texts:
            new_embeddings = self._backend.invoke_batch(uncached_texts, is_query=is_query)
            for idx, embedding in zip(uncached_indices, new_embeddings):
                results[idx] = embedding
                self._store_in_cache(cache_keys[idx], embedding)

        return [emb for emb in results if emb is not None]  # type: ignore

    def embed(self, text: str) -> list[float]:
        """クエリ用の Embedding を生成する."""
        return self.invoke(text, is_query=True)

    def embed_document(self, text: str) -> list[float]:
        """ドキュメント用の Embedding を生成する."""
        return self.invoke(text, is_query=False)

    def embed_batch(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        """複数テキストの Embedding を一括生成する."""
        return self.invoke_batch(texts, is_query=is_query)
