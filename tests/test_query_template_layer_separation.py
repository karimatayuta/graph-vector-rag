"""Cypher クエリテンプレート定数は repository レイヤーに配置すべき."""

import importlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

TEMPLATE_CONSTANTS = [
    "DEPENDENCIES_OUTBOUND",
    "DEPENDENCIES_INBOUND",
    "DEPENDENCY_CHAIN_2HOP",
    "DEPENDENCY_CHAIN_3HOP",
    "GROUP_CONTEXT",
    "SLIDE_CONTEXT",
    "CROSS_RELATIONSHIP_EXPANSION",
    "ALL_TEMPLATES",
]


def test_query_template_constants_importable_from_repository() -> None:
    mod = importlib.import_module(
        "src.repository.graph_database.query_templates"
    )
    for name in TEMPLATE_CONSTANTS:
        assert hasattr(mod, name), f"Must export '{name}'"


def test_orchestration_query_templates_does_not_define_cypher_constants() -> None:
    source = (
        PROJECT_ROOT / "src/orchestration/query_templates.py"
    ).read_text()
    assert "MATCH (" not in source and "MATCH path" not in source, (
        "orchestration/query_templates.py still contains raw Cypher"
    )


def test_query_template_selector_still_in_orchestration() -> None:
    mod = importlib.import_module("src.orchestration.query_templates")
    assert hasattr(mod, "QueryTemplateSelector")
