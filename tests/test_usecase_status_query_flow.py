"""execute_status のクエリ責務境界テスト."""

from __future__ import annotations

from io import StringIO
from types import SimpleNamespace

from rich.console import Console

from src.orchestration import usecase


def test_execute_status_uses_repository_count_methods(monkeypatch) -> None:
    """execute_status は usecase 内の生 Cypher ではなく repository の count API を使うべき."""
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify_connectivity")

        def execute_query(
            self,
            query: str,
            parameters: dict[str, object] | None = None,
            database: str = "neo4j",
        ) -> list[dict[str, object]]:
            events.append("raw_execute_query")
            raise AssertionError("usecase は生クエリを直接実行すべきではありません")

        def __enter__(self) -> "_FakeConnection":
            return self

        def __exit__(
            self,
            exc_type: object,
            exc_val: object,
            exc_tb: object,
        ) -> None:
            return None

    class _FakeRepository:
        def __init__(self, connection: object) -> None:
            self.connection = connection

        def count_nodes_by_primary_label(self) -> list[dict[str, object]]:
            events.append("repo_count_nodes")
            return [{"label": "Object", "count": 3}]

        def count_objects_with_embedding(self) -> int:
            events.append("repo_count_embeddings")
            return 2

        def count_objects_with_text(self) -> int:
            events.append("repo_count_objects_with_text")
            return 3

    class _FakeLLMClient:
        def __init__(self, settings: object) -> None:
            self.settings = settings
            self.service = "lmstudio"

    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr(
        "src.repository.graph_database.repository.GraphDBRepository",
        _FakeRepository,
    )
    monkeypatch.setattr(
        "src.repository.llm.client.LLMClient",
        _FakeLLMClient,
    )
    monkeypatch.setattr(
        usecase,
        "get_settings",
        lambda: SimpleNamespace(
            neo4j=SimpleNamespace(uri="bolt://test:7687", user="neo4j"),
            llm=SimpleNamespace(api_base="http://localhost:1234/v1", model="local-model", api_key=""),
            embedding=SimpleNamespace(model_name="dummy-model"),
        ),
    )

    console = Console(file=StringIO(), force_terminal=False)
    usecase.execute_status(console=console)

    assert "raw_execute_query" not in events
    assert "repo_count_nodes" in events
    assert "repo_count_embeddings" in events
    assert "repo_count_objects_with_text" in events
