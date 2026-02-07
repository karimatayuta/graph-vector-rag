"""AnswerGenerator の動作テスト."""

from __future__ import annotations

from typing import Any

from src.orchestration.answer_generator import AnswerGenerator
from src.orchestration.path_tracer import SearchPath, TraversalStep


class _FakeLLM:
    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.calls: list[dict[str, Any]] = []

    def invoke_answer(self, *, question: str, query_results: list[dict[str, Any]], search_path: str) -> str:
        self.calls.append(
            {
                "question": question,
                "query_results": query_results,
                "search_path": search_path,
            }
        )
        if self.should_fail:
            raise RuntimeError("llm failed")
        return "llm answer"


def _path() -> SearchPath:
    return SearchPath(
        steps=[TraversalStep(node_id="obj-1", node_label="Object", node_text="Root")],
        cypher_query="MATCH (n) RETURN n",
        execution_time_ms=12.34,
        result_count=1,
    )


def test_generate_returns_not_found_message_for_empty_results() -> None:
    generator = AnswerGenerator()

    answer = generator.generate("q", [], _path())

    assert answer == "検索結果が見つかりませんでした。"


def test_generate_simple_formats_vector_results() -> None:
    generator = AnswerGenerator()

    answer = generator.generate(
        "q",
        [{"node": {"id": "obj-1", "text": "Alpha", "role": "主要"}, "score": 0.876}],
        _path(),
    )

    assert "1件の類似オブジェクト" in answer
    assert "Alpha (obj-1) [類似度: 0.88] - 主要" in answer


def test_generate_simple_formats_depends_on_results() -> None:
    generator = AnswerGenerator()

    answer = generator.generate(
        "q",
        [
            {
                "target": {"id": "obj-1", "text": "Target"},
                "dependent": {"id": "obj-2", "text": "Dependent"},
                "d": {"type": "注釈・補足", "via": "connector-1"},
            }
        ],
        _path(),
    )

    assert "依存しているオブジェクト" in answer
    assert "Dependent (obj-2) - 注釈・補足依存 via connector-1" in answer


def test_generate_simple_formats_object_list_with_group() -> None:
    generator = AnswerGenerator()

    answer = generator.generate(
        "q",
        [{"o": {"id": "obj-3", "text": "Obj3", "role": "補足"}, "g": {"name": "GroupA"}}],
        _path(),
    )

    assert "1件のオブジェクト" in answer
    assert "Obj3 (obj-3) - 補足 [グループ: GroupA]" in answer


def test_generate_with_llm_delegates_to_client() -> None:
    llm = _FakeLLM()
    generator = AnswerGenerator(llm)

    answer = generator.generate("what", [{"x": 1}], _path())

    assert answer == "llm answer"
    assert llm.calls and llm.calls[0]["question"] == "what"


def test_generate_with_llm_falls_back_to_simple_when_client_fails() -> None:
    llm = _FakeLLM(should_fail=True)
    generator = AnswerGenerator(llm)

    answer = generator.generate("q", [{"o": {"id": "obj-1", "text": "Obj1"}}], _path())

    assert "1件のオブジェクト" in answer
    assert "Obj1 (obj-1)" in answer


def test_generate_simple_formats_vector_context_results() -> None:
    generator = AnswerGenerator()

    answer = generator.generate(
        "q",
        [
            {
                "query": "test",
                "mode": "vector",
                "vector_results": [
                    {"node": {"id": "obj-1", "text": "Alpha", "role": "主要"}, "score": 0.9},
                ],
                "comprehensive_context": [
                    {
                        "object_id": "obj-1",
                        "object_text": "Alpha",
                        "outbound_deps": [
                            {"target_id": "obj-2", "target_text": "Beta", "type": "cause_effect"},
                        ],
                        "inbound_deps": [
                            {"source_id": "obj-3", "source_text": "Gamma", "type": "input_output"},
                        ],
                    }
                ],
            }
        ],
        _path(),
    )

    assert "1件の類似オブジェクト" in answer
    assert "Alpha (obj-1) [類似度: 0.90] - 主要" in answer
    assert "[関連リレーション]" in answer
    assert "Alpha → Beta (cause_effect)" in answer
    assert "Gamma → Alpha (input_output)" in answer


def test_is_vector_context_results_does_not_match_plain_vector() -> None:
    generator = AnswerGenerator()

    plain_vector = [{"node": {"id": "obj-1"}, "score": 0.9}]
    assert not generator._is_vector_context_results(plain_vector)

    adaptive = [{"mode": "adaptive", "comprehensive_context": [], "vector_results": []}]
    assert not generator._is_vector_context_results(adaptive)

    vector_ctx = [{"mode": "vector", "comprehensive_context": [], "vector_results": []}]
    assert generator._is_vector_context_results(vector_ctx)


def test_format_response_uses_full_query_when_short_and_truncates_when_long() -> None:
    generator = AnswerGenerator()

    short = SearchPath(steps=[TraversalStep(node_id="n1", node_label="Object")], cypher_query="MATCH (n) RETURN n")
    short_text = generator.format_response("ok", short, show_path=False, show_query=True)
    assert "[実行クエリ] MATCH (n) RETURN n" in short_text
    assert "[実行クエリ] MATCH (n) RETURN n..." not in short_text

    long_query = "X" * 250
    long = SearchPath(steps=[TraversalStep(node_id="n1", node_label="Object")], cypher_query=long_query)
    long_text = generator.format_response("ok", long, show_path=False, show_query=True)
    assert "[実行クエリ] " + ("X" * 200) + "..." in long_text
