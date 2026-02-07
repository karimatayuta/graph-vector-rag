"""BasicSearchOperations のパス構築テスト."""

from __future__ import annotations

from typing import Any

from src.orchestration.path_tracer import PathTracer
from src.orchestration.retriever.basic import BasicSearchOperations


class _FakeConnection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    def execute_query(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.calls.append((query, parameters))

        if "MATCH (dependent:Object)-[d:DEPENDS_ON]->(target:Object)" in query:
            return [
                {
                    "target": {"id": "obj-1", "text": "Target"},
                    "dependent": {"id": "obj-2", "text": "Dep"},
                    "d": {"type": "annotation", "via": "direct", "confidence": "high"},
                },
                {
                    "target": {"id": "obj-1", "text": "Target"},
                    "dependent": {"id": "obj-2", "text": "Dep"},
                    "d": {"type": "annotation", "via": "direct", "confidence": "high"},
                },
            ]

        if "MATCH (o:Object)" in query and "OPTIONAL MATCH (o)-[m:MEMBER_OF]->(g:Group)" in query:
            return [
                {
                    "o": {"id": "obj-3", "text": "Obj 3"},
                    "m": {"role_in_group": "主要要素"},
                    "g": {"id": "grp-1", "name": "Group 1"},
                }
            ]

        if "MATCH (o:Object)-[m:MEMBER_OF]->(g:Group)" in query:
            return [
                {
                    "o": {"id": "obj-4", "text": "Obj 4"},
                    "m": {"role_in_group": "補足"},
                    "g": {"id": "grp-2", "name": "Group 2"},
                }
            ]

        return []


def test_find_dependents_builds_deduplicated_path_with_depends_on_props() -> None:
    conn = _FakeConnection()
    ops = BasicSearchOperations(conn, PathTracer())  # type: ignore[arg-type]

    results, path = ops.find_dependents("Target")

    assert len(results) == 2
    assert path.result_count == 2
    assert any(step.node_id == "obj-1" and step.depth == 0 for step in path.steps)

    dep_steps = [step for step in path.steps if step.edge_label == "DEPENDS_ON"]
    assert len(dep_steps) == 1
    assert dep_steps[0].node_id == "obj-2"
    assert dep_steps[0].edge_properties["type"] == "annotation"
    assert dep_steps[0].edge_properties["via"] == "direct"


def test_search_objects_adds_object_and_member_of_relationship() -> None:
    conn = _FakeConnection()
    ops = BasicSearchOperations(conn, PathTracer())  # type: ignore[arg-type]

    results, path = ops.search_objects("Obj")

    assert len(results) == 1
    assert path.result_count == 1
    assert any(step.node_id == "obj-3" and step.depth == 0 for step in path.steps)

    rel_steps = [step for step in path.steps if step.edge_label == "MEMBER_OF"]
    assert rel_steps
    assert rel_steps[0].node_id == "obj-3"
    assert rel_steps[0].edge_properties == {"role_in_group": "主要要素"}


def test_get_group_members_executes_expected_query_and_builds_path() -> None:
    conn = _FakeConnection()
    ops = BasicSearchOperations(conn, PathTracer())  # type: ignore[arg-type]

    results, path = ops.get_group_members("Group")

    assert len(results) == 1
    assert path.result_count == 1
    assert any(step.node_id == "obj-4" for step in path.steps)
    assert conn.calls and conn.calls[0][1] == {"group_name": "Group"}
