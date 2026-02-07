"""グラフ Retriever のコンテキスト展開操作."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from ...repository.graph_database.connection import Neo4jConnection
from ..path_tracer import PathTracer, SearchPath
from ..query_templates import (
    DEPENDENCY_CHAIN_2HOP,
    DEPENDENCY_CHAIN_3HOP,
    GROUP_CONTEXT,
)

logger = logging.getLogger(__name__)


class ContextExpansionOperations:
    """関連コンテキストを取得するためのグラフ展開操作を提供します."""

    def __init__(self, connection: Neo4jConnection, tracer: PathTracer) -> None:
        """コンテキスト展開操作を初期化します.

        Args:
            connection: Neo4j 接続インスタンス。
            tracer: 検索経路を構築する PathTracer。
        """
        self._conn = connection
        self._tracer = tracer

    def expand_context(
        self,
        object_ids: list[str],
        include_groups: bool = True,
        include_dependencies: bool = True,
        dependency_hops: int = 2,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """指定オブジェクト ID を起点にグラフ走査でコンテキストを展開します.

        事前定義されたクエリテンプレートを使用し、安定的で予測可能な展開を行います。
        Cypher 生成に LLM は使いません。

        Args:
            object_ids: 展開起点のオブジェクト ID リスト。
            include_groups: グループメンバーシップと兄弟ノードを含めるかどうか。
            include_dependencies: 依存関係を含めるかどうか。
            dependency_hops: 依存関係走査のホップ数（1〜3）。

        Returns:
            (展開されたコンテキスト結果, 検索経路) のタプル。
        """
        # dependency_hops を検証する
        dependency_hops = max(1, min(3, dependency_hops))

        trace_query = (
            f"Expand Context: object_ids={object_ids[:3]}{'...' if len(object_ids) > 3 else ''}, "
            f"groups={include_groups}, deps={include_dependencies}, hops={dependency_hops}"
        )
        self._tracer.start_trace(trace_query)

        all_results: list[dict[str, Any]] = []
        params = {"object_ids": object_ids}

        # 起点オブジェクトを深さ 0 のノードとして追加する
        for obj_id in object_ids:
            self._tracer.add_node(
                node_id=obj_id,
                node_label="Object",
                node_text=f"[Start] {obj_id}",
                depth=0,
            )

        try:
            # 要求されていれば依存関係を含める
            if include_dependencies:
                if dependency_hops == 2:
                    dep_template = DEPENDENCY_CHAIN_2HOP
                else:
                    dep_template = DEPENDENCY_CHAIN_3HOP
                    params["limit"] = 100
                    params["max_results"] = 50

                dep_results = self._conn.execute_query(dep_template.cypher, params)

                for record in dep_results:
                    start_id = record.get("start_id", "")
                    start_text = record.get("start_text") or record.get("start_name", "")
                    dep_chain = record.get("dependency_chain", [])

                    # 依存チェーンのノードを追加する
                    for dep in dep_chain:
                        if dep and dep.get("end_id"):
                            end_id = dep.get("end_id", "")
                            hops = dep.get("hops", 1)
                            path_nodes = dep.get("path_texts") or dep.get("path_nodes", [])

                            self._tracer.add_relationship(
                                from_id=start_id,
                                to_id=end_id,
                                rel_type="DEPENDS_ON",
                                rel_properties={
                                    "hops": hops,
                                    "path": (
                                        " -> ".join(path_nodes) if path_nodes else ""
                                    ),
                                },
                                from_text=start_text,
                                from_label="Object",
                                depth=hops,
                            )

                all_results.extend(dep_results)

            # 要求されていればグループを含める
            if include_groups:
                group_template = GROUP_CONTEXT
                group_results = self._conn.execute_query(
                    group_template.cypher,
                    {"object_ids": object_ids},
                )

                for record in group_results:
                    obj_id = record.get("object_id", "")
                    obj_name = record.get("object_text") or record.get("object_name", "")
                    groups = record.get("groups", [])
                    siblings = record.get("siblings", [])

                    # グループリレーションシップを追加する
                    for group in groups:
                        if group and group.get("group_id"):
                            group_id = group.get("group_id", "")
                            group_name = group.get("group_name", "")

                            self._tracer.add_relationship(
                                from_id=obj_id,
                                to_id=group_id,
                                rel_type="BELONGS_TO",
                                rel_properties={"group_name": group_name},
                                from_text=obj_name,
                                from_label="Object",
                                depth=1,
                            )

                    # 兄弟リレーションシップを追加する
                    for sibling in siblings:
                        if sibling and sibling.get("sibling_id"):
                            sibling_id = sibling.get("sibling_id", "")
                            sibling_name = sibling.get("sibling_text") or sibling.get("sibling_name", "")

                            self._tracer.add_node(
                                node_id=sibling_id,
                                node_label="Object",
                                node_text=f"[Sibling] {sibling_name}",
                                depth=2,
                            )

                all_results.extend(group_results)

            return all_results, self._tracer.end_trace(len(all_results))

        except Exception as e:
            path = self._tracer.end_trace(0)
            path.cypher_query = f"ERROR: {e}\n{trace_query}"
            return [], path

    def comprehensive_expand(
        self,
        object_ids: list[str],
        max_results: int | None = None,
        max_siblings: int = 10,
    ) -> list[dict[str, Any]]:
        """フィルタリングなしでオブジェクトの全リレーションシップを取得します.

        自動適応型アプローチの中核となるメソッドです:
        - DEPENDS_ON リレーションシップを双方向で取得
        - すべてのグループメンバーシップと兄弟ノードを取得
        - スライドコンテキストを取得
        - 種類によるフィルタリングなし — LLM がユーザーの質問に基づいてフィルタリングします

        Args:
            object_ids: 展開起点のオブジェクト ID リスト。
            max_results: 返す結果の最大件数（None で無制限）。
            max_siblings: オブジェクトごとに返す兄弟ノードの最大数（デフォルト 10）。

        Returns:
            包括的なコンテキストレコードのリスト。
        """
        # 過剰な結果を防ぐために兄弟数を制限する
        limit_clause = f"[..{max_siblings}]" if max_siblings else ""

        query = f"""
        MATCH (obj:Object)
        WHERE obj.id IN $object_ids

        // すべての送出 DEPENDS_ON (obj -> target)
        OPTIONAL MATCH (obj)-[r_out:DEPENDS_ON]->(out_target:Object)

        // すべての受入 DEPENDS_ON (source -> obj)
        OPTIONAL MATCH (in_source:Object)-[r_in:DEPENDS_ON]->(obj)

        // グループメンバーシップ
        OPTIONAL MATCH (obj)-[:MEMBER_OF]->(grp:Group)

        // 同じグループの兄弟ノード（件数制限あり）
        OPTIONAL MATCH (sibling:Object)-[:MEMBER_OF]->(grp)
        WHERE sibling.id <> obj.id

        // スライドコンテキスト
        OPTIONAL MATCH (obj)-[:ON_SLIDE]->(slide:Slide)

        RETURN obj.id AS object_id,
               obj.text AS object_text,
               obj.role AS object_role,
               collect(DISTINCT {{
                   direction: 'outbound',
                   type: r_out.type,
                   target_id: out_target.id,
                   target_text: out_target.text,
                   target_role: out_target.role,
                   description: r_out.description
               }}) AS outbound_deps,
               collect(DISTINCT {{
                   direction: 'inbound',
                   type: r_in.type,
                   source_id: in_source.id,
                   source_text: in_source.text,
                   source_role: in_source.role,
                   description: r_in.description
               }}) AS inbound_deps,
               collect(DISTINCT {{
                   group_id: grp.id,
                   group_name: grp.name,
                   group_type: grp.group_type
               }}) AS groups,
               collect(DISTINCT {{
                   sibling_id: sibling.id,
                   sibling_text: sibling.text,
                   sibling_role: sibling.role
               }}){limit_clause} AS siblings,
               collect(DISTINCT {{
                   slide_id: slide.id,
                   slide_title: slide.title,
                   page_number: slide.page_number
               }}) AS slides
        """

        results = self._conn.execute_query(query, {"object_ids": object_ids})

        # max_results の制限を適用する
        if max_results is not None and len(results) > max_results:
            results = results[:max_results]
            logger.warning(
                f"comprehensive_expand limited to {max_results} results "
                f"(total was {len(results)})"
            )

        return results

    def _get_object_info(
        self, object_ids: list[str]
    ) -> dict[str, dict[str, Any]]:
        """オブジェクトの基本情報を取得する.

        Args:
            object_ids: オブジェクト ID リスト.

        Returns:
            object_id をキーとするオブジェクト情報の辞書.
        """
        query = """
        MATCH (obj:Object)
        WHERE obj.id IN $object_ids
        RETURN obj.id AS object_id,
               obj.text AS object_text,
               obj.role AS object_role
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {
            r["object_id"]: {
                "object_text": r.get("object_text", ""),
                "object_role": r.get("object_role", ""),
            }
            for r in results
        }

    def _get_outbound_deps(
        self, object_ids: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """出力依存関係を取得する.

        Args:
            object_ids: オブジェクト ID リスト.

        Returns:
            object_id をキーとする出力依存関係の辞書.
        """
        query = """
        MATCH (obj:Object)-[r:DEPENDS_ON]->(target:Object)
        WHERE obj.id IN $object_ids
        RETURN obj.id AS object_id,
               collect(DISTINCT {
                   direction: 'outbound',
                   type: r.type,
                   target_id: target.id,
                   target_text: target.text,
                   target_role: target.role,
                   description: r.description
               }) AS outbound_deps
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {r["object_id"]: r["outbound_deps"] for r in results}

    def _get_inbound_deps(
        self, object_ids: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """入力依存関係を取得する.

        Args:
            object_ids: オブジェクト ID リスト.

        Returns:
            object_id をキーとする入力依存関係の辞書.
        """
        query = """
        MATCH (source:Object)-[r:DEPENDS_ON]->(obj:Object)
        WHERE obj.id IN $object_ids
        RETURN obj.id AS object_id,
               collect(DISTINCT {
                   direction: 'inbound',
                   type: r.type,
                   source_id: source.id,
                   source_text: source.text,
                   source_role: source.role,
                   description: r.description
               }) AS inbound_deps
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {r["object_id"]: r["inbound_deps"] for r in results}

    def _get_groups(
        self, object_ids: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """グループメンバーシップを取得する.

        Args:
            object_ids: オブジェクト ID リスト.

        Returns:
            object_id をキーとするグループの辞書.
        """
        query = """
        MATCH (obj:Object)-[:MEMBER_OF]->(grp:Group)
        WHERE obj.id IN $object_ids
        RETURN obj.id AS object_id,
               collect(DISTINCT {
                   group_id: grp.id,
                   group_name: grp.name,
                   group_type: grp.group_type
               }) AS groups
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {r["object_id"]: r["groups"] for r in results}

    def _get_siblings(
        self, object_ids: list[str], max_siblings: int = 10
    ) -> dict[str, list[dict[str, Any]]]:
        """兄弟ノードを取得する.

        Args:
            object_ids: オブジェクト ID リスト.
            max_siblings: オブジェクトごとに返す兄弟ノードの最大数.

        Returns:
            object_id をキーとする兄弟ノードの辞書.
        """
        limit_clause = f"[..{max_siblings}]" if max_siblings else ""
        query = f"""
        MATCH (obj:Object)-[:MEMBER_OF]->(grp:Group)
        WHERE obj.id IN $object_ids
        MATCH (sibling:Object)-[:MEMBER_OF]->(grp)
        WHERE sibling.id <> obj.id
        RETURN obj.id AS object_id,
               collect(DISTINCT {{
                   sibling_id: sibling.id,
                   sibling_text: sibling.text,
                   sibling_role: sibling.role
               }}){limit_clause} AS siblings
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {r["object_id"]: r["siblings"] for r in results}

    def _get_slides(
        self, object_ids: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """スライドコンテキストを取得する.

        Args:
            object_ids: オブジェクト ID リスト.

        Returns:
            object_id をキーとするスライドの辞書.
        """
        query = """
        MATCH (obj:Object)-[:ON_SLIDE]->(slide:Slide)
        WHERE obj.id IN $object_ids
        RETURN obj.id AS object_id,
               collect(DISTINCT {
                   slide_id: slide.id,
                   slide_title: slide.title,
                   page_number: slide.page_number
               }) AS slides
        """
        results = self._conn.execute_query(query, {"object_ids": object_ids})
        return {r["object_id"]: r["slides"] for r in results}

    def parallel_comprehensive_expand(
        self,
        object_ids: list[str],
        max_results: int | None = None,
        max_siblings: int = 10,
        max_workers: int = 5,
    ) -> list[dict[str, Any]]:
        """フィルタリングなしでオブジェクトの全リレーションシップを並列取得します.

        各リレーションシップタイプを独立したクエリで並列実行し、
        結果をマージして返します。

        Args:
            object_ids: 展開起点のオブジェクト ID リスト。
            max_results: 返す結果の最大件数（None で無制限）。
            max_siblings: オブジェクトごとに返す兄弟ノードの最大数（デフォルト 10）。
            max_workers: 並列実行の最大ワーカー数（デフォルト 5）。

        Returns:
            包括的なコンテキストレコードのリスト。
        """
        if not object_ids:
            return []

        # 単一オブジェクトの場合はシーケンシャル実行（オーバーヘッド回避）
        if len(object_ids) == 1:
            return self.comprehensive_expand(
                object_ids=object_ids,
                max_results=max_results,
                max_siblings=max_siblings,
            )

        # スレッドプールで並列実行
        # 各リレーションシップタイプを並列取得（オブジェクトごとではなく）
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # すべてのクエリを並列実行
            futures = {
                "object_info": executor.submit(self._get_object_info, object_ids),
                "outbound_deps": executor.submit(self._get_outbound_deps, object_ids),
                "inbound_deps": executor.submit(self._get_inbound_deps, object_ids),
                "groups": executor.submit(self._get_groups, object_ids),
                "siblings": executor.submit(self._get_siblings, object_ids, max_siblings),
                "slides": executor.submit(self._get_slides, object_ids),
            }

            # すべての結果を取得
            object_info = futures["object_info"].result()
            outbound_deps = futures["outbound_deps"].result()
            inbound_deps = futures["inbound_deps"].result()
            groups = futures["groups"].result()
            siblings = futures["siblings"].result()
            slides = futures["slides"].result()

        # 結果をマージ
        formatted_results: list[dict[str, Any]] = []
        for obj_id in object_ids:
            formatted_results.append({
                "object_id": obj_id,
                "object_text": object_info.get(obj_id, {}).get("object_text", ""),
                "object_role": object_info.get(obj_id, {}).get("object_role", ""),
                "outbound_deps": outbound_deps.get(obj_id, []),
                "inbound_deps": inbound_deps.get(obj_id, []),
                "groups": groups.get(obj_id, []),
                "siblings": siblings.get(obj_id, []),
                "slides": slides.get(obj_id, []),
            })

        # max_results の制限を適用する
        if max_results is not None and len(formatted_results) > max_results:
            formatted_results = formatted_results[:max_results]
            logger.warning(
                f"parallel_comprehensive_expand limited to {max_results} results "
                f"(total was {len(formatted_results)})"
            )

        return formatted_results
