"""GraphLoader のエッジ永続化カバレッジのテスト."""

from __future__ import annotations

from io import StringIO

from rich.console import Console

from src.models.edges import ChildGroupOfEdge, ContainsSlideEdge
from src.repository.graph_ingestion.loader import GraphLoader
from src.repository.graph_ingestion.parser import ParsedData


def test_loader_persists_contains_slide_and_child_group_edges(monkeypatch) -> None:
    """GraphLoader が新しいエッジカテゴリを永続化し件数を報告することを確認する.

    CONTAINS_SLIDE と CHILD_GROUP_OF のエッジが bulk_upsert 経由で
    リポジトリに渡され、返却される統計情報に正しい件数が含まれることを
    検証します。
    """

    class _FakeRepo:
        last_instance: "_FakeRepo | None" = None

        def __init__(self, connection: object) -> None:
            self.connection = connection
            self.calls: list[tuple[str, int]] = []
            _FakeRepo.last_instance = self

        def ensure_constraints(self) -> None:
            return None

        def __getattr__(self, name: str):
            if not name.startswith("bulk_upsert_"):
                raise AttributeError(name)

            def _bulk_upsert(edges: list[object]) -> int:
                self.calls.append((name, len(edges)))
                return len(edges)

            return _bulk_upsert

    monkeypatch.setattr(
        "src.repository.graph_ingestion.loader.GraphDBRepository",
        _FakeRepo,
    )

    parsed = ParsedData()
    parsed.edges.contains_slide.append(
        ContainsSlideEdge(from_id="deck-001", to_id="s01", slide_order=1)
    )
    parsed.edges.child_group_of.append(
        ChildGroupOfEdge(from_id="s01-grp-child", to_id="s01-grp-parent")
    )

    console = Console(file=StringIO(), force_terminal=False)
    loader = GraphLoader(connection=object(), console=console)
    stats = loader.load_parsed_data(parsed)

    repo = _FakeRepo.last_instance
    assert repo is not None
    assert ("bulk_upsert_contains_slide", 1) in repo.calls
    assert ("bulk_upsert_child_group_of", 1) in repo.calls
    assert stats["contains_slide"] == 1
    assert stats["child_group_of"] == 1
