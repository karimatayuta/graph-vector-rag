"""EdgeOperations のクエリとプロパティマッピングのテスト."""

from __future__ import annotations

from typing import Any, Callable

import pytest

from src.models.edges import (
    ChildGroupOfEdge,
    ConnectsEdge,
    ContainsSlideEdge,
    DependsOnActionEdge,
    DependsOnEdge,
    EvidenceForEdge,
    GroupDependsOnEdge,
    HasGroupEdge,
    MemberOfEdge,
    MentionsEdge,
    OnSlideEdge,
    ParentOfEdge,
)
from src.repository.graph_database.edges import EdgeOperations


class _FakeConnection:
    def __init__(self) -> None:
        self.write_calls: list[tuple[str, dict[str, Any] | None]] = []

    def execute_write(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.write_calls.append((query, parameters))
        if parameters and "rows" in parameters:
            return [{"count": len(parameters["rows"])}]
        return [{"r": {"created": True}}]


@pytest.mark.parametrize(
    "method_name",
    [
        "bulk_upsert_has_group",
        "bulk_upsert_member_of",
        "bulk_upsert_on_slide",
        "bulk_upsert_parent_of",
        "bulk_upsert_depends_on",
        "bulk_upsert_connects",
        "bulk_upsert_group_depends_on",
        "bulk_upsert_contains_slide",
        "bulk_upsert_child_group_of",
        "bulk_upsert_mentions",
        "bulk_upsert_evidence_for",
        "bulk_upsert_depends_on_action",
    ],
)
def test_bulk_upsert_methods_return_zero_for_empty_input(method_name: str) -> None:
    """空リスト入力時に bulk upsert メソッドが 0 を返すことを確認する.

    空のリストを渡した場合、データベースへの書き込みは発生せず
    0 が返されることを検証します。
    """
    conn = _FakeConnection()
    ops = EdgeOperations(conn)  # type: ignore[arg-type]

    method: Callable[[list[Any]], int] = getattr(ops, method_name)
    assert method([]) == 0
    assert conn.write_calls == []


def test_bulk_upsert_depends_on_and_connects_map_alias_fields() -> None:
    """DEPENDS_ON と CONNECTS の bulk upsert がエイリアスフィールドを正しくマッピングすることを確認する.

    relation_type -> type、endpoint -> role のようなフィールドエイリアスが
    Cypher パラメータに正しく変換されることを検証します。
    """
    conn = _FakeConnection()
    ops = EdgeOperations(conn)  # type: ignore[arg-type]

    depends_count = ops.bulk_upsert_depends_on(
        [DependsOnEdge(from_id="obj-1", to_id="obj-2", type="注釈・補足", via="direct")]
    )
    connects_count = ops.bulk_upsert_connects(
        [ConnectsEdge(from_id="obj-c", to_id="obj-t", role="start", connector_type="矢印（実線）")]
    )

    assert depends_count == 1
    assert connects_count == 1

    depends_params = conn.write_calls[0][1]
    assert depends_params is not None
    assert depends_params["rows"][0]["props"]["type"] == "注釈・補足"
    assert "relation_type" not in depends_params["rows"][0]["props"]

    connects_params = conn.write_calls[1][1]
    assert connects_params is not None
    assert connects_params["rows"][0]["props"]["role"] == "start"
    assert "endpoint" not in connects_params["rows"][0]["props"]


def test_bulk_upsert_optional_props_are_applied_only_when_present() -> None:
    """オプションプロパティが存在する場合のみ適用されることを確認する.

    role_in_group、mention_type などのオプションフィールドは、
    値がある場合のみ Cypher パラメータに含まれ、None の場合は
    空の props 辞書になることを検証します。
    """
    conn = _FakeConnection()
    ops = EdgeOperations(conn)  # type: ignore[arg-type]

    member_count = ops.bulk_upsert_member_of(
        [
            MemberOfEdge(from_id="obj-1", to_id="grp-1", role_in_group="主要要素"),
            MemberOfEdge(from_id="obj-2", to_id="grp-1"),
        ]
    )
    mentions_count = ops.bulk_upsert_mentions(
        [MentionsEdge(from_id="obj-1", to_id="fact-1", mention_type="primary")]
    )
    evidence_count = ops.bulk_upsert_evidence_for(
        [EvidenceForEdge(from_id="obj-1", to_id="ins-1", quotable_text="quote")]
    )
    action_count = ops.bulk_upsert_depends_on_action(
        [DependsOnActionEdge(from_id="act-1", to_id="act-2", dependency_type="blocking")]
    )

    assert member_count == 2
    assert mentions_count == 1
    assert evidence_count == 1
    assert action_count == 1

    member_rows = conn.write_calls[0][1]["rows"]  # type: ignore[index]
    assert member_rows[0]["props"] == {"role_in_group": "主要要素"}
    assert member_rows[1]["props"] == {}

    mention_rows = conn.write_calls[1][1]["rows"]  # type: ignore[index]
    assert mention_rows[0]["props"] == {"mention_type": "primary"}

    evidence_rows = conn.write_calls[2][1]["rows"]  # type: ignore[index]
    assert evidence_rows[0]["props"] == {"quotable_text": "quote"}

    action_rows = conn.write_calls[3][1]["rows"]  # type: ignore[index]
    assert action_rows[0]["props"] == {"dependency_type": "blocking"}


def test_bulk_upsert_core_relationship_queries_are_used() -> None:
    """コアリレーションシップの bulk upsert が想定通りの Cypher クエリを使用することを確認する.

    HAS_GROUP、ON_SLIDE、PARENT_OF など各リレーションシップタイプの
    MERGE クエリが正しく生成されることを検証します。
    """
    conn = _FakeConnection()
    ops = EdgeOperations(conn)  # type: ignore[arg-type]

    ops.bulk_upsert_has_group([HasGroupEdge(from_id="s01", to_id="s01-grp-001")])
    ops.bulk_upsert_on_slide([OnSlideEdge(from_id="s01-obj-001", to_id="s01")])
    ops.bulk_upsert_parent_of([ParentOfEdge(from_id="parent", to_id="child")])
    ops.bulk_upsert_group_depends_on([GroupDependsOnEdge(from_id="grp-a", to_id="grp-b")])
    ops.bulk_upsert_contains_slide([ContainsSlideEdge(from_id="deck-1", to_id="s01", slide_order=1)])
    ops.bulk_upsert_child_group_of([ChildGroupOfEdge(from_id="grp-child", to_id="grp-parent")])

    queries = [call[0] for call in conn.write_calls]
    assert "MERGE (s)-[:HAS_GROUP]->(g)" in queries[0]
    assert "MERGE (o)-[:ON_SLIDE]->(s)" in queries[1]
    assert "MERGE (parent)-[:PARENT_OF]->(child)" in queries[2]
    assert "MERGE (from)-[r:GROUP_DEPENDS_ON]->(to)" in queries[3]
    assert "MERGE (p)-[r:CONTAINS_SLIDE]->(s)" in queries[4]
    assert "MERGE (child)-[:CHILD_GROUP_OF]->(parent)" in queries[5]


def test_create_methods_forward_expected_parameters() -> None:
    """create メソッドが想定通りのパラメータを転送することを確認する.

    各エッジタイプの create メソッドが正しいパラメータ（ID、プロパティ）を
    Cypher クエリに渡し、エイリアスマッピングも正しく動作することを検証します。
    """
    conn = _FakeConnection()
    ops = EdgeOperations(conn)  # type: ignore[arg-type]

    assert ops.create_has_group(HasGroupEdge(from_id="s01", to_id="g01")) == {"r": {"created": True}}
    assert ops.create_member_of(MemberOfEdge(from_id="o01", to_id="g01", role_in_group="主要要素"))
    assert ops.create_on_slide(OnSlideEdge(from_id="o01", to_id="s01"))
    assert ops.create_depends_on(DependsOnEdge(from_id="o01", to_id="o02", type="注釈・補足"))
    assert ops.create_connects(ConnectsEdge(from_id="c01", to_id="o02", role="end"))
    assert ops.create_group_depends_on(GroupDependsOnEdge(from_id="g01", to_id="g02", relation_type="注釈・補足"))
    assert ops.create_parent_of(ParentOfEdge(from_id="o01", to_id="o02"))
    assert ops.create_mentions(MentionsEdge(from_id="o01", to_id="fact-1", mention_type="primary"))
    assert ops.create_evidence_for(EvidenceForEdge(from_id="o01", to_id="ins-1", quotable_text="q"))
    assert ops.create_depends_on_action(DependsOnActionEdge(from_id="a01", to_id="a02", dependency_type="blocking"))

    # create_member_of のプロパティ
    member_params = conn.write_calls[1][1]
    assert member_params == {"object_id": "o01", "group_id": "g01", "props": {"role_in_group": "主要要素"}}

    # create_depends_on のエイリアスマッピング
    depends_params = conn.write_calls[3][1]
    assert depends_params is not None
    assert depends_params["props"]["type"] == "注釈・補足"
    assert "relation_type" not in depends_params["props"]

    # create_connects のエイリアスマッピング
    connects_params = conn.write_calls[4][1]
    assert connects_params is not None
    assert connects_params["props"]["role"] == "end"
    assert "endpoint" not in connects_params["props"]
