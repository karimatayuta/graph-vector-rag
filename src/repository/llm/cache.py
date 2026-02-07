"""LLMクライアント向けキャッシュユーティリティ."""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict

from .contracts import ChatMessage


class LLMCache:
    """TTL付きLRUキャッシュによるLLMレスポンスのキャッシング.

    このクラスは、LLMレスポンスをメモリ内にキャッシュし、
    最大サイズを超えた場合はLRU（最も長く使われていないもの）から順に削除します。
    各エントリにはTTL（有効期限）が設定されており、期限切れのエントリは自動的に無効化されます。
    """

    DEFAULT_CACHE_SIZE: int = 500
    DEFAULT_CACHE_TTL: int = 3600  # 1時間（秒単位）

    def __init__(
        self,
        cache_size: int | None = None,
        cache_ttl: int | None = None,
    ) -> None:
        """LLMキャッシュを初期化する。

        Args:
            cache_size: キャッシュするレスポンスの最大数。
            cache_ttl: キャッシュエントリの有効期限（秒単位）。
        """
        self._cache_size = cache_size or self.DEFAULT_CACHE_SIZE
        self._cache_ttl = cache_ttl or self.DEFAULT_CACHE_TTL
        self._cache: OrderedDict[str, tuple[str, float]] = OrderedDict()  # key -> (レスポンス, タイムスタンプ)
        self._cache_hits = 0
        self._cache_misses = 0

    def hash_messages(
        self,
        messages: list[ChatMessage] | list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """メッセージとパラメータからキャッシュキーを生成する。"""
        # 一貫したハッシュ生成のためにメッセージを正規化
        normalized = []
        for msg in messages:
            if isinstance(msg, dict):
                normalized.append({"role": msg["role"], "content": msg["content"]})
            else:
                normalized.append(msg)

        cache_input = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": normalized,
        }
        return hashlib.md5(json.dumps(cache_input, sort_keys=True).encode()).hexdigest()

    def get_from_cache(self, cache_key: str) -> str | None:
        """キャッシュからレスポンスを取得する（存在し、期限内の場合）。"""
        if cache_key in self._cache:
            response, timestamp = self._cache[cache_key]
            # 期限切れかどうかを確認
            if time.time() - timestamp < self._cache_ttl:
                # 末尾に移動（最近使用済みとしてマーク）
                self._cache.move_to_end(cache_key)
                self._cache_hits += 1
                return response
            else:
                # 期限切れエントリを削除
                del self._cache[cache_key]
        self._cache_misses += 1
        return None

    def store_in_cache(self, cache_key: str, response: str) -> None:
        """LRU方式でレスポンスをキャッシュに保存する。"""
        self._cache[cache_key] = (response, time.time())
        # 末尾に移動（最近使用済みとしてマーク）
        self._cache.move_to_end(cache_key)
        # 容量超過時に最も古いエントリを削除
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)

    def clear_cache(self) -> None:
        """キャッシュされたLLMレスポンスをすべてクリアする。"""
        self._cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0

    def get_cache_stats(self) -> dict[str, int | float]:
        """キャッシュの統計情報を取得する。"""
        total_requests = self._cache_hits + self._cache_misses
        hit_rate = self._cache_hits / total_requests if total_requests > 0 else 0.0
        return {
            "size": len(self._cache),
            "max_size": self._cache_size,
            "ttl_seconds": self._cache_ttl,
            "hits": self._cache_hits,
            "misses": self._cache_misses,
            "hit_rate": hit_rate,
        }
