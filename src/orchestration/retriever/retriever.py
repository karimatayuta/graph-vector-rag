"""検索実行と経路構築を行うグラフ Retriever.

各種の検索操作モジュールを合成するファサードを提供し、
保守性の高いコードベースを実現します。
"""

from __future__ import annotations

from typing import Any

from ...config import get_settings
from ...repository.graph_database.connection import Neo4jConnection
from ...repository.graph_database.repository import GraphDBRepository
from ..path_tracer import PathTracer, SearchPath
from .cache import QueryCacheMixin
from .basic import BasicSearchOperations
from .vector import VectorSearchOperations
from .context import ContextExpansionOperations
from .adaptive import AdaptiveSearchOperations

class GraphRetriever(QueryCacheMixin):
    """グラフデータベースからデータを検索します.

    このクラスは、専門化された操作モジュールを合成するファサードとして機能します:
    - QueryCacheMixin: LRU エビクションと TTL によるクエリ結果キャッシュ
    - BasicSearchOperations: 基本検索操作（find_dependents, search_objects, get_group_members）
    - VectorSearchOperations: セマンティック類似度検索
    - ContextExpansionOperations: グラフ展開操作
    - AdaptiveSearchOperations: 高レベルの適応型検索オーケストレーション
    """

    def __init__(
        self,
        connection: Neo4jConnection,
        enable_vector_search: bool = False,
        llm_client: "LLMClient | None" = None,
        query_cache_size: int | None = None,
        query_cache_ttl: int | None = None,
    ) -> None:
        """Retriever を初期化します.

        Args:
            connection: Neo4j 接続インスタンス。
            enable_vector_search: ベクトル検索機能を有効にするかどうか。
            llm_client: LLM クライアント（省略可）。
            query_cache_size: キャッシュするクエリ結果の最大件数。
            query_cache_ttl: キャッシュエントリの有効期間（秒）。
        """
        retriever_settings = get_settings().retriever
        query_cache_size = query_cache_size or retriever_settings.query_cache_size
        query_cache_ttl = query_cache_ttl or retriever_settings.query_cache_ttl_seconds

        # キャッシュ Mixin を初期化
        super().__init__(query_cache_size, query_cache_ttl)

        self._conn = connection
        self._repo = GraphDBRepository(connection)
        self._tracer = PathTracer()
        self._embedder: "EmbeddingClient | None" = None
        self._llm_client: "LLMClient | None" = llm_client
        self._vector_search_enabled = enable_vector_search
        self._default_vector_top_k = retriever_settings.vector_top_k
        self._default_similarity_threshold = retriever_settings.vector_similarity_threshold
        self._default_adaptive_vector_top_k = retriever_settings.adaptive_vector_top_k
        self._parallel_execution = retriever_settings.parallel_execution
        self._max_workers = retriever_settings.max_workers
        self._parallel_threshold = retriever_settings.parallel_threshold

        # 操作モジュールを初期化
        self._basic_search = BasicSearchOperations(connection, self._tracer)
        self._context_expander = ContextExpansionOperations(connection, self._tracer)
        self._vector_search: VectorSearchOperations | None = None
        self._adaptive_search: AdaptiveSearchOperations | None = None

        if enable_vector_search:
            # 起動時の遅い torch 読み込みを避けるため遅延インポート
            from ...repository.embedding.client import EmbeddingClient

            self._embedder = EmbeddingClient()
            self._vector_search = VectorSearchOperations(self._repo, self._tracer, self._embedder)

        if llm_client is not None:
            self._adaptive_search = AdaptiveSearchOperations(self._tracer, self._embedder, llm_client)

    # 基本検索メソッド（BasicSearchOperations に委譲）
    def find_dependents(
        self, target_text: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """指定テキストを含むオブジェクトに依存する全オブジェクトを検索します."""
        return self._basic_search.find_dependents(target_text)

    def search_objects(
        self, search_term: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """テキスト内容でオブジェクトを検索します."""
        return self._basic_search.search_objects(search_term)

    def get_group_members(
        self, group_name: str
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """グループの全メンバーを取得します."""
        return self._basic_search.get_group_members(group_name)

    # ベクトル検索メソッド（VectorSearchOperations に委譲）
    def vector_search(
        self,
        query_text: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """セマンティック類似度でオブジェクトを検索します."""
        resolved_top_k = self._default_vector_top_k if top_k is None else top_k
        resolved_similarity_threshold = (
            self._default_similarity_threshold
            if similarity_threshold is None
            else similarity_threshold
        )
        if self._vector_search is None:
            raise RuntimeError(
                "Vector search is not enabled. "
                "Initialize retriever with enable_vector_search=True"
            )
        return self._vector_search.vector_search(
            query_text,
            resolved_top_k,
            resolved_similarity_threshold,
            self._get_from_query_cache,
            self._store_in_query_cache,
            self._hash_query_params,
        )

    def vector_search_with_context(
        self,
        query_text: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """ベクトル検索後にリレーションを展開して統合結果を返します."""
        resolved_top_k = self._default_vector_top_k if top_k is None else top_k
        resolved_similarity_threshold = (
            self._default_similarity_threshold
            if similarity_threshold is None
            else similarity_threshold
        )
        if self._vector_search is None:
            raise RuntimeError(
                "Vector search is not enabled. "
                "Initialize retriever with enable_vector_search=True"
            )
        return self._vector_search.vector_search_with_context(
            query_text,
            resolved_top_k,
            resolved_similarity_threshold,
            self.vector_search,
            self.comprehensive_expand,
        )

    # コンテキスト展開メソッド（ContextExpansionOperations に委譲）
    def expand_context(
        self,
        object_ids: list[str],
        include_groups: bool = True,
        include_dependencies: bool = True,
        dependency_hops: int = 2,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """指定オブジェクト ID を起点にグラフ走査でコンテキストを展開します."""
        return self._context_expander.expand_context(
            object_ids,
            include_groups,
            include_dependencies,
            dependency_hops,
        )

    def comprehensive_expand(
        self,
        object_ids: list[str],
        max_results: int | None = None,
        max_siblings: int = 10,
        use_parallel: bool | None = None,
    ) -> list[dict[str, Any]]:
        """フィルタリングなしでオブジェクトの全リレーションシップを取得します.

        Args:
            object_ids: 展開起点のオブジェクト ID リスト。
            max_results: 返す結果の最大件数（None で無制限）。
            max_siblings: オブジェクトごとに返す兄弟ノードの最大数（デフォルト 10）。
            use_parallel: 並列実行を使用するかどうか。None の場合は設定値を使用。

        Returns:
            包括的なコンテキストレコードのリスト。
        """
        # 並列実行が有効かつ閾値を超えている場合は並列実行
        should_use_parallel = use_parallel if use_parallel is not None else self._parallel_execution
        if should_use_parallel and len(object_ids) >= self._parallel_threshold:
            return self._context_expander.parallel_comprehensive_expand(
                object_ids,
                max_results,
                max_siblings,
                self._max_workers,
            )
        return self._context_expander.comprehensive_expand(
            object_ids,
            max_results,
            max_siblings,
        )

    # 適応型検索メソッド（AdaptiveSearchOperations に委譲）
    def adaptive_search(
        self,
        query_text: str,
        vector_top_k: int | None = None,
        search_logger: Any | None = None,
    ) -> tuple[list[dict[str, Any]], SearchPath]:
        """自動適応型検索: ベクトル検索 → 包括的展開 → LLM フィルタリング."""
        resolved_vector_top_k = (
            self._default_adaptive_vector_top_k if vector_top_k is None else vector_top_k
        )
        if self._adaptive_search is None:
            raise RuntimeError(
                "LLM client is required for adaptive mode. "
                "Initialize retriever with llm_client parameter."
            )
        return self._adaptive_search.adaptive_search(
            query_text,
            resolved_vector_top_k,
            self.vector_search,
            self.comprehensive_expand,
            search_logger,
        )
