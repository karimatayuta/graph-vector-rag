"""Neo4j グラフデータベースのベクトル/エンベディング操作."""

from __future__ import annotations

from typing import Any

from .connection import Neo4jConnection
from .crud import GenericCRUD


class VectorOperations:
    """ベクトルおよびエンベディング操作."""

    def __init__(self, connection: Neo4jConnection) -> None:
        """コネクションを使ってベクトル操作を初期化します.

        Args:
            connection: Neo4j コネクションインスタンス。
        """
        self._conn = connection
        self._crud = GenericCRUD(connection)

    def create_vector_index(self, dimension: int = 768) -> None:
        """Object ノードに HNSW ベクトルインデックスを作成します.

        Args:
            dimension: エンベディングの次元数（デフォルト 768、ruri-v3-310m 用）。
        """
        query = f"""
        CREATE VECTOR INDEX object_embedding IF NOT EXISTS
        FOR (o:Object)
        ON (o.embedding)
        OPTIONS {{
            indexConfig: {{
                `vector.dimensions`: {dimension},
                `vector.similarity_function`: 'cosine'
            }}
        }}
        """
        self._conn.execute_write(query)

    def drop_vector_index(self) -> None:
        """ベクトルインデックスが存在する場合に削除します."""
        query = "DROP INDEX object_embedding IF EXISTS"
        self._conn.execute_write(query)

    def update_object_embedding(
        self, object_id: str, embedding: list[float]
    ) -> dict[str, Any]:
        """オブジェクトのエンベディングベクトルを更新します.

        Args:
            object_id: 更新対象のオブジェクト ID。
            embedding: エンベディングベクトル。

        Returns:
            更新されたノードのデータ。
        """
        query = """
        MATCH (o:Object {id: $object_id})
        SET o.embedding = $embedding
        RETURN o
        """
        result = self._conn.execute_write(
            query, {"object_id": object_id, "embedding": embedding}
        )
        return result[0] if result else {}

    def bulk_update_object_embeddings(
        self, rows: list[dict[str, Any]]
    ) -> int:
        """UNWIND を使ってオブジェクトのエンベディングを一括更新します.

        Args:
            rows: {"object_id": str, "embedding": list[float]} のリスト。

        Returns:
            更新されたオブジェクトの件数。
        """
        if not rows:
            return 0

        query = """
        UNWIND $rows AS row
        MATCH (o:Object {id: row.object_id})
        SET o.embedding = row.embedding
        RETURN count(o) AS count
        """
        return self._crud._count_from_result(
            self._conn.execute_write(query, {"rows": rows})
        )

    def vector_search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        similarity_threshold: float = 0.0,
    ) -> list[dict[str, Any]]:
        """ベクトル類似度でオブジェクトを検索します.

        Args:
            query_embedding: クエリのエンベディングベクトル。
            top_k: 返却する結果の件数。
            similarity_threshold: 最小類似度スコア（0.0-1.0）。

        Returns:
            類似度スコア付きのマッチしたオブジェクトのリスト。
        """
        query = """
        CALL db.index.vector.queryNodes('object_embedding', $top_k, $embedding)
        YIELD node, score
        WHERE score >= $threshold
        RETURN node, score
        ORDER BY score DESC
        """
        return self._conn.execute_query(
            query,
            {
                "embedding": query_embedding,
                "top_k": top_k,
                "threshold": similarity_threshold,
            },
        )

    def get_objects_without_embedding(self) -> list[dict[str, Any]]:
        """テキストはあるがエンベディングがない全オブジェクトを取得します.

        Returns:
            エンベディング未設定のオブジェクトのリスト。
        """
        query = """
        MATCH (o:Object)
        WHERE o.text IS NOT NULL AND o.embedding IS NULL
        RETURN o
        """
        return self._conn.execute_query(query)

    def count_objects_with_embedding(self) -> int:
        """エンベディングを持つオブジェクトの数を返します.

        Returns:
            エンベディング設定済みのオブジェクト件数。
        """
        query = """
        MATCH (o:Object)
        WHERE o.embedding IS NOT NULL
        RETURN count(o) AS count
        """
        result = self._conn.execute_query(query)
        return result[0]["count"] if result else 0
