"""内部モジュールが graph_database インポートパスを使用していることの確認テスト."""

from pathlib import Path

import pytest


FILES_THAT_MUST_NOT_USE_GRAPHDB = [
    "src/orchestration/retriever/retriever.py",
    "src/orchestration/retriever/basic.py",
    "src/orchestration/retriever/vector.py",
    "src/orchestration/retriever/context.py",
    "src/orchestration/retriever/adaptive.py",
    "src/orchestration/usecase.py",
    "src/repository/__init__.py",
    "src/repository/graph_ingestion/loader.py",
    "tests/test_repository_graph_database_crud.py",
]


@pytest.mark.parametrize("file_path", FILES_THAT_MUST_NOT_USE_GRAPHDB)
def test_module_does_not_reference_graphdb_package(file_path: str) -> None:
    """リファクタリング済みコードが graphdb ではなく graph_database をインポートしていることを確認する.

    旧パッケージ名 graphdb への参照が残っていないことを検証し、
    リファクタリングの一貫性を保証します。
    """
    source = Path(file_path).read_text(encoding="utf-8")
    assert "graphdb" not in source
