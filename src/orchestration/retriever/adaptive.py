"""グラフ Retriever の適応型検索操作."""

from __future__ import annotations

import logging
import time
from typing import Any

from ..path_tracer import PathTracer, SearchPath

logger = logging.getLogger(__name__)


class AdaptiveSearchOperations:
    """ベクトル検索 + グラフ展開 + LLM を組み合わせた高レベルの適応型検索を提供します."""

    def __init__(
        self,
        tracer: PathTracer,
        embedder: "EmbeddingClient | None" = None,
        llm_client: "LLMClient | None" = None,
    ) -> None:
        """適応型検索操作を初期化します.

        Args:
            tracer: 検索経路を構築する PathTracer。
            embedder: エンベディング生成用の EmbeddingClient。
            llm_client: フィルタリングと説明生成用の LLM クライアント。
        """
        self._tracer = tracer
        self._embedder = embedder
        self._llm_client = llm_client

    def adaptive_search(
        self,
        query_text: str,
        vector_top_k: int = 5,
        vector_search_func=None,
        comprehensive_expand_func=None,
        search_logger: Any | None = None,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """自動適応型検索: ベクトル検索 → 包括的展開 → LLM フィルタリング.

        このアプローチでは Few-shot の手動調整が不要です:
        1. ベクトル検索で関連オブジェクトを見つける
        2. 包括的展開で全リレーションシップを取得（フィルタリングなし）
        3. LLM がユーザーの質問に基づいてフィルタリング・説明する

        Args:
            query_text: 自然言語クエリ。
            vector_top_k: 使用するベクトル結果の件数。
            vector_search_func: ベクトル検索を実行する関数。
            comprehensive_expand_func: 包括的展開を実行する関数。
            search_logger: 詳細出力用のロガー（省略可）。

        Returns:
            (統合結果の辞書, 検索経路) のタプル。

        Raises:
            RuntimeError: ベクトル検索または LLM クライアントが有効でない場合。
        """
        if self._embedder is None:
            raise RuntimeError(
                "Vector search is not enabled. "
                "Initialize retriever with enable_vector_search=True"
            )

        if self._llm_client is None:
            raise RuntimeError(
                "LLM client is required for adaptive mode. "
                "Initialize retriever with llm_client parameter."
            )

        if vector_search_func is None:
            raise RuntimeError("vector_search_func is required")
        if comprehensive_expand_func is None:
            raise RuntimeError("comprehensive_expand_func is required")

        trace_query = f"Adaptive Search: '{query_text}'"
        self._tracer.start_trace(trace_query)

        overall_start = time.time()

        try:
            # ステップ 1: ベクトル検索
            if search_logger:
                search_logger.step_start(1, "ベクトル検索")

            step_start = time.time()
            vector_results, _ = vector_search_func(query_text, top_k=vector_top_k)
            step_time = (time.time() - step_start) * 1000

            logger.info(
                f"Vector search completed: {len(vector_results)} results in {step_time:.1f}ms"
            )
            if search_logger:
                search_logger.step_result("ベクトル検索完了", len(vector_results))
                search_logger.vector_results(vector_results)

            if not vector_results:
                combined = {
                    "query": query_text,
                    "vector_results": [],
                    "comprehensive_context": [],
                    "mode": "adaptive",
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
            if search_logger:
                search_logger.step_start(2, "オブジェクトID抽出")

            object_ids: list[str] = []
            for vr in vector_results:
                node = vr.get("node", {})
                obj_id = node.get("id") or node.get("object_id")
                if obj_id:
                    object_ids.append(str(obj_id))

            # 同一オブジェクトへの冗長な展開クエリを避けるため、
            # 初出順を保持しつつ重複を除去する
            object_ids = list(dict.fromkeys(object_ids))

            logger.info(f"Extracted {len(object_ids)} object IDs: {object_ids}")
            if search_logger:
                search_logger.step_result(
                    f"抽出ID: {object_ids[:3]}...", len(object_ids)
                )

            if not object_ids:
                combined = {
                    "query": query_text,
                    "vector_results": vector_results,
                    "comprehensive_context": [],
                    "mode": "adaptive",
                }
                return [combined], self._tracer.end_trace(len(vector_results))

            # ステップ 3: 包括的展開（全リレーションシップを取得）
            if search_logger:
                search_logger.step_start(3, "包括的グラフ展開")

            step_start = time.time()
            comprehensive_context = comprehensive_expand_func(object_ids)
            step_time = (time.time() - step_start) * 1000

            logger.info(
                f"Comprehensive expand: {len(comprehensive_context)} records in {step_time:.1f}ms"
            )
            if search_logger:
                search_logger.step_result("グラフ展開完了", len(comprehensive_context))

            # 包括的結果をトレースに記録する
            self._tracer.trace_comprehensive_results(comprehensive_context)

            # ステップ 4: 結果を統合する（LLM フィルタリングは回答生成時に実行）
            if search_logger:
                search_logger.step_start(4, "結果統合")

            combined = {
                "query": query_text,
                "vector_results": vector_results,
                "comprehensive_context": comprehensive_context,
                "mode": "adaptive",
            }

            total_time = (time.time() - overall_start) * 1000
            total_count = len(vector_results) + len(comprehensive_context)

            logger.info(
                f"Adaptive search completed: {total_count} total in {total_time:.1f}ms"
            )
            if search_logger:
                search_logger.summary(
                    len(vector_results),
                    len(comprehensive_context),
                    ["COMPREHENSIVE_EXPAND"],
                    total_time,
                )

            return [combined], self._tracer.end_trace(total_count)

        except Exception as e:
            logger.error(f"Adaptive search failed: {e}")
            path = self._tracer.end_trace(0)
            path.cypher_query = f"ERROR: {e}\n{trace_query}"
            return [], path
