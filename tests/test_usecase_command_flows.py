"""Tests for command-level usecase flows and error branches."""

from __future__ import annotations

from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
import typer
from rich.console import Console

from src.orchestration import usecase


def test_execute_load_delegates_to_loader(monkeypatch, tmp_path: Path) -> None:
    events: list[tuple[str, object]] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append(("verify", True))

        def __enter__(self) -> "_FakeConnection":
            return self

        def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
            return None

    class _FakeLoader:
        def __init__(self, connection: object, console: object) -> None:
            events.append(("loader_init", connection))

        def load_file(self, file_path: Path, clear_first: bool = False, with_embeddings: bool = False) -> None:
            events.append(("load_file", (Path(file_path), clear_first, with_embeddings)))

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr("src.repository.graph_ingestion.GraphLoader", _FakeLoader)

    target = tmp_path / "sample.md"
    target.write_text("x", encoding="utf-8")

    usecase.execute_load(target, clear=True, embed=True, console=Console(file=StringIO(), force_terminal=False))

    assert ("verify", True) in events
    assert any(e[0] == "loader_init" for e in events)
    assert ("load_file", (target, True, True)) in events


def test_execute_load_raises_exit_on_error(monkeypatch, tmp_path: Path) -> None:
    class _FailConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            raise RuntimeError("boom")

        def __enter__(self) -> "_FailConnection":
            return self

        def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
            return None

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FailConnection)

    target = tmp_path / "sample.md"
    target.write_text("x", encoding="utf-8")

    with pytest.raises(typer.Exit) as exc:
        usecase.execute_load(target, console=Console(file=StringIO(), force_terminal=False))

    assert exc.value.exit_code == 1


def test_execute_clear_cancelled_by_confirmation(monkeypatch) -> None:
    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase.typer, "confirm", lambda _msg: False)

    with pytest.raises(typer.Exit) as exc:
        usecase.execute_clear(console=Console(file=StringIO(), force_terminal=False))

    assert exc.value.exit_code == 0


def test_execute_clear_success(monkeypatch) -> None:
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify")

        def clear_database(self) -> None:
            events.append("clear")

        def __enter__(self) -> "_FakeConnection":
            events.append("enter")
            return self

        def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
            events.append("exit")

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr(usecase.typer, "confirm", lambda _msg: True)

    usecase.execute_clear(console=Console(file=StringIO(), force_terminal=False))

    assert events == ["enter", "verify", "clear", "exit"]


def test_execute_embed_delegates_to_loader(monkeypatch) -> None:
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify")

        def __enter__(self) -> "_FakeConnection":
            return self

        def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
            return None

    class _FakeLoader:
        def __init__(self, connection: object, console: object) -> None:
            self.connection = connection

        def generate_embeddings(self) -> None:
            events.append("generate")

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr("src.repository.graph_ingestion.GraphLoader", _FakeLoader)

    usecase.execute_embed(console=Console(file=StringIO(), force_terminal=False))

    assert events == ["verify", "generate"]


def test_execute_index_requires_create_or_drop(monkeypatch) -> None:
    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(neo4j=SimpleNamespace()))

    with pytest.raises(typer.Exit) as exc:
        usecase.execute_index(console=Console(file=StringIO(), force_terminal=False))

    assert exc.value.exit_code == 1


def test_execute_repl_rejects_invalid_mode(monkeypatch) -> None:
    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace())

    with pytest.raises(typer.Exit) as exc:
        usecase.execute_repl(mode="invalid", console=Console(file=StringIO(), force_terminal=False))

    assert exc.value.exit_code == 1


def test_execute_repl_exits_when_connection_fails(monkeypatch) -> None:
    class _FailConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            raise RuntimeError("db down")

    monkeypatch.setattr(
        usecase,
        "get_settings",
        lambda: SimpleNamespace(
            neo4j=SimpleNamespace(uri="bolt://x"),
            llm=SimpleNamespace(),
            embedding=SimpleNamespace(),
        ),
    )
    monkeypatch.setattr(usecase, "Neo4jConnection", _FailConnection)

    with pytest.raises(typer.Exit) as exc:
        usecase.execute_repl(mode="vector", console=Console(file=StringIO(), force_terminal=False))

    assert exc.value.exit_code == 1


def test_execute_repl_handles_unknown_and_usage_commands(monkeypatch) -> None:
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify")

        def clear_database(self) -> None:
            events.append("clear")

        def close(self) -> None:
            events.append("close")

    class _FakeRepository:
        def __init__(self, connection: object) -> None:
            self.connection = connection

        def count_objects_with_embedding(self) -> int:
            return 1

    class _FakeEmbeddingClient:
        def check_server_available(self) -> None:
            events.append("embedding_ok")

    class _FakeLLMClient:
        def __init__(self, settings: object) -> None:
            self.settings = settings

    class _FakeRetriever:
        def __init__(self, connection: object, enable_vector_search: bool, llm_client: object | None) -> None:
            self.connection = connection

    class _FakeAnswerGenerator:
        def __init__(self, llm_client: object | None) -> None:
            self.llm_client = llm_client

    class _FakeLoader:
        def __init__(self, connection: object, console: object) -> None:
            self.connection = connection

        def load_file(self, args: str) -> None:
            events.append(f"load:{args}")

    inputs = iter(["/load", "/unknown", "/exit"])

    def _on_help(_console: Console, mode: str) -> None:
        events.append(f"help:{mode}")

    monkeypatch.setattr(
        usecase,
        "get_settings",
        lambda: SimpleNamespace(
            neo4j=SimpleNamespace(uri="bolt://x"),
            llm=SimpleNamespace(),
            embedding=SimpleNamespace(),
        ),
    )
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr("src.repository.graph_database.repository.GraphDBRepository", _FakeRepository)
    monkeypatch.setattr("src.repository.embedding.client.EmbeddingClient", _FakeEmbeddingClient)
    monkeypatch.setattr("src.repository.llm.client.LLMClient", _FakeLLMClient)
    monkeypatch.setattr("src.orchestration.retriever.GraphRetriever", _FakeRetriever)
    monkeypatch.setattr("src.orchestration.answer_generator.AnswerGenerator", _FakeAnswerGenerator)
    monkeypatch.setattr("src.repository.graph_ingestion.GraphLoader", _FakeLoader)

    class _FakeIMEAwarePrompt:
        def __init__(self, console):
            self.console = console
        def ask(self, prompt_text):
            return next(inputs)

    monkeypatch.setattr(usecase, "IMEAwarePrompt", _FakeIMEAwarePrompt)

    usecase.execute_repl(
        mode="vector",
        verbose=False,
        debug=False,
        console=Console(file=StringIO(), force_terminal=False),
        on_help=_on_help,
    )

    assert "verify" in events
    assert "embedding_ok" in events
    assert "help:vector" in events
    assert "close" in events
