"""パッケージリファクタリング後の簡略化モジュール名テスト."""

from __future__ import annotations

import importlib

import pytest


MODULE_SYMBOLS: list[tuple[str, tuple[str, ...]]] = [
    ("src.models.nodes.primary", ("Slide", "Group", "Object")),
    ("src.models.nodes.content", ("Fact", "Definition", "Action")),
    ("src.models.nodes.analysis", ("Comparison", "Insight")),
    ("src.models.nodes.data", ("GraphData",)),
    ("src.repository.llm.contracts", ("LLMService", "LLMBackend")),
    ("src.repository.llm.routing", ("normalize_service",)),
    ("src.repository.llm.specialized", ("SpecializedInvokes",)),
    ("src.repository.graph_database.repository", ("GraphDBRepository",)),
    ("src.repository.graph_database.contracts", ("NodeSelector", "EdgeSelector")),
    ("src.repository.graph_database.nodes", ("NodeOperations",)),
    ("src.repository.graph_database.edges", ("EdgeOperations",)),
    ("src.repository.graph_database.queries", ("QueryOperations",)),
    ("src.repository.graph_database.schema", ("SchemaOperations",)),
    ("src.repository.graph_database.vectors", ("VectorOperations",)),
    ("src.orchestration.retriever.basic", ("BasicSearchOperations",)),
    ("src.orchestration.retriever.vector", ("VectorSearchOperations",)),
    ("src.orchestration.retriever.context", ("ContextExpansionOperations",)),
    ("src.orchestration.retriever.adaptive", ("AdaptiveSearchOperations",)),
    ("src.orchestration.retriever.cache", ("QueryCacheMixin",)),
]


@pytest.mark.parametrize(("module_name", "symbols"), MODULE_SYMBOLS)
def test_simplified_module_name_exports(module_name: str, symbols: tuple[str, ...]) -> None:
    """リファクタリング後のモジュールがインポート可能で、期待される API シンボルを公開していること."""
    module = importlib.import_module(module_name)
    for symbol in symbols:
        assert hasattr(module, symbol), f"{module_name} must export {symbol}"
