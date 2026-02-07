"""Tests for QueryCacheMixin behavior."""

from __future__ import annotations

import time

from src.orchestration.retriever.cache import QueryCacheMixin


class _CacheUser(QueryCacheMixin):
    def __init__(self, size: int = 2, ttl: int = 60) -> None:
        super().__init__(query_cache_size=size, query_cache_ttl=ttl)


def test_hash_query_params_is_stable_for_same_payload() -> None:
    cache = _CacheUser()

    key1 = cache._hash_query_params({"a": 1, "b": 2})
    key2 = cache._hash_query_params({"b": 2, "a": 1})

    assert key1 == key2


def test_cache_get_store_and_stats_tracking() -> None:
    cache = _CacheUser(size=2, ttl=60)

    cache._store_in_query_cache("k1", [{"x": 1}])
    assert cache._get_from_query_cache("k1") == [{"x": 1}]
    assert cache._get_from_query_cache("missing") is None

    stats = cache.get_cache_stats()
    assert stats["size"] == 1
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == 0.5


def test_cache_evicts_lru_when_capacity_exceeded() -> None:
    cache = _CacheUser(size=2, ttl=60)

    cache._store_in_query_cache("k1", [{"v": 1}])
    cache._store_in_query_cache("k2", [{"v": 2}])
    cache._get_from_query_cache("k1")  # make k1 most-recently-used
    cache._store_in_query_cache("k3", [{"v": 3}])

    assert "k2" not in cache._query_cache
    assert "k1" in cache._query_cache
    assert "k3" in cache._query_cache


def test_cache_removes_expired_entries_and_clear_resets_counters(monkeypatch) -> None:
    cache = _CacheUser(size=2, ttl=1)

    base_time = 1_000.0
    monkeypatch.setattr(time, "time", lambda: base_time)
    cache._store_in_query_cache("k1", [{"x": 1}])

    monkeypatch.setattr(time, "time", lambda: base_time + 2.0)
    assert cache._get_from_query_cache("k1") is None
    assert "k1" not in cache._query_cache

    cache.clear_query_cache()
    stats = cache.get_cache_stats()
    assert stats["size"] == 0
    assert stats["hits"] == 0
    assert stats["misses"] == 0
