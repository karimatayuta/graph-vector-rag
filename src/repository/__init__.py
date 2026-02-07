"""リポジトリ層のインターフェース."""

__all__ = [
    "EmbeddingBackend",
    "EmbeddingClient",
    "EmbeddingService",
    "GraphDBRepository",
    "GraphRepository",
    "Neo4jConnection",
    "CompletionParams",
    "LLMBackend",
    "LLMService",
    "LiteLLMBackend",
    "LLMClient",
]


def __getattr__(name: str):
    """起動時の重いインポートを回避するためリポジトリモジュールを遅延エクスポートする."""
    if name in ("EmbeddingBackend", "EmbeddingClient", "EmbeddingService"):
        from . import embedding

        return getattr(embedding, name)
    if name in ("GraphDBRepository", "GraphRepository", "Neo4jConnection"):
        from . import graph_database

        return getattr(graph_database, name)
    if name in ("CompletionParams", "LLMBackend", "LLMService", "LiteLLMBackend", "LLMClient"):
        from . import llm

        return getattr(llm, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
