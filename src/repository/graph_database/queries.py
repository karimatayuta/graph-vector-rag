"""Neo4j グラフデータベースのクエリ操作."""

from __future__ import annotations

from typing import Any

from .connection import Neo4jConnection


class QueryOperations:
    """高レベルのクエリ操作."""

    def __init__(self, connection: Neo4jConnection) -> None:
        """コネクションを使ってクエリ操作を初期化します.

        Args:
            connection: Neo4j コネクションインスタンス。
        """
        self._conn = connection

    def find_objects_depending_on(self, target_id: str) -> list[dict[str, Any]]:
        """指定されたターゲットオブジェクトに依存する全オブジェクトを検索します.

        Args:
            target_id: ターゲットオブジェクトの ID。

        Returns:
            依存オブジェクトとそのリレーションシップのリスト。
        """
        query = """
        MATCH (dependent:Object)-[d:DEPENDS_ON]->(target:Object {id: $target_id})
        RETURN dependent, d, target
        """
        return self._conn.execute_query(query, {"target_id": target_id})

    def find_objects_depending_on_by_text(self, text: str, use_fulltext: bool = True) -> list[dict[str, Any]]:
        """指定テキストを含むオブジェクトに依存するオブジェクトを検索します.

        Args:
            text: ターゲットオブジェクト内で検索するテキスト。
            use_fulltext: fulltext インデックスを使用するかどうか（デフォルト True）。

        Returns:
            依存オブジェクトとそのリレーションシップのリスト。
        """
        if use_fulltext:
            query = """
            CALL db.index.fulltext.queryNodes('object_text_search', $text)
            YIELD node as target
            MATCH (dependent:Object)-[d:DEPENDS_ON]->(target)
            RETURN dependent, d, target
            """
        else:
            query = """
            MATCH (dependent:Object)-[d:DEPENDS_ON]->(target:Object)
            WHERE target.text CONTAINS $text
            RETURN dependent, d, target
            """
        return self._conn.execute_query(query, {"text": text})

    def find_group_members(self, group_id: str) -> list[dict[str, Any]]:
        """グループの全メンバーを検索します.

        Args:
            group_id: グループ ID。

        Returns:
            グループメンバーのリスト。
        """
        query = """
        MATCH (o:Object)-[m:MEMBER_OF]->(g:Group {id: $group_id})
        RETURN o, m, g
        """
        return self._conn.execute_query(query, {"group_id": group_id})

    def search_objects(self, search_term: str, use_fulltext: bool = True) -> list[dict[str, Any]]:
        """テキスト内容でオブジェクトを検索します.

        Args:
            search_term: 検索する語句。
            use_fulltext: fulltext インデックスを使用するかどうか（デフォルト True）。

        Returns:
            マッチしたオブジェクトのリスト。
        """
        if use_fulltext:
            query = """
            CALL db.index.fulltext.queryNodes('object_text_search', $search_term)
            YIELD node as o, score
            RETURN o, score
            ORDER BY score DESC
            """
        else:
            query = """
            MATCH (o:Object)
            WHERE o.text CONTAINS $search_term OR o.description CONTAINS $search_term
            RETURN o
            """
        return self._conn.execute_query(query, {"search_term": search_term})

    def search_objects_fulltext(self, search_term: str) -> list[dict[str, Any]]:
        """fulltext インデックスを使用してオブジェクトを検索します.

        Args:
            search_term: 検索する語句。

        Returns:
            スコア付きのマッチしたオブジェクトのリスト。
        """
        query = """
        CALL db.index.fulltext.queryNodes('object_text_search', $search_term)
        YIELD node, score
        RETURN node as o, score
        ORDER BY score DESC
        """
        return self._conn.execute_query(query, {"search_term": search_term})

    def get_all_nodes(self) -> list[dict[str, Any]]:
        """データベース内の全ノードを取得します.

        Returns:
            全ノードのリスト。
        """
        query = """
        MATCH (n)
        RETURN n, labels(n) AS labels
        """
        return self._conn.execute_query(query)

    def get_all_relationships(self) -> list[dict[str, Any]]:
        """データベース内の全リレーションシップを取得します.

        Returns:
            全リレーションシップのリスト。
        """
        query = """
        MATCH (a)-[r]->(b)
        RETURN a, type(r) AS rel_type, properties(r) AS rel_props, b
        """
        return self._conn.execute_query(query)

    def count_nodes_by_primary_label(self) -> list[dict[str, Any]]:
        """プライマリラベルごとにノード数を集計します."""
        query = "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count"
        return self._conn.execute_query(query)

    def count_objects_with_text(self) -> int:
        """テキスト内容を持つ Object ノードの数を返します."""
        query = "MATCH (o:Object) WHERE o.text IS NOT NULL RETURN count(o) AS count"
        result = self._conn.execute_query(query)
        return int(result[0]["count"]) if result else 0
