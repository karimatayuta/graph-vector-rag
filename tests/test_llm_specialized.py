"""LLM repository 内の SpecializedInvokes のテスト."""

from __future__ import annotations

from typing import Any

from src.config import LLMSettings
from src.repository.llm.prompts import (
    ADAPTIVE_FILTER_PROMPT,
    ANSWER_GENERATION_PROMPT,
    ANSWER_SYSTEM_PROMPT_GRAPH_AWARE,
)
from src.repository.llm.specialized import SpecializedInvokes


class _CaptureInvoke:
    def __init__(self, response: str = "ok") -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        *,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        self.calls.append(
            {
                "prompt": prompt,
                "system_prompt": system_prompt,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        return self.response


def test_invoke_cypher_strips_code_block_and_uses_expected_temperature() -> None:
    """invoke_cypher がコードブロック記法を除去し、適切な temperature を使用することを検証する.

    LLMの応答に含まれる ```cypher ... ``` マークダウン記法を自動的に除去し、
    Cypher 生成には低めの temperature (0.3) を使うことで、
    安定したクエリ出力を実現します。
    """
    capture = _CaptureInvoke("```cypher\nMATCH (n) RETURN n\n```")
    invoker = SpecializedInvokes(capture)

    cypher = invoker.invoke_cypher("all nodes", "schema info")

    assert cypher == "MATCH (n) RETURN n"
    assert capture.calls[0]["prompt"] == "all nodes"
    assert "schema info" in capture.calls[0]["system_prompt"]
    assert capture.calls[0]["temperature"] == 0.3


def test_invoke_cypher_uses_settings_override_temperature() -> None:
    """invoke_cypher が設定オーバーライドの temperature を使うことを検証する."""
    capture = _CaptureInvoke("MATCH (n) RETURN n")
    settings = LLMSettings(
        LLM_SERVICE="openai",
        LLM_API_BASE="https://api.openai.com/v1",
        LLM_API_KEY="k",
        LLM_MODEL="gpt-4o-mini",
        LLM_CYPHER_TEMPERATURE=0.17,
    )
    invoker = SpecializedInvokes(capture, settings=settings)

    invoker.invoke_cypher("all nodes", "schema info")

    assert capture.calls[0]["temperature"] == 0.17


def test_invoke_answer_builds_prompt_and_uses_answer_prompt() -> None:
    """invoke_answer がプロンプトを正しく構築し、回答生成用プロンプトを使用することを検証する.

    質問文、クエリ結果、検索パスをまとめてプロンプトに組み立て、
    ANSWER_GENERATION_PROMPT をシステムプロンプトとして使います。
    temperature は 0.5、max_tokens は 512 に設定されます。
    """
    capture = _CaptureInvoke("answer")
    invoker = SpecializedInvokes(capture)

    answer = invoker.invoke_answer("What?", [{"o": {"id": "obj-1"}}], "obj-1")

    assert answer == "answer"
    assert "Question: What?" in capture.calls[0]["prompt"]
    assert "Query Results:" in capture.calls[0]["prompt"]
    assert "Search Path:" in capture.calls[0]["prompt"]
    assert capture.calls[0]["system_prompt"] == ANSWER_GENERATION_PROMPT
    assert capture.calls[0]["temperature"] == 0.5
    assert capture.calls[0]["max_tokens"] == 512


def test_format_results_for_prompt_covers_empty_vector_and_generic() -> None:
    """_format_results_for_prompt が空結果・vector形式・汎用形式を正しく処理することを検証する.

    結果が空の場合は「No vector results found」を返し、
    vector 形式ではスコア付きテキスト、汎用形式では辞書の文字列表現を生成します。
    """
    invoker = SpecializedInvokes(_CaptureInvoke())

    assert invoker._format_results_for_prompt([], "vector") == "No vector results found"

    vector_text = invoker._format_results_for_prompt(
        [{"node": {"id": "obj-1", "text": "Text1"}, "score": 0.91}],
        "vector",
    )
    assert "1. Text1 (score: 0.91)" in vector_text

    generic_text = invoker._format_results_for_prompt([{"a": 1}], "generic")
    assert "1. {'a': 1}" in generic_text


def test_format_comprehensive_context_includes_all_sections_and_sibling_limit() -> None:
    """_format_comprehensive_context が全セクションを含み、siblings を制限することを検証する.

    オブジェクトのテキスト、ロール、送受信の依存関係、グループ、兄弟ノード、
    スライド情報がすべて出力に含まれます。
    兄弟ノードが多い場合は上限5件に切り詰め、残りの件数を表示します。
    """
    invoker = SpecializedInvokes(_CaptureInvoke())

    siblings = [{"sibling_id": f"sib-{i}", "sibling_text": f"Sibling {i}"} for i in range(1, 8)]
    context = [
        {
            "object_id": "obj-1",
            "object_text": "Object Text",
            "object_role": "main",
            "outbound_deps": [
                {
                    "type": "annotation",
                    "target_id": "obj-2",
                    "target_text": "Target",
                    "description": "desc",
                }
            ],
            "inbound_deps": [
                {
                    "type": "evidence",
                    "source_id": "obj-3",
                    "source_text": "Source",
                    "description": "why",
                }
            ],
            "groups": [{"group_id": "grp-1", "group_name": "Group 1"}],
            "siblings": siblings,
            "slides": [{"slide_id": "s01", "slide_title": "Slide 1", "page_number": 1}],
        }
    ]

    text = invoker._format_comprehensive_context(context)

    assert "### Object: obj-1" in text
    assert "Text: Object Text" in text
    assert "Role: main" in text
    assert "**Outbound DEPENDS_ON" in text
    assert "[annotation]" in text
    assert "**Inbound DEPENDS_ON" in text
    assert "[evidence]" in text
    assert "**Group Memberships:**" in text
    assert "Group 1" in text
    assert "**Siblings (same group):**" in text
    assert "... and 2 more" in text
    assert "**Slide Location:**" in text
    assert "Slide 1 (page 1)" in text


def test_invoke_adaptive_answer_uses_graph_aware_system_prompt() -> None:
    """invoke_adaptive_answer がグラフ対応のシステムプロンプトを使用することを検証する.

    adaptive モードでは ANSWER_SYSTEM_PROMPT_GRAPH_AWARE をシステムプロンプトとして使い、
    temperature 0.5、max_tokens 1024 で回答を生成します。
    ベクトル検索結果とグラフコンテキストの両方がプロンプトに含まれます。
    """
    capture = _CaptureInvoke("adaptive answer")
    invoker = SpecializedInvokes(capture)

    response = invoker.invoke_adaptive_answer(
        "How?",
        [{"node": {"id": "obj-1", "text": "Obj"}, "score": 0.9}],
        [{"object_id": "obj-1", "object_text": "Obj", "outbound_deps": [], "inbound_deps": []}],
    )

    assert response == "adaptive answer"
    assert capture.calls[0]["system_prompt"] == ANSWER_SYSTEM_PROMPT_GRAPH_AWARE
    assert capture.calls[0]["temperature"] == 0.5
    assert capture.calls[0]["max_tokens"] == 1024
    assert "How?" in capture.calls[0]["prompt"]
    assert "Obj" in capture.calls[0]["prompt"]
    assert ADAPTIVE_FILTER_PROMPT.split("{question}")[0] in capture.calls[0]["prompt"]
