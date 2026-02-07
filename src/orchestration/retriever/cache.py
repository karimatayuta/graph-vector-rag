"""グラフ Retriever のクエリ結果キャッシュ Mixin."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import OrderedDict
from typing import Any

logger = logging.getLogger(__name__)


class QueryCacheMixin:
    """LRU エビクションと TTL によるクエリ結果キャッシュの Mixin."""

    DEFAULT_QUERY_CACHE_SIZE = 200
    DEFAULT_QUERY_CACHE_TTL = 300  # 5分（秒単位）

    def __init__(
        self,
        query_cache_size: int | None = None,
        query_cache_ttl: int | None = None,
    ) -> None:
        """キャッシュ設定を初期化します.

        Args:
            query_cache_size: キャッシュするクエリ結果の最大件数。
            query_cache_ttl: キャッシュエントリの有効期間（秒）。
        """
        self._query_cache_size = query_cache_size or self.DEFAULT_QUERY_CACHE_SIZE
        self._query_cache_ttl = query_cache_ttl or self.DEFAULT_QUERY_CACHE_TTL
        self._query_cache: OrderedDict[str, tuple[list[dict[str, Any]], float]] = OrderedDict()
        self._cache_hits = 0
        self._cache_misses = 0

    def _hash_query_params(self, params: dict[str, Any]) -> str:
        """クエリパラメータからキャッシュキーを生成します."""
        return hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()

    def _get_from_query_cache(self, cache_key: str) -> list[dict[str, Any]] | None:
        """キャッシュにクエリ結果が存在し有効期限内であれば取得します."""
        if cache_key in self._query_cache:
            results, timestamp = self._query_cache[cache_key]
            # 有効期限切れかどうかを確認する
            if time.time() - timestamp < self._query_cache_ttl:
                # 末尾に移動（最近使用済み）
                self._query_cache.move_to_end(cache_key)
                self._cache_hits += 1
                logger.debug(f"Query cache hit for key: {cache_key[:8]}...")
                return results
            else:
                # 期限切れのエントリを削除する
                del self._query_cache[cache_key]
        self._cache_misses += 1
        return None

    def _store_in_query_cache(self, cache_key: str, results: list[dict[str, Any]]) -> None:
        """LRU エビクション付きでクエリ結果をキャッシュに保存します."""
        self._query_cache[cache_key] = (results, time.time())
        # 末尾に移動（最近使用済み）
        self._query_cache.move_to_end(cache_key)
        # 容量を超えたら最古のエントリを排出する
        if len(self._query_cache) > self._query_cache_size:
            self._query_cache.popitem(last=False)

    def clear_query_cache(self) -> None:
        """キャッシュされた全クエリ結果をクリアします."""
        self._query_cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0
        logger.info("Query cache cleared")

    def get_cache_stats(self) -> dict[str, int | float]:
        """キャッシュの統計情報を取得します."""
        total_requests = self._cache_hits + self._cache_misses
        hit_rate = self._cache_hits / total_requests if total_requests > 0 else 0.0
        return {
            "size": len(self._query_cache),
            "max_size": self._query_cache_size,
            "ttl_seconds": self._query_cache_ttl,
            "hits": self._cache_hits,
            "misses": self._cache_misses,
            "hit_rate": hit_rate,
        }
