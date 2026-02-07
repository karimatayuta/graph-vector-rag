"""グラフ Retriever の基本検索操作."""

from __future__ import annotations

from typing import Any

from ...repository.graph_database.connection import Neo4jConnection
from ..path_tracer import PathTracer, SearchPath


class BasicSearchOperations:
    """find_dependents, search_objects, get_group_members などの基本検索操作を提供します."""

    def __init__(self, connection: Neo4jConnection, tracer: PathTracer) -> None:
        """基本検索操作を初期化します.

        Args:
            connection: Neo4j 接続インスタンス。
            tracer: 検索経路を構築する PathTracer。
        """
        self._conn = connection
        self._tracer = tracer

    def _build_path_from_results(self, results: list[dict[str, Any]]) -> None:
        """クエリ結果から検索経路を構築します.

        Args:
            results: 分析対象のクエリ結果。
        """
        seen_targets: set[str] = set()
        seen_dependents: set[str] = set()

        for record in results:
            # DEPENDS_ON クエリ結果を処理する
            if "target" in record and "dependent" in record:
                target = record["target"]
                dependent = record["dependent"]
                rel = record.get("d", {})

                # ターゲットノードを追加（深さ 0）
                target_id = target.get("id", "")
                if target_id and target_id not in seen_targets:
                    self._tracer.add_node(
                        node_id=target_id,
                        node_label="Object",
                        node_text=target.get("text"),
                        depth=0,
                    )
                    seen_targets.add(target_id)

                # リレーションシップ付きで依存元を追加（深さ 1）
                dependent_id = dependent.get("id", "")
                if dependent_id and dependent_id not in seen_dependents:
                    rel_props = {}
                    if isinstance(rel, dict):
                        rel_props = {k: v for k, v in rel.items() if k != "type"}
                        if "type" in rel:
                            rel_props["type"] = rel["type"]
                        if "via" in rel:
                            rel_props["via"] = rel["via"]

                    self._tracer.add_relationship(
                        from_id=dependent_id,
                        to_id=target_id,
                        rel_type="DEPENDS_ON",
                        rel_properties=rel_props,
                        from_text=dependent.get("text"),
                        from_label="Object",
                        depth=1,
                    )
                    seen_dependents.add(dependent_id)

            # シンプルなオブジェクト結果を処理する
            elif "o" in record:
                obj = record["o"]
                obj_id = obj.get("id", "")
                if obj_id and obj_id not in seen_targets:
                    self._tracer.add_node(
                        node_id=obj_id,
                        node_label="Object",
                        node_text=obj.get("text"),
                        depth=0,
                    )
                    seen_targets.add(obj_id)

                # グループがあれば追加
                if "g" in record and record["g"]:
                    group = record["g"]
                    group_id = group.get("id", "")
                    if group_id:
                        rel = record.get("m", {})
                        rel_props = {}
                        if isinstance(rel, dict):
                            rel_props = dict(rel)

                        self._tracer.add_relationship(
                            from_id=obj_id,
                            to_id=group_id,
                            rel_type="MEMBER_OF",
                            rel_properties=rel_props,
                            from_text=obj.get("text"),
                            from_label="Object",
                            depth=1,
                        )

    def find_dependents(
        self, target_text: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """指定テキストを含むオブジェクトに依存する全オブジェクトを検索します.

        Args:
            target_text: ターゲットオブジェクト内で検索するテキスト。

        Returns:
            (結果リスト, 検索経路) のタプル。
        """
        query = """
        MATCH (dependent:Object)-[d:DEPENDS_ON]->(target:Object)
        WHERE target.text CONTAINS $text
        RETURN dependent, d, target
        """
        self._tracer.start_trace(query)
        results = self._conn.execute_query(query, {"text": target_text})
        self._build_path_from_results(results)
        return results, self._tracer.end_trace(len(results))

    def search_objects(
        self, search_term: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """テキスト内容でオブジェクトを検索します.

        Args:
            search_term: 検索する語句。

        Returns:
            (結果リスト, 検索経路) のタプル。
        """
        query = """
        MATCH (o:Object)
        WHERE o.text CONTAINS $search_term OR o.description CONTAINS $search_term
        OPTIONAL MATCH (o)-[m:MEMBER_OF]->(g:Group)
        RETURN o, m, g
        """
        self._tracer.start_trace(query)
        results = self._conn.execute_query(query, {"search_term": search_term})
        self._build_path_from_results(results)
        return results, self._tracer.end_trace(len(results))

    def get_group_members(
        self, group_name: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """グループの全メンバーを取得します.

        Args:
            group_name: 検索するグループ名。

        Returns:
            (結果リスト, 検索経路) のタプル。
        """
        query = """
        MATCH (o:Object)-[m:MEMBER_OF]->(g:Group)
        WHERE g.name CONTAINS $group_name
        RETURN o, m, g
        """
        self._tracer.start_trace(query)
        results = self._conn.execute_query(query, {"group_name": group_name})
        self._build_path_from_results(results)
        return results, self._tracer.end_trace(len(results))
