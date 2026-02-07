"""Embedding バックエンドのリポジトリ契約."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum


class EmbeddingService(str, Enum):
    """サポートされている Embedding サービスの種類."""

    HTTP = "http"


class EmbeddingBackend(ABC):
    """バックエンド非依存の Embedding クライアント契約."""

    @property
    @abstractmethod
    def service(self) -> EmbeddingService:
        """解決済みの Embedding サービスターゲット."""

    @property
    @abstractmethod
    def model(self) -> str:
        """設定済みの Embedding モデル名."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Embedding ベクトルの次元数."""

    @abstractmethod
    def check_server_available(self) -> None:
        """バックエンドのエンドポイントが利用不可の場合に例外を送出する."""

    @abstractmethod
    def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
        """単一テキストの Embedding を生成する."""

    @abstractmethod
    def invoke_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
    ) -> list[list[float]]:
        """複数テキストの Embedding を一括生成する."""
