"""Neo4j CRUD 操作のための Repository パターン.

このモジュールは、専門化された操作モジュールを合成する Facade を提供します。
コードベースをよりクリーンで保守しやすくするための設計です。
"""

from __future__ import annotations

from .connection import Neo4jConnection
from .crud import GenericCRUD
from .nodes import NodeOperations
from .edges import EdgeOperations
from .queries import QueryOperations
from .vectors import VectorOperations
from .schema import SchemaOperations


class GraphDBRepository:
    """グラフデータベース操作の Repository.

    このクラスは専門化された操作モジュールを合成する Facade として機能します:
    - GenericCRUD: 汎用ノード/エッジ CRUD 操作
    - NodeOperations: ノード固有の単体・バルク操作
    - EdgeOperations: エッジ固有の単体・バルク操作
    - QueryOperations: 高レベルクエリ操作
    - VectorOperations: ベクトル/エンベディング操作
    - SchemaOperations: スキーマ管理（制約、インデックス）
    """

    def __init__(self, connection: Neo4jConnection) -> None:
        """コネクションを使って Repository を初期化します.

        Args:
            connection: Neo4j コネクションインスタンス。
        """
        self._conn = connection
        self._crud = GenericCRUD(connection)
        self._nodes = NodeOperations(connection)
        self._edges = EdgeOperations(connection)
        self._queries = QueryOperations(connection)
        self._vectors = VectorOperations(connection)
        self._schema = SchemaOperations(connection)

    # 汎用 CRUD メソッド（GenericCRUD に委譲）
    def create_node(
        self,
        label: str,
        props: dict[str, Any],
        additional_labels: list[str] | None = None,
    ) -> dict[str, Any]:
        """汎用 CRUD インターフェースでノードを作成します."""
        return self._crud.create_node(label, props, additional_labels)

    def read_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """汎用 CRUD インターフェースでノードを読み取ります."""
        return self._crud.read_nodes(label, filters, limit)

    def update_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None,
        updates: dict[str, Any],
    ) -> int:
        """汎用 CRUD インターフェースでノードを更新します."""
        return self._crud.update_nodes(label, filters, updates)

    def delete_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None = None,
        detach: bool = True,
    ) -> int:
        """汎用 CRUD インターフェースでノードを削除します."""
        return self._crud.delete_nodes(label, filters, detach)

    def create_edge(
        self,
        rel_type: str,
        from_label: str,
        from_id: str,
        to_label: str,
        to_id: str,
        props: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """汎用 CRUD インターフェースでリレーションシップを作成します."""
        return self._crud.create_edge(rel_type, from_label, from_id, to_label, to_id, props)

    def read_edges(
        self,
        rel_type: str | None = None,
        from_filters: dict[str, Any] | None = None,
        to_filters: dict[str, Any] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """汎用 CRUD インターフェースでリレーションシップを読み取ります."""
        return self._crud.read_edges(rel_type, from_filters, to_filters, limit)

    def update_edges(
        self,
        rel_type: str,
        from_filters: dict[str, Any] | None,
        to_filters: dict[str, Any] | None,
        updates: dict[str, Any],
    ) -> int:
        """汎用 CRUD インターフェースでリレーションシップを更新します."""
        return self._crud.update_edges(rel_type, from_filters, to_filters, updates)

    def delete_edges(
        self,
        rel_type: str,
        from_filters: dict[str, Any] | None = None,
        to_filters: dict[str, Any] | None = None,
    ) -> int:
        """汎用 CRUD インターフェースでリレーションシップを削除します."""
        return self._crud.delete_edges(rel_type, from_filters, to_filters)

    # スキーマ操作（SchemaOperations に委譲）
    def ensure_constraints(self) -> None:
        """全プライマリノードラベルに対するユニーク制約を確保します."""
        return self._schema.ensure_constraints()

    def ensure_fulltext_indexes(self) -> None:
        """効率的なテキスト検索のための fulltext インデックスを確保します."""
        return self._schema.ensure_fulltext_indexes()

    # ノード操作（NodeOperations に委譲）
    def bulk_upsert_slides(self, slides):
        """Slide ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_slides(slides)

    def bulk_upsert_groups(self, groups):
        """Group ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_groups(groups)

    def bulk_upsert_objects(self, objects):
        """Object ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_objects(objects)

    def bulk_upsert_facts(self, facts):
        """Fact ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_facts(facts)

    def bulk_upsert_definitions(self, definitions):
        """Definition ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_definitions(definitions)

    def bulk_upsert_actions(self, actions):
        """Action ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_actions(actions)

    def bulk_upsert_comparisons(self, comparisons):
        """Comparison ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_comparisons(comparisons)

    def bulk_upsert_insights(self, insights):
        """Insight ノードを一括 upsert します."""
        return self._nodes.bulk_upsert_insights(insights)

    def create_slide(self, slide):
        """Slide ノードを作成します."""
        return self._nodes.create_slide(slide)

    def create_group(self, group):
        """Group ノードを作成します."""
        return self._nodes.create_group(group)

    def create_object(self, obj):
        """Object ノードを作成します."""
        return self._nodes.create_object(obj)

    def create_fact(self, fact):
        """Fact ノードを作成します."""
        return self._nodes.create_fact(fact)

    def create_definition(self, definition):
        """Definition ノードを作成します."""
        return self._nodes.create_definition(definition)

    def create_action(self, action):
        """Action ノードを作成します."""
        return self._nodes.create_action(action)

    def create_comparison(self, comparison):
        """Comparison ノードを作成します."""
        return self._nodes.create_comparison(comparison)

    def create_insight(self, insight):
        """Insight ノードを作成します."""
        return self._nodes.create_insight(insight)

    # エッジ操作（EdgeOperations に委譲）
    def bulk_upsert_has_group(self, edges):
        """HAS_GROUP リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_has_group(edges)

    def bulk_upsert_member_of(self, edges):
        """MEMBER_OF リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_member_of(edges)

    def bulk_upsert_on_slide(self, edges):
        """ON_SLIDE リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_on_slide(edges)

    def bulk_upsert_parent_of(self, edges):
        """PARENT_OF リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_parent_of(edges)

    def bulk_upsert_depends_on(self, edges):
        """DEPENDS_ON リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_depends_on(edges)

    def bulk_upsert_connects(self, edges):
        """CONNECTS リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_connects(edges)

    def bulk_upsert_group_depends_on(self, edges):
        """GROUP_DEPENDS_ON リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_group_depends_on(edges)

    def bulk_upsert_contains_slide(self, edges):
        """CONTAINS_SLIDE リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_contains_slide(edges)

    def bulk_upsert_child_group_of(self, edges):
        """CHILD_GROUP_OF リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_child_group_of(edges)

    def bulk_upsert_mentions(self, edges):
        """MENTIONS リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_mentions(edges)

    def bulk_upsert_evidence_for(self, edges):
        """EVIDENCE_FOR リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_evidence_for(edges)

    def bulk_upsert_depends_on_action(self, edges):
        """DEPENDS_ON_ACTION リレーションシップを一括 upsert します."""
        return self._edges.bulk_upsert_depends_on_action(edges)

    def create_has_group(self, edge):
        """HAS_GROUP リレーションシップを作成します."""
        return self._edges.create_has_group(edge)

    def create_member_of(self, edge):
        """MEMBER_OF リレーションシップを作成します."""
        return self._edges.create_member_of(edge)

    def create_on_slide(self, edge):
        """ON_SLIDE リレーションシップを作成します."""
        return self._edges.create_on_slide(edge)

    def create_depends_on(self, edge):
        """DEPENDS_ON リレーションシップを作成します."""
        return self._edges.create_depends_on(edge)

    def create_connects(self, edge):
        """CONNECTS リレーションシップを作成します."""
        return self._edges.create_connects(edge)

    def create_group_depends_on(self, edge):
        """GROUP_DEPENDS_ON リレーションシップを作成します."""
        return self._edges.create_group_depends_on(edge)

    def create_parent_of(self, edge):
        """PARENT_OF リレーションシップを作成します."""
        return self._edges.create_parent_of(edge)

    def create_mentions(self, edge):
        """MENTIONS リレーションシップを作成します."""
        return self._edges.create_mentions(edge)

    def create_evidence_for(self, edge):
        """EVIDENCE_FOR リレーションシップを作成します."""
        return self._edges.create_evidence_for(edge)

    def create_depends_on_action(self, edge):
        """DEPENDS_ON_ACTION リレーションシップを作成します."""
        return self._edges.create_depends_on_action(edge)

    # クエリ操作（QueryOperations に委譲）
    def find_objects_depending_on(self, target_id: str) -> list[dict[str, Any]]:
        """指定されたターゲットオブジェクトに依存する全オブジェクトを検索します."""
        return self._queries.find_objects_depending_on(target_id)

    def find_objects_depending_on_by_text(self, text: str, use_fulltext: bool = True) -> list[dict[str, Any]]:
        """指定テキストを含むオブジェクトに依存するオブジェクトを検索します."""
        return self._queries.find_objects_depending_on_by_text(text, use_fulltext)

    def find_group_members(self, group_id: str) -> list[dict[str, Any]]:
        """グループの全メンバーを検索します."""
        return self._queries.find_group_members(group_id)

    def search_objects(self, search_term: str, use_fulltext: bool = True) -> list[dict[str, Any]]:
        """テキスト内容でオブジェクトを検索します."""
        return self._queries.search_objects(search_term, use_fulltext)

    def search_objects_fulltext(self, search_term: str) -> list[dict[str, Any]]:
        """fulltext インデックスでオブジェクトを検索します."""
        return self._queries.search_objects_fulltext(search_term)

    def get_all_nodes(self) -> list[dict[str, Any]]:
        """データベース内の全ノードを取得します."""
        return self._queries.get_all_nodes()

    def get_all_relationships(self) -> list[dict[str, Any]]:
        """データベース内の全リレーションシップを取得します."""
        return self._queries.get_all_relationships()

    def count_nodes_by_primary_label(self) -> list[dict[str, Any]]:
        """プライマリラベルごとにノード数を集計します."""
        return self._queries.count_nodes_by_primary_label()

    def count_objects_with_text(self) -> int:
        """テキスト内容を持つ Object ノードの数を返します."""
        return self._queries.count_objects_with_text()

    # ベクトル操作（VectorOperations に委譲）
    def create_vector_index(self, dimension: int = 768) -> None:
        """Object ノードに HNSW ベクトルインデックスを作成します."""
        return self._vectors.create_vector_index(dimension)

    def drop_vector_index(self) -> None:
        """ベクトルインデックスが存在する場合に削除します."""
        return self._vectors.drop_vector_index()

    def update_object_embedding(self, object_id: str, embedding: list[float]) -> dict[str, Any]:
        """オブジェクトのエンベディングベクトルを更新します."""
        return self._vectors.update_object_embedding(object_id, embedding)

    def bulk_update_object_embeddings(self, rows: list[dict[str, Any]]) -> int:
        """オブジェクトのエンベディングを一括更新します."""
        return self._vectors.bulk_update_object_embeddings(rows)

    def vector_search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        similarity_threshold: float = 0.0,
    ) -> list[dict[str, Any]]:
        """ベクトル類似度でオブジェクトを検索します."""
        return self._vectors.vector_search(query_embedding, top_k, similarity_threshold)

    def get_objects_without_embedding(self) -> list[dict[str, Any]]:
        """テキストはあるがエンベディングがない全オブジェクトを取得します."""
        return self._vectors.get_objects_without_embedding()

    def count_objects_with_embedding(self) -> int:
        """エンベディングを持つオブジェクトの数を返します."""
        return self._vectors.count_objects_with_embedding()


# 移行期間中の既存呼び出し元との後方互換性のためのクラス名エイリアス
GraphRepository = GraphDBRepository

# 利便性のための型エイリアス
from typing import Any
