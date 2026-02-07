"""REPL モードにおける LLM デフォルト動作のテスト."""

from __future__ import annotations

from io import StringIO
from types import SimpleNamespace

from rich.console import Console
from typer.testing import CliRunner

from src import cli
from src.orchestration import usecase
from src.orchestration.path_tracer import SearchPath


def test_repl_command_rejects_removed_llm_option() -> None:
    """CLI は repl コマンドで --llm オプションを受け付けないこと."""
    runner = CliRunner()
    result = runner.invoke(cli.app, ["repl", "--llm"])

    assert result.exit_code != 0
    assert "No such option: --llm" in result.output


def test_execute_repl_invokes_llm_in_vector_mode_by_default(monkeypatch) -> None:
    """vector モードでは明示的なフラグなしで LLM 回答生成が呼ばれるべき."""
    events: list[str] = []

    class _FakeConnection:
        def __init__(self, settings: object) -> None:
            self.settings = settings

        def verify_connectivity(self) -> None:
            events.append("verify_connectivity")

        def close(self) -> None:
            events.append("close")

        def clear_database(self) -> None:
            events.append("clear_database")

    class _FakeRepository:
        def __init__(self, connection: object) -> None:
            self.connection = connection

        def count_objects_with_embedding(self) -> int:
            return 1

    class _FakeEmbeddingClient:
        def check_server_available(self) -> None:
            events.append("embedding_server_ok")

    class _FakeLLMClient:
        def __init__(self, settings: object) -> None:
            self.settings = settings
            events.append("llm_init")

        def invoke_answer(
            self,
            question: str,
            query_results: list[dict[str, object]],
            search_path: str,
        ) -> str:
            events.append("llm_invoke_answer")
            return "LLM answer"

        def invoke_adaptive_answer(
            self,
            question: str,
            vector_results: list[dict[str, object]],
            comprehensive_context: list[dict[str, object]],
        ) -> str:
            events.append("llm_invoke_adaptive_answer")
            return "LLM adaptive answer"

    class _FakeRetriever:
        def __init__(
            self,
            connection: object,
            enable_vector_search: bool,
            llm_client: object | None,
        ) -> None:
            self.connection = connection
            self.enable_vector_search = enable_vector_search
            self.llm_client = llm_client

        def vector_search(self, query_text: str) -> tuple[list[dict[str, object]], SearchPath]:
            return (
                [
                    {
                        "node": {"id": "obj-1", "text": "Sample", "role": "main"},
                        "score": 0.91,
                    }
                ],
                SearchPath(),
            )

        def vector_search_with_context(self, query_text: str) -> tuple[list[dict[str, object]], SearchPath]:
            return (
                [
                    {
                        "query": query_text,
                        "mode": "vector",
                        "vector_results": [
                            {
                                "node": {"id": "obj-1", "text": "Sample", "role": "main"},
                                "score": 0.91,
                            }
                        ],
                        "comprehensive_context": [],
                    }
                ],
                SearchPath(),
            )

        def adaptive_search(
            self,
            query_text: str,
            search_logger: object | None = None,
        ) -> tuple[list[dict[str, object]], SearchPath]:
            return ([{"query": query_text, "vector_results": [], "comprehensive_context": []}], SearchPath())

    class _FakeLoader:
        def __init__(self, connection: object, console: object) -> None:
            self.connection = connection
            self.console = console

    inputs = iter(["テスト質問", "/exit"])

    monkeypatch.setattr(usecase, "get_settings", lambda: SimpleNamespace(
        neo4j=SimpleNamespace(uri="bolt://test:7687"),
        llm=SimpleNamespace(api_base="http://localhost:1234/v1", model="local-model", api_key=""),
        embedding=SimpleNamespace(model_name="dummy-model"),
    ))
    monkeypatch.setattr(usecase, "Neo4jConnection", _FakeConnection)
    monkeypatch.setattr("src.repository.graph_database.repository.GraphDBRepository", _FakeRepository)
    monkeypatch.setattr("src.repository.embedding.client.EmbeddingClient", _FakeEmbeddingClient)
    monkeypatch.setattr("src.repository.llm.client.LLMClient", _FakeLLMClient)
    monkeypatch.setattr("src.orchestration.retriever.GraphRetriever", _FakeRetriever)
    monkeypatch.setattr("src.repository.graph_ingestion.GraphLoader", _FakeLoader)

    class _FakeIMEAwarePrompt:
        def __init__(self, console):
            self.console = console
        def ask(self, prompt_text):
            return next(inputs)

    monkeypatch.setattr(usecase, "IMEAwarePrompt", _FakeIMEAwarePrompt)

    console = Console(file=StringIO(), force_terminal=False)
    usecase.execute_repl(mode="vector", verbose=False, debug=False, console=console)

    assert "llm_init" in events
    assert "llm_invoke_answer" in events
