"""Tests for query/vector/schema operation modules."""

from __future__ import annotations

import logging
from typing import Any

from src.repository.graph_database.queries import QueryOperations
from src.repository.graph_database.schema import SchemaOperations
from src.repository.graph_database.vectors import VectorOperations


class _FakeConnection:
    def __init__(self) -> None:
        self.query_calls: list[tuple[str, dict[str, Any] | None]] = []
        self.write_calls: list[tuple[str, dict[str, Any] | None]] = []
        self.query_results: list[list[dict[str, Any]]] = []
        self.raise_on_fulltext = False

    def execute_query(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.query_calls.append((query, parameters))
        if self.query_results:
            return self.query_results.pop(0)
        return []

    def execute_write(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        self.write_calls.append((query, parameters))
        if self.raise_on_fulltext and "FULLTEXT INDEX group_name_search" in query:
            raise RuntimeError("index exists")
        if parameters and "rows" in parameters:
            return [{"count": len(parameters["rows"])}]
        return [{"o": {"id": "obj-1"}, "count": 1}]


def test_query_operations_build_expected_queries_for_modes() -> None:
    conn = _FakeConnection()
    ops = QueryOperations(conn)  # type: ignore[arg-type]

    ops.find_objects_depending_on("obj-1")
    ops.find_objects_depending_on_by_text("alpha", use_fulltext=True)
    ops.find_objects_depending_on_by_text("alpha", use_fulltext=False)
    ops.find_group_members("grp-1")
    ops.search_objects("term", use_fulltext=True)
    ops.search_objects("term", use_fulltext=False)
    ops.search_objects_fulltext("term")
    ops.get_all_nodes()
    ops.get_all_relationships()

    queries = [q for q, _ in conn.query_calls]
    assert "DEPENDS_ON" in queries[0]
    assert "db.index.fulltext.queryNodes('object_text_search'" in queries[1]
    assert "WHERE target.text CONTAINS $text" in queries[2]
    assert "MATCH (o:Object)-[m:MEMBER_OF]->(g:Group {id: $group_id})" in queries[3]
    assert "YIELD node as o, score" in queries[4]
    assert "WHERE o.text CONTAINS $search_term" in queries[5]
    assert "RETURN node as o, score" in queries[6]
    assert "MATCH (n)" in queries[7]
    assert "MATCH (a)-[r]->(b)" in queries[8]


def test_query_operations_count_helpers_handle_values_and_empty() -> None:
    conn = _FakeConnection()
    conn.query_results = [[{"label": "Object", "count": 3}], [{"count": 5}], []]
    ops = QueryOperations(conn)  # type: ignore[arg-type]

    labels = ops.count_nodes_by_primary_label()
    with_text = ops.count_objects_with_text()
    with_text_empty = ops.count_objects_with_text()

    assert labels == [{"label": "Object", "count": 3}]
    assert with_text == 5
    assert with_text_empty == 0


def test_vector_operations_cover_index_update_search_and_count() -> None:
    conn = _FakeConnection()
    conn.query_results = [
        [{"node": {"id": "obj-1"}, "score": 0.9}],
        [{"o": {"id": "obj-2"}}],
        [{"count": 4}],
        [],
    ]
    ops = VectorOperations(conn)  # type: ignore[arg-type]

    ops.create_vector_index(dimension=512)
    ops.drop_vector_index()

    updated = ops.update_object_embedding("obj-1", [0.1, 0.2])
    bulk_count = ops.bulk_update_object_embeddings(
        [
            {"object_id": "obj-1", "embedding": [0.1, 0.2]},
            {"object_id": "obj-2", "embedding": [0.2, 0.3]},
        ]
    )
    empty_bulk = ops.bulk_update_object_embeddings([])

    search_results = ops.vector_search([0.1, 0.2], top_k=7, similarity_threshold=0.4)
    missing_embeddings = ops.get_objects_without_embedding()
    count = ops.count_objects_with_embedding()
    count_empty = ops.count_objects_with_embedding()

    create_query = conn.write_calls[0][0]
    assert "`vector.dimensions`: 512" in create_query
    assert conn.write_calls[1][0] == "DROP INDEX object_embedding IF EXISTS"
    assert updated == {"o": {"id": "obj-1"}, "count": 1}
    assert bulk_count == 2
    assert empty_bulk == 0
    assert search_results == [{"node": {"id": "obj-1"}, "score": 0.9}]
    assert missing_embeddings == [{"o": {"id": "obj-2"}}]
    assert count == 4
    assert count_empty == 0

    vector_query, params = conn.query_calls[0]
    assert "db.index.vector.queryNodes" in vector_query
    assert params == {"embedding": [0.1, 0.2], "top_k": 7, "threshold": 0.4}


def test_schema_operations_execute_all_constraints_and_tolerate_fulltext_failures(caplog) -> None:
    conn = _FakeConnection()
    schema = SchemaOperations(conn)  # type: ignore[arg-type]

    schema.ensure_constraints()
    assert len(conn.write_calls) == 8
    assert all("CONSTRAINT" in q for q, _ in conn.write_calls)

    conn.write_calls.clear()
    conn.raise_on_fulltext = True
    with caplog.at_level(logging.WARNING):
        schema.ensure_fulltext_indexes()

    assert len(conn.write_calls) == 3
    assert any("Failed to create fulltext index" in message for message in caplog.messages)
