"""グラフ Retriever のベクトル検索操作."""

from __future__ import annotations

import logging
from typing import Any

from ...repository.graph_database.repository import GraphDBRepository
from ..path_tracer import PathTracer, SearchPath

logger = logging.getLogger(__name__)


class VectorSearchOperations:
    """セマンティック類似度検索のためのベクトル検索操作を提供します."""

    def __init__(
        self,
        repo: GraphDBRepository,
        tracer: PathTracer,
        embedder: "EmbeddingClient | None" = None,
    ) -> None:
        """ベクトル検索操作を初期化します.

        Args:
            repo: GraphDBRepository インスタンス。
            tracer: 検索経路を構築する PathTracer。
            embedder: エンベディング生成用の EmbeddingClient。
        """
        self._repo = repo
        self._tracer = tracer
        self._embedder = embedder

    def vector_search(
        self,
        query_text: str,
        top_k: int = 20,
        similarity_threshold: float = 0.5,
        get_from_cache=None,
        store_in_cache=None,
        hash_query_params=None,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """セマンティック類似度でオブジェクトを検索します.

        Args:
            query_text: 自然言語クエリ。
            top_k: 返す結果の件数。
            similarity_threshold: 最小類似度スコア（0.0〜1.0）。
            get_from_cache: キャッシュ取得関数（省略可）。
            store_in_cache: キャッシュ保存関数（省略可）。
            hash_query_params: キャッシュキー生成関数（省略可）。

        Returns:
            (結果リスト, 検索経路) のタプル。

        Raises:
            RuntimeError: EmbeddingClient が利用できない場合。
        """
        if self._embedder is None:
            raise RuntimeError(
                "Vector search is not enabled. "
                "Initialize retriever with enable_vector_search=True"
            )

        # キャッシュが提供されていれば確認する
        if hash_query_params and get_from_cache:
            cache_key = hash_query_params({
                "method": "vector_search",
                "query": query_text,
                "top_k": top_k,
                "threshold": similarity_threshold,
            })
            cached_results = get_from_cache(cache_key)
            if cached_results is not None:
                # キャッシュ結果の経路を再構築する
                self._tracer.start_trace(f"Vector Search (cached): '{query_text}'")
                for record in cached_results:
                    node = record.get("node", {})
                    score = record.get("score", 0.0)
                    node_id = node.get("id", "")
                    if node_id:
                        self._tracer.add_node(
                            node_id=node_id,
                            node_label="Object",
                            node_text=f"{node.get('text', '')} (score: {score:.3f})",
                            depth=0,
                        )
                return cached_results, self._tracer.end_trace(len(cached_results))

        # クエリのエンベディングを生成する
        query_embedding = self._embedder.embed(query_text)

        # トレースの説明を構築する
        trace_query = f"Vector Search: '{query_text}' (top_k={top_k}, threshold={similarity_threshold})"
        self._tracer.start_trace(trace_query)

        try:
            results = self._repo.vector_search(
                query_embedding=query_embedding,
                top_k=top_k,
                similarity_threshold=similarity_threshold,
            )

            # キャッシュが提供されていれば保存する
            if hash_query_params and store_in_cache:
                cache_key = hash_query_params({
                    "method": "vector_search",
                    "query": query_text,
                    "top_k": top_k,
                    "threshold": similarity_threshold,
                })
                store_in_cache(cache_key, results)

            # ベクトル結果から経路を構築する
            for record in results:
                node = record.get("node", {})
                score = record.get("score", 0.0)
                node_id = node.get("id", "")
                if node_id:
                    self._tracer.add_node(
                        node_id=node_id,
                        node_label="Object",
                        node_text=f"{node.get('text', '')} (score: {score:.3f})",
                        depth=0,
                    )

            return results, self._tracer.end_trace(len(results))

        except Exception as e:
            path = self._tracer.end_trace(0)
            path.cypher_query = f"ERROR: {e}\n{trace_query}"
            return [], path

    def vector_search_with_context(
        self,
        query_text: str,
        top_k: int = 20,
        similarity_threshold: float = 0.5,
        vector_search_func=None,
        comprehensive_expand_func=None,
    ) -> tuple[list[dict[str, Any]], "SearchPath"]:
        """ベクトル検索後にリレーションを展開して統合結果を返します.

        Args:
            query_text: 自然言語クエリ。
            top_k: ベクトル検索の結果件数。
            similarity_threshold: 最小類似度スコア。
            vector_search_func: ベクトル検索を実行する関数。
            comprehensive_expand_func: 包括的展開を実行する関数。

        Returns:
            (統合結果の辞書, 検索経路) のタプル。

        Raises:
            RuntimeError: 必要な関数が提供されていない場合。
        """
        if vector_search_func is None:
            raise RuntimeError("vector_search_func is required")
        if comprehensive_expand_func is None:
            raise RuntimeError("comprehensive_expand_func is required")

        trace_query = (
            f"Vector Search + Context: '{query_text}' "
            f"(top_k={top_k}, threshold={similarity_threshold})"
        )

        try:
            # ステップ 1: ベクトル検索
            vector_results, _ = vector_search_func(
                query_text, top_k=top_k, similarity_threshold=similarity_threshold
            )

            logger.info(f"Vector search completed: {len(vector_results)} results")

            # 内部の vector_search がトレーサー状態を消費するため、
            # ここで改めてトレースを開始する
            self._tracer.start_trace(trace_query)

            if not vector_results:
                combined: dict[str, Any] = {
                    "query": query_text,
                    "vector_results": [],
                    "comprehensive_context": [],
                    "mode": "vector",
                }
                return [combined], self._tracer.end_trace(0)

            # ベクトル結果をトレースに追加する
            for i, vr in enumerate(vector_results):
                node = vr.get("node", {})
                score = vr.get("score", 0.0)
                self._tracer.add_node(
                    node_id=node.get("id", f"v{i}"),
                    node_label="Object",
                    node_text=f"[Vector] {node.get('text', '')} (score: {score:.3f})",
                    depth=0,
                )

            # ステップ 2: オブジェクト ID を抽出する
            object_ids: list[str] = []
            for vr in vector_results:
                node = vr.get("node", {})
                obj_id = node.get("id") or node.get("object_id")
                if obj_id:
                    object_ids.append(str(obj_id))
            object_ids = list(dict.fromkeys(object_ids))

            logger.info(f"Extracted {len(object_ids)} object IDs: {object_ids}")

            if not object_ids:
                combined = {
                    "query": query_text,
                    "vector_results": vector_results,
                    "comprehensive_context": [],
                    "mode": "vector",
                }
                return [combined], self._tracer.end_trace(len(vector_results))

            # ステップ 3: 包括的展開（全リレーションシップを取得）
            comprehensive_context = comprehensive_expand_func(object_ids)
            logger.info(
                f"Comprehensive expand: {len(comprehensive_context)} records"
            )

            # 包括的結果をトレースに記録する
            self._tracer.trace_comprehensive_results(comprehensive_context)

            # ステップ 4: 結果を統合する
            combined = {
                "query": query_text,
                "vector_results": vector_results,
                "comprehensive_context": comprehensive_context,
                "mode": "vector",
            }

            total_count = len(vector_results) + len(comprehensive_context)
            return [combined], self._tracer.end_trace(total_count)

        except Exception as e:
            logger.error(f"Vector search with context failed: {e}")
            self._tracer.start_trace(trace_query)
            path = self._tracer.end_trace(0)
            path.cypher_query = f"ERROR: {e}\n{trace_query}"
            return [], path
