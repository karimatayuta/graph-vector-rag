"""GraphRetriever の expand_context マッピング動作テスト."""

from __future__ import annotations

from src.orchestration.retriever import GraphRetriever


class _FakeConnection:
    """テンプレート形式のレコードを返すフェイク Neo4j コネクション."""

    def __init__(self) -> None:
        self._calls = 0

    def execute_query(
        self,
        query: str,
        parameters: dict[str, object] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, object]]:
        self._calls += 1
        if self._calls == 1:
            return [
                {
                    "start_id": "obj-1",
                    "start_text": "Start Object",
                    "dependency_chain": [
                        {
                            "end_id": "obj-2",
                            "end_text": "End Object",
                            "hops": 2,
                            "path_texts": ["Start Object", "Mid Object", "End Object"],
                        }
                    ],
                }
            ]

        return [
            {
                "object_id": "obj-1",
                "object_text": "Start Object",
                "groups": [{"group_id": "grp-1", "group_name": "Group 1"}],
                "siblings": [{"sibling_id": "obj-3", "sibling_text": "Sibling Object"}],
            }
        ]


def test_expand_context_maps_template_fields_into_search_path() -> None:
    """expand_context は start_text/path_texts/sibling_text フィールドを取り込むべき."""
    retriever = GraphRetriever(_FakeConnection())  # type: ignore[arg-type]

    _, search_path = retriever.expand_context(
        object_ids=["obj-1"],
        include_groups=True,
        include_dependencies=True,
        dependency_hops=2,
    )

    dependency_steps = [step for step in search_path.steps if step.edge_label == "DEPENDS_ON"]
    assert dependency_steps
    assert dependency_steps[0].node_text == "Start Object"
    assert dependency_steps[0].edge_properties["path"] == "Start Object -> Mid Object -> End Object"

    group_steps = [step for step in search_path.steps if step.edge_label == "BELONGS_TO"]
    assert group_steps
    assert group_steps[0].node_text == "Start Object"

    sibling_steps = [step for step in search_path.steps if step.node_id == "obj-3"]
    assert sibling_steps
    assert sibling_steps[0].node_text == "[Sibling] Sibling Object"


def test_graph_retriever_uses_env_defaults_for_query_cache(
    monkeypatch,
) -> None:
    """GraphRetriever のクエリキャッシュ設定が .env デフォルトを使うことを検証する."""
    monkeypatch.setenv("RETRIEVER_QUERY_CACHE_SIZE", "9")
    monkeypatch.setenv("RETRIEVER_QUERY_CACHE_TTL", "42")

    retriever = GraphRetriever(_FakeConnection())  # type: ignore[arg-type]

    assert retriever._query_cache_size == 9
    assert retriever._query_cache_ttl == 42
