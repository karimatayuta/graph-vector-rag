"""Behavior tests for QueryTemplateSelector."""

from __future__ import annotations

from src.orchestration.query_templates import QueryTemplateSelector


def test_select_templates_deduplicates_object_ids_in_parameters() -> None:
    selector = QueryTemplateSelector(default_limit=10, default_max_results=5)

    selections = selector.select_templates(
        query_text="依存関係を確認したい",
        vector_results=[
            {"node": {"id": "obj-1", "text": "A"}, "score": 0.9},
            {"node": {"object_id": "obj-1", "text": "A2"}, "score": 0.8},
            {"id": "obj-2", "score": 0.7},
        ],
    )

    assert selections
    assert selections[0].parameters["object_ids"] == ["obj-1", "obj-2"]


def test_select_templates_dependency_chain_priority() -> None:
    selector = QueryTemplateSelector()

    selections = selector.select_templates(
        query_text="依存チェーンを辿る",
        vector_results=[{"node": {"id": "obj-1"}}],
    )

    assert [s.template_name for s in selections] == ["DEPENDENCY_CHAIN_3HOP"]


def test_select_templates_default_when_no_keywords() -> None:
    selector = QueryTemplateSelector()

    selections = selector.select_templates(
        query_text="related items",
        vector_results=[{"node": {"id": "obj-1"}}],
    )

    assert [s.template_name for s in selections] == ["CROSS_RELATIONSHIP_EXPANSION"]
