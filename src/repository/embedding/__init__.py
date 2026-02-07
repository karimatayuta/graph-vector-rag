"""Embedding リポジトリのインターフェースと HTTP クライアント."""

from .core import EmbeddingBackend, EmbeddingService
from .client import EmbeddingClient, HTTPEmbeddingBackend

__all__ = [
    "EmbeddingBackend",
    "EmbeddingService",
    "EmbeddingClient",
    "HTTPEmbeddingBackend",
]
