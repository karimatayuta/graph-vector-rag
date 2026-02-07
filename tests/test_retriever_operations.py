"""retriever 操作モジュール (vector/adaptive) のテスト."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from src.orchestration.path_tracer import PathTracer
from src.orchestration.retriever.adaptive import AdaptiveSearchOperations
from src.orchestration.retriever.vector import VectorSearchOperations


class _FakeEmbedder:
    def __init__(self, value: list[float] | None = None) -> None:
        self.value = value or [0.1, 0.2]
        self.calls: list[str] = []

    def embed(self, text: str) -> list[float]:
        self.calls.append(text)
        return self.value


class _FakeRepo:
    def __init__(self, *, results: list[dict[str, Any]] | None = None, error: Exception | None = None) -> None:
        self.results = results or []
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def vector_search(
        self,
        query_embedding: list[float],
        top_k: int,
        similarity_threshold: float,
    ) -> list[dict[str, Any]]:
        self.calls.append(
            {
                "query_embedding": query_embedding,
                "top_k": top_k,
                "similarity_threshold": similarity_threshold,
            }
        )
        if self.error is not None:
            raise self.error
        return self.results


@dataclass
class _Cache:
    value: list[dict[str, Any]] | None

    def __post_init__(self) -> None:
        self.get_calls: list[str] = []
        self.set_calls: list[tuple[str, list[dict[str, Any]]]] = []

    def get(self, key: str) -> list[dict[str, Any]] | None:
        self.get_calls.append(key)
        return self.value

    def set(self, key: str, value: list[dict[str, Any]]) -> None:
        self.set_calls.append((key, value))


class _NoOpLLM:
    pass


def _hash(params: dict[str, Any]) -> str:
    return f"{params['method']}:{params['query']}:{params['top_k']}:{params['threshold']}"


def test_vector_search_raises_when_embedder_is_missing() -> None:
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=None)  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="Vector search is not enabled"):
        ops.vector_search("query")


def test_vector_search_returns_cached_results_without_repo_call() -> None:
    cached = [{"node": {"id": "obj-1", "text": "cached"}, "score": 0.9}]
    cache = _Cache(value=cached)
    repo = _FakeRepo(results=[{"node": {"id": "obj-x"}, "score": 0.1}])
    ops = VectorSearchOperations(repo, PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]

    results, path = ops.vector_search(
        "cached query",
        top_k=3,
        similarity_threshold=0.6,
        get_from_cache=cache.get,
        store_in_cache=cache.set,
        hash_query_params=_hash,
    )

    assert results == cached
    assert repo.calls == []
    assert path.result_count == 1
    assert path.steps[0].node_id == "obj-1"


def test_vector_search_stores_results_after_cache_miss() -> None:
    live = [{"node": {"id": "obj-2", "text": "live"}, "score": 0.7}]
    cache = _Cache(value=None)
    repo = _FakeRepo(results=live)
    embedder = _FakeEmbedder([0.3, 0.4])
    ops = VectorSearchOperations(repo, PathTracer(), embedder=embedder)  # type: ignore[arg-type]

    results, path = ops.vector_search(
        "fresh query",
        top_k=4,
        similarity_threshold=0.55,
        get_from_cache=cache.get,
        store_in_cache=cache.set,
        hash_query_params=_hash,
    )

    assert results == live
    assert embedder.calls == ["fresh query"]
    assert repo.calls[0]["top_k"] == 4
    assert repo.calls[0]["similarity_threshold"] == 0.55
    assert cache.set_calls and cache.set_calls[0][1] == live
    assert path.result_count == 1


def test_vector_search_returns_empty_results_with_error_trace_when_repo_fails() -> None:
    ops = VectorSearchOperations(
        _FakeRepo(error=ValueError("boom")),
        PathTracer(),
        embedder=_FakeEmbedder(),
    )  # type: ignore[arg-type]

    results, path = ops.vector_search("query")

    assert results == []
    assert "ERROR: boom" in path.cypher_query
    assert path.result_count == 0


def test_adaptive_search_requires_embedder() -> None:
    ops = AdaptiveSearchOperations(PathTracer(), embedder=None, llm_client=_NoOpLLM())

    with pytest.raises(RuntimeError, match="Vector search is not enabled"):
        ops.adaptive_search("query", vector_search_func=lambda *_a, **_k: ([], None), comprehensive_expand_func=lambda _ids: [])


def test_adaptive_search_returns_empty_when_vector_has_no_hits() -> None:
    ops = AdaptiveSearchOperations(PathTracer(), embedder=_FakeEmbedder(), llm_client=_NoOpLLM())

    results, path = ops.adaptive_search(
        "q",
        vector_search_func=lambda *_a, **_k: ([], None),
        comprehensive_expand_func=lambda _ids: [],
    )

    assert len(results) == 1
    assert results[0]["mode"] == "adaptive"
    assert results[0]["vector_results"] == []
    assert results[0]["comprehensive_context"] == []
    assert path.result_count == 0


def test_adaptive_search_deduplicates_object_ids_before_expand() -> None:
    ops = AdaptiveSearchOperations(PathTracer(), embedder=_FakeEmbedder(), llm_client=_NoOpLLM())
    captured_ids: list[str] = []

    def _vector(_query: str, top_k: int = 5) -> tuple[list[dict[str, Any]], object]:
        return (
            [
                {"node": {"id": "s01-obj-001", "text": "a"}, "score": 0.9},
                {"node": {"object_id": "s01-obj-001", "text": "a2"}, "score": 0.8},
                {"node": {"id": "s01-obj-002", "text": "b"}, "score": 0.7},
            ],
            object(),
        )

    def _expand(object_ids: list[str]) -> list[dict[str, Any]]:
        captured_ids.extend(object_ids)
        return [{"object_id": object_ids[0], "outbound_deps": [], "inbound_deps": []}]

    results, _ = ops.adaptive_search(
        "dedupe",
        vector_search_func=_vector,
        comprehensive_expand_func=_expand,
    )

    assert captured_ids == ["s01-obj-001", "s01-obj-002"]
    assert results[0]["mode"] == "adaptive"


def test_adaptive_search_returns_error_path_on_exception() -> None:
    ops = AdaptiveSearchOperations(PathTracer(), embedder=_FakeEmbedder(), llm_client=_NoOpLLM())

    results, path = ops.adaptive_search(
        "fail",
        vector_search_func=lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("vector failed")),
        comprehensive_expand_func=lambda _ids: [],
    )

    assert results == []
    assert "ERROR: vector failed" in path.cypher_query


# --- vector_search_with_context tests ---


def test_vector_search_with_context_chains_vector_and_expand() -> None:
    """ベクトル検索 → ID抽出 → comprehensive_expand の一連の流れを検証する。"""
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]
    captured_ids: list[str] = []

    def _vector(query: str, top_k: int = 20, similarity_threshold: float = 0.5) -> tuple[list[dict[str, Any]], object]:
        return (
            [
                {"node": {"id": "obj-1", "text": "Alpha"}, "score": 0.9},
                {"node": {"id": "obj-2", "text": "Beta"}, "score": 0.8},
            ],
            object(),
        )

    def _expand(object_ids: list[str]) -> list[dict[str, Any]]:
        captured_ids.extend(object_ids)
        return [
            {
                "object_id": "obj-1",
                "object_text": "Alpha",
                "outbound_deps": [{"target_id": "obj-3", "target_text": "Gamma", "type": "cause_effect"}],
                "inbound_deps": [],
            }
        ]

    results, path = ops.vector_search_with_context(
        "test query",
        vector_search_func=_vector,
        comprehensive_expand_func=_expand,
    )

    assert len(results) == 1
    assert results[0]["mode"] == "vector"
    assert len(results[0]["vector_results"]) == 2
    assert len(results[0]["comprehensive_context"]) == 1
    assert captured_ids == ["obj-1", "obj-2"]
    assert path.result_count == 3  # 2 vector + 1 context


def test_vector_search_with_context_returns_empty_when_no_vector_hits() -> None:
    """ベクトル検索が0件の場合、空の統合結果を返す。"""
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]
    expand_called = False

    def _expand(object_ids: list[str]) -> list[dict[str, Any]]:
        nonlocal expand_called
        expand_called = True
        return []

    results, path = ops.vector_search_with_context(
        "empty",
        vector_search_func=lambda *_a, **_k: ([], None),
        comprehensive_expand_func=_expand,
    )

    assert len(results) == 1
    assert results[0]["mode"] == "vector"
    assert results[0]["vector_results"] == []
    assert results[0]["comprehensive_context"] == []
    assert path.result_count == 0
    assert not expand_called


def test_vector_search_with_context_deduplicates_ids() -> None:
    """重複IDが排除されてcomprehensive_expandに渡される。"""
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]
    captured_ids: list[str] = []

    def _vector(query: str, top_k: int = 20, similarity_threshold: float = 0.5) -> tuple[list[dict[str, Any]], object]:
        return (
            [
                {"node": {"id": "obj-1", "text": "A"}, "score": 0.9},
                {"node": {"id": "obj-1", "text": "A dup"}, "score": 0.85},
                {"node": {"id": "obj-2", "text": "B"}, "score": 0.7},
            ],
            object(),
        )

    def _expand(object_ids: list[str]) -> list[dict[str, Any]]:
        captured_ids.extend(object_ids)
        return []

    ops.vector_search_with_context(
        "dedupe",
        vector_search_func=_vector,
        comprehensive_expand_func=_expand,
    )

    assert captured_ids == ["obj-1", "obj-2"]


def test_vector_search_with_context_traces_nodes_and_relationships() -> None:
    """SearchPathにdepth=0のノードとdepth=1のリレーションが含まれる。"""
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]

    def _vector(query: str, top_k: int = 20, similarity_threshold: float = 0.5) -> tuple[list[dict[str, Any]], object]:
        return ([{"node": {"id": "obj-1", "text": "X"}, "score": 0.9}], object())

    def _expand(object_ids: list[str]) -> list[dict[str, Any]]:
        return [
            {
                "object_id": "obj-1",
                "object_text": "X",
                "outbound_deps": [{"target_id": "obj-2", "target_text": "Y", "type": "input_output"}],
                "inbound_deps": [{"source_id": "obj-3", "source_text": "Z", "type": "cause_effect"}],
            }
        ]

    _, path = ops.vector_search_with_context(
        "trace",
        vector_search_func=_vector,
        comprehensive_expand_func=_expand,
    )

    depth_0 = [s for s in path.steps if s.depth == 0]
    depth_1 = [s for s in path.steps if s.depth == 1]
    assert len(depth_0) == 1
    assert depth_0[0].node_id == "obj-1"
    assert len(depth_1) == 2


def test_vector_search_with_context_error_returns_empty_and_error_path() -> None:
    """例外発生時は空結果とエラーパスを返す。"""
    ops = VectorSearchOperations(_FakeRepo(), PathTracer(), embedder=_FakeEmbedder())  # type: ignore[arg-type]

    results, path = ops.vector_search_with_context(
        "fail",
        vector_search_func=lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("boom")),
        comprehensive_expand_func=lambda _ids: [],
    )

    assert results == []
    assert "ERROR: boom" in path.cypher_query
