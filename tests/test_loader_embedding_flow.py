"""GraphLoader のエンベディング生成とファイルロード制御フローのテスト."""

from __future__ import annotations

from io import StringIO
from pathlib import Path
from typing import Any

from rich.console import Console

from src.repository.graph_ingestion.loader import GraphLoader
from src.repository.graph_ingestion.parser import ParsedData


class _FakeRepo:
    def __init__(self, connection: object) -> None:
        self.connection = connection
        self.objects_without_embedding: list[dict[str, Any]] = []
        self.updated_rows: list[dict[str, Any]] = []
        self.vector_dimension: int | None = None
        self.vector_index_dropped = False

    def get_objects_without_embedding(self) -> list[dict[str, Any]]:
        return self.objects_without_embedding

    def bulk_update_object_embeddings(self, rows: list[dict[str, Any]]) -> int:
        self.updated_rows = rows
        return len(rows)

    def create_vector_index(self, dimension: int = 768) -> None:
        self.vector_dimension = dimension

    def drop_vector_index(self) -> None:
        self.vector_index_dropped = True


class _FakeEmbedder:
    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension
        self.calls: list[tuple[list[str], bool]] = []

    def embed_batch(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        self.calls.append((texts, is_query))
        return [[0.1, 0.2] for _ in texts]


def _make_loader(monkeypatch, repo: _FakeRepo) -> GraphLoader:
    monkeypatch.setattr(
        "src.repository.graph_ingestion.loader.GraphDBRepository",
        lambda _conn: repo,
    )
    return GraphLoader(connection=object(), console=Console(file=StringIO(), force_terminal=False))


def test_generate_embeddings_returns_zero_when_no_candidates(monkeypatch) -> None:
    """エンベディング対象が存在しない場合に 0 を返すことを確認する.

    オブジェクトが1つもないときは EmbeddingClient を生成せず、
    即座に 0 を返して不要な処理をスキップします。
    """
    repo = _FakeRepo(connection=object())
    loader = _make_loader(monkeypatch, repo)

    count = loader.generate_embeddings()

    assert count == 0
    assert repo.updated_rows == []


def test_generate_embeddings_returns_zero_when_candidates_have_no_text(monkeypatch) -> None:
    """対象オブジェクトにテキストがない場合に 0 を返すことを確認する.

    text が空文字列または未設定のオブジェクトしかない場合、
    EmbeddingClient を生成せずに早期リターンすることを検証します。
    """
    repo = _FakeRepo(connection=object())
    repo.objects_without_embedding = [
        {"o": {"id": "obj-1", "text": ""}},
        {"o": {"id": "obj-2"}},
    ]
    loader = _make_loader(monkeypatch, repo)

    class _FailEmbedder:
        def __init__(self) -> None:
            raise AssertionError("テキストが埋め込み可能でない場合、EmbeddingClient は生成されるべきではありません")

    monkeypatch.setattr(
        "src.repository.embedding.client.EmbeddingClient",
        _FailEmbedder,
    )

    count = loader.generate_embeddings()

    assert count == 0
    assert repo.updated_rows == []


def test_generate_embeddings_batches_texts_and_updates_repository(monkeypatch) -> None:
    """テキストをバッチ処理しリポジトリを更新することを確認する.

    text と description を結合してエンベディング入力を構成し、
    生成されたベクトルがリポジトリに正しく保存されることを検証します。
    """
    repo = _FakeRepo(connection=object())
    repo.objects_without_embedding = [
        {"o": {"id": "obj-1", "text": "Alpha", "description": "Desc"}},
        {"o": {"id": "obj-2", "text": "Beta", "description": ""}},
    ]
    loader = _make_loader(monkeypatch, repo)

    embedder = _FakeEmbedder()
    monkeypatch.setattr(
        "src.repository.embedding.client.EmbeddingClient",
        lambda: embedder,
    )

    count = loader.generate_embeddings()

    assert count == 2
    assert embedder.calls == [(["Alpha Desc", "Beta"], False)]
    assert repo.updated_rows == [
        {"object_id": "obj-1", "embedding": [0.1, 0.2]},
        {"object_id": "obj-2", "embedding": [0.1, 0.2]},
    ]


def test_vector_index_create_and_drop_delegate_to_repository(monkeypatch) -> None:
    """ベクトルインデックスの作成・削除がリポジトリに委譲されることを確認する.

    GraphLoader の create_vector_index / drop_vector_index が
    内部リポジトリの対応メソッドを正しく呼び出すことを検証します。
    """
    repo = _FakeRepo(connection=object())
    loader = _make_loader(monkeypatch, repo)

    monkeypatch.setattr(
        "src.repository.embedding.client.EmbeddingClient",
        lambda: _FakeEmbedder(dimension=1024),
    )

    loader.create_vector_index()
    loader.drop_vector_index()

    assert repo.vector_dimension == 1024
    assert repo.vector_index_dropped is True


def test_load_file_runs_parse_load_and_embedding_steps(monkeypatch, tmp_path: Path) -> None:
    """load_file がパース・ロード・エンベディングの各ステップを実行することを確認する.

    load_file メソッドが parse_file -> load_parsed_data -> create_vector_index ->
    generate_embeddings の順で処理を進め、統計情報を正しく返すことを検証します。
    """
    repo = _FakeRepo(connection=object())
    loader = _make_loader(monkeypatch, repo)

    parsed = ParsedData()
    parsed.nodes.slides = []
    parsed.nodes.groups = []
    parsed.nodes.objects = []

    monkeypatch.setattr(
        "src.repository.graph_ingestion.loader.parse_file",
        lambda _path: parsed,
    )

    called: list[str] = []

    def _fake_load_parsed_data(data: ParsedData, clear_first: bool = False) -> dict[str, int]:
        called.append(f"load:{clear_first}")
        return {
            "slides": 1,
            "groups": 2,
            "objects": 3,
            "facts": 0,
            "definitions": 0,
            "actions": 0,
            "comparisons": 0,
            "insights": 0,
            "has_group": 4,
            "member_of": 5,
            "on_slide": 6,
            "parent_of": 0,
            "depends_on": 1,
            "connects": 0,
            "group_depends_on": 0,
            "contains_slide": 0,
            "child_group_of": 0,
            "mentions": 0,
            "evidence_for": 0,
            "depends_on_action": 0,
        }

    monkeypatch.setattr(loader, "load_parsed_data", _fake_load_parsed_data)
    monkeypatch.setattr(loader, "create_vector_index", lambda: called.append("create_index"))
    monkeypatch.setattr(loader, "generate_embeddings", lambda: 3)

    file_path = tmp_path / "sample.md"
    file_path.write_text("dummy", encoding="utf-8")

    stats = loader.load_file(file_path, clear_first=True, with_embeddings=True)

    assert called == ["load:True", "create_index"]
    assert stats["slides"] == 1
    assert stats["objects"] == 3
    assert stats["embeddings"] == 3
