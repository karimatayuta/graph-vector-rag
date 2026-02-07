"""repository.graph_database の汎用 CRUD メソッドのテスト."""

from __future__ import annotations

from typing import Any

import pytest

from src.models.edges import ChildGroupOfEdge, ContainsSlideEdge
from src.models.nodes import Fact, FactType, Object, ObjectLabel
from src.repository.graph_database.repository import GraphDBRepository


class _FakeConnection:
    def __init__(self) -> None:
        self.query_calls: list[tuple[str, dict[str, Any] | None]] = []
        self.write_calls: list[tuple[str, dict[str, Any] | None]] = []

    def execute_query(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.query_calls.append((query, parameters))
        if "labels(n)[0] AS label, count(n) AS count" in query:
            return [{"label": "Object", "count": 1}]
        if "count(o) AS count" in query:
            return [{"count": 1}]
        return [{"n": {"id": "obj-1"}}]

    def execute_write(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.write_calls.append((query, parameters))
        if "AS count" in query:
            return [{"count": 1}]
        return [{"n": {"id": "obj-1"}, "r": {"type": "REL"}}]


def test_create_read_update_delete_node_crud() -> None:
    """ノード CRUD が想定通りの Cypher ステートメントを組み立て実行することを確認する.

    create / read / update / delete の各メソッドが生成する Cypher クエリに
    正しいキーワード（CREATE、MATCH、SET、DETACH DELETE）が含まれることを
    検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    created = repo.create_node("Object", {"id": "obj-1", "text": "hello"})
    read = repo.read_nodes("Object", {"id": "obj-1"}, limit=10)
    updated = repo.update_nodes("Object", {"id": "obj-1"}, {"text": "updated"})
    deleted = repo.delete_nodes("Object", {"id": "obj-1"}, detach=True)

    assert created
    assert read
    assert updated == 1
    assert deleted == 1

    assert "CREATE (n:Object" in conn.write_calls[0][0]
    assert "MATCH (n:Object)" in conn.query_calls[0][0]
    assert "SET n += $updates" in conn.write_calls[1][0]
    assert "DETACH DELETE node" in conn.write_calls[2][0]


def test_create_read_update_delete_edge_crud() -> None:
    """エッジ CRUD が想定通りの Cypher ステートメントを組み立て実行することを確認する.

    create / read / update / delete の各メソッドが生成する Cypher クエリに
    正しいリレーションシップ構文（CREATE ... -[r:REL]->、MATCH、SET、DELETE）が
    含まれることを検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    created = repo.create_edge(
        rel_type="DEPENDS_ON",
        from_label="Object",
        from_id="obj-1",
        to_label="Object",
        to_id="obj-2",
        props={"type": "hierarchy"},
    )
    read = repo.read_edges(
        rel_type="DEPENDS_ON",
        from_filters={"id": "obj-1"},
        to_filters={"id": "obj-2"},
        limit=5,
    )
    updated = repo.update_edges(
        rel_type="DEPENDS_ON",
        from_filters={"id": "obj-1"},
        to_filters={"id": "obj-2"},
        updates={"type": "annotation"},
    )
    deleted = repo.delete_edges(
        rel_type="DEPENDS_ON",
        from_filters={"id": "obj-1"},
        to_filters={"id": "obj-2"},
    )

    assert created
    assert read
    assert updated == 1
    assert deleted == 1

    assert "CREATE (from)-[r:DEPENDS_ON" in conn.write_calls[0][0]
    assert "MATCH (a)-[r:DEPENDS_ON]->(b)" in conn.query_calls[0][0]
    assert "SET r += $updates" in conn.write_calls[1][0]
    assert "FOREACH (rel IN rels | DELETE rel)" in conn.write_calls[2][0]


def test_invalid_identifier_is_rejected() -> None:
    """不正なラベル/キーが拒否され Cypher インジェクションを防ぐことを確認する.

    ラベル名にセミコロンなどの不正文字が含まれている場合、
    ValueError を送出してクエリの実行を阻止します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="Invalid node label"):
        repo.create_node("Object; DROP", {"id": "x"})


def test_bulk_upsert_contains_slide_and_child_group_of_edges() -> None:
    """新しいエッジカテゴリの bulk upsert が想定通りの Cypher を実行することを確認する.

    CONTAINS_SLIDE と CHILD_GROUP_OF の MERGE クエリが
    正しく生成・実行されることを検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    contains_count = repo.bulk_upsert_contains_slide(
        [ContainsSlideEdge(from_id="deck-001", to_id="s01", slide_order=1)]
    )
    child_count = repo.bulk_upsert_child_group_of(
        [ChildGroupOfEdge(from_id="grp-child", to_id="grp-parent")]
    )

    assert contains_count == 1
    assert child_count == 1
    assert "MERGE (p)-[r:CONTAINS_SLIDE]->(s)" in conn.write_calls[0][0]
    assert "MERGE (child)-[:CHILD_GROUP_OF]->(parent)" in conn.write_calls[1][0]


def test_bulk_upsert_objects_query_covers_all_object_labels() -> None:
    """Object の bulk upsert クエリがすべての ObjectLabel 値を含むことを確認する.

    ObjectLabel enum で定義されたすべてのラベル（TextBox、Shape など）に
    対応する SET 句がクエリに含まれることを検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    repo.bulk_upsert_objects(
        [Object(id="obj-1", additional_labels=[ObjectLabel.TEXTBOX])]
    )

    query = conn.write_calls[0][0]
    for label in ObjectLabel:
        assert f"SET o:{label.value}" in query


def test_bulk_upsert_facts_query_covers_all_fact_types() -> None:
    """Fact の bulk upsert クエリがすべての FactType ラベルケースを含むことを確認する.

    FactType enum で定義されたすべてのタイプに対応する条件分岐が
    クエリに含まれることを検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    repo.bulk_upsert_facts([Fact(id="fact-1")])

    query = conn.write_calls[0][0]
    for fact_type in FactType:
        assert f"row.fact_type = '{fact_type.value}'" in query


def test_count_helpers_delegate_to_expected_queries() -> None:
    """ステータスヘルパーが固定の Cypher カウントクエリを使用することを確認する.

    count_nodes_by_primary_label と count_objects_with_text が
    想定通りの Cypher クエリを発行し、正しい結果を返すことを検証します。
    """
    conn = _FakeConnection()
    repo = GraphDBRepository(conn)  # type: ignore[arg-type]

    node_counts = repo.count_nodes_by_primary_label()
    text_count = repo.count_objects_with_text()

    assert node_counts == [{"label": "Object", "count": 1}]
    assert text_count == 1
    assert "labels(n)[0] AS label, count(n) AS count" in conn.query_calls[0][0]
    assert "MATCH (o:Object) WHERE o.text IS NOT NULL RETURN count(o) AS count" in conn.query_calls[1][0]
