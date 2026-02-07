"""Neo4j グラフデータベースのスキーマ操作."""

from __future__ import annotations

import logging

from .connection import Neo4jConnection


class SchemaOperations:
    """制約やインデックスを含むスキーマ管理操作."""

    def __init__(self, connection: Neo4jConnection) -> None:
        """コネクションを使ってスキーマ操作を初期化します.

        Args:
            connection: Neo4j コネクションインスタンス。
        """
        self._conn = connection
        self._logger = logging.getLogger(__name__)

    def ensure_constraints(self) -> None:
        """全プライマリノードラベルに対するユニーク制約を確保します."""
        queries = (
            "CREATE CONSTRAINT slide_id_unique IF NOT EXISTS FOR (n:Slide) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT group_id_unique IF NOT EXISTS FOR (n:Group) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT object_id_unique IF NOT EXISTS FOR (n:Object) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT fact_id_unique IF NOT EXISTS FOR (n:Fact) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT definition_id_unique IF NOT EXISTS FOR (n:Definition) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT action_id_unique IF NOT EXISTS FOR (n:Action) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT comparison_id_unique IF NOT EXISTS FOR (n:Comparison) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT insight_id_unique IF NOT EXISTS FOR (n:Insight) REQUIRE n.id IS UNIQUE",
        )
        for query in queries:
            self._conn.execute_write(query)

    def ensure_fulltext_indexes(self) -> None:
        """効率的なテキスト検索のための fulltext インデックスを確保します."""
        queries = (
            "CREATE FULLTEXT INDEX object_text_search IF NOT EXISTS FOR (o:Object) ON EACH [o.text, o.description]",
            "CREATE FULLTEXT INDEX group_name_search IF NOT EXISTS FOR (g:Group) ON EACH [g.name]",
            "CREATE FULLTEXT INDEX slide_title_search IF NOT EXISTS FOR (s:Slide) ON EACH [s.title]",
        )
        for query in queries:
            try:
                self._conn.execute_write(query)
            except Exception as e:
                # Index may already exist with different name, log and continue
                self._logger.warning(f"Failed to create fulltext index: {e}")
