"""インデックス管理 usecase の動作テスト."""

from __future__ import annotations

from io import StringIO
from types import SimpleNamespace

from rich.console import Console

from src.orchestration import usecase


def test_execute_index_uses_graph_loader_for_create_and_drop(monkeypatch) -> None:
    """execute_index は create/drop の両操作を GraphLoader に委譲すべき."""
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify_connectivity")

        def __enter__(self) -> "_FakeConnection":
            events.append("__enter__")
            return self

        def __exit__(
            self,
            exc_type: object,
            exc_val: object,
            exc_tb: object,
        ) -> None:
            events.append("__exit__")

    class _FakeRepository:
        def __init__(self, connection: object) -> None:
            self.connection = connection

        def create_vector_index(self, dimension: int = 768) -> None:
            events.append("repo_create")

        def drop_vector_index(self) -> None:
            events.append("repo_drop")

    class _FakeLoader:
        def __init__(self, connection: object, console: object) -> None:
            self.connection = connection
            self.console = console
            events.append("loader_init")

        def create_vector_index(self) -> None:
            events.append("loader_create")

        def drop_vector_index(self) -> None:
            events.append("loader_drop")

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr(
        "src.repository.graph_database.repository.GraphDBRepository",
        _FakeRepository,
    )
    monkeypatch.setattr(
        "src.repository.graph_ingestion.GraphLoader",
        _FakeLoader,
    )

    console = Console(file=StringIO(), force_terminal=False)
    usecase.execute_index(create=True, drop=True, console=console)

    assert "loader_create" in events
    assert "loader_drop" in events
    assert "repo_create" not in events
    assert "repo_drop" not in events
