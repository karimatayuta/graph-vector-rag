"""LLMクライアント向け専門呼び出しメソッド."""

from __future__ import annotations

import re
from typing import Any

from ...config import LLMSettings
from .prompts import (
    ANSWER_GENERATION_PROMPT,
    ANSWER_SYSTEM_PROMPT_GRAPH_AWARE,
    ADAPTIVE_FILTER_PROMPT,
    CYPHER_GENERATION_PROMPT,
)


class SpecializedInvokes:
    """Cypher生成、回答生成、アダプティブフィルタリングの専門呼び出しクラス.

    このクラスは、基本的なLLM呼び出しを超えた特定のユースケース向けメソッドを提供します。
    """

    def __init__(self, invoke_func, settings: LLMSettings | None = None) -> None:
        """専門呼び出しモジュールを呼び出し関数で初期化する。

        Args:
            invoke_func: LLM呼び出しに使用する関数。
        """
        self._invoke = invoke_func
        self._cypher_temperature = (
            settings.cypher_temperature if settings is not None else 0.3
        )
        self._answer_temperature = (
            settings.answer_temperature if settings is not None else 0.5
        )
        self._answer_max_tokens = (
            settings.answer_max_tokens if settings is not None else 512
        )
        self._adaptive_temperature = (
            settings.adaptive_temperature if settings is not None else 0.5
        )
        self._adaptive_max_tokens = (
            settings.adaptive_max_tokens if settings is not None else 1024
        )

    def _clean_cypher_response(self, response: str) -> str:
        """LLMレスポンスからマークダウンコードブロックを削除する。"""
        code_block_pattern = r"```(?:cypher)?\s*(.*?)\s*```"
        match = re.search(code_block_pattern, response, re.DOTALL)
        if match:
            return match.group(1).strip()
        return response.strip()

    def invoke_cypher(
        self,
        question: str,
        schema_context: str,
    ) -> str:
        """自然言語の質問からCypherクエリを生成する。"""
        system_prompt = CYPHER_GENERATION_PROMPT.format(schema_context=schema_context)

        response = self._invoke(
            prompt=question,
            system_prompt=system_prompt,
            temperature=self._cypher_temperature,
        ).strip()

        return self._clean_cypher_response(response)

    def invoke_answer(
        self,
        question: str,
        query_results: list[dict[str, Any]],
        search_path: str,
    ) -> str:
        """クエリ結果から自然言語の回答を生成する。"""
        results_str = str(query_results) if query_results else "No results found"

        prompt = f"""Question: {question}

Query Results:
{results_str}

Search Path:
{search_path}

Please provide a clear answer to the question based on these results."""

        return self._invoke(
            prompt=prompt,
            system_prompt=ANSWER_GENERATION_PROMPT,
            temperature=self._answer_temperature,
            max_tokens=self._answer_max_tokens,
        )

    def _format_results_for_prompt(self, results: list[dict[str, Any]], result_type: str) -> str:
        """プロンプト用の結果リストをフォーマットする。"""
        if not results:
            return f"No {result_type} results found"

        lines = []
        for i, result in enumerate(results, 1):
            if result_type == "vector":
                node = result.get("node", result)
                score = result.get("score", "N/A")
                lines.append(f"{i}. {node.get('text', node.get('id', 'Unknown'))} (score: {score})")
            else:
                lines.append(f"{i}. {result}")
        return "\n".join(lines)

    def invoke_adaptive_answer(
        self,
        question: str,
        vector_results: list[dict[str, Any]],
        comprehensive_context: list[dict[str, Any]],
    ) -> str:
        """包括的なグラフコンテキストをフィルタリングして回答を生成する。"""
        vector_str = self._format_results_for_prompt(vector_results, "vector")
        context_str = self._format_comprehensive_context(comprehensive_context)

        prompt = ADAPTIVE_FILTER_PROMPT.format(
            question=question,
            vector_results=vector_str,
            graph_context=context_str,
        )

        return self._invoke(
            prompt=prompt,
            system_prompt=ANSWER_SYSTEM_PROMPT_GRAPH_AWARE,
            temperature=self._adaptive_temperature,
            max_tokens=self._adaptive_max_tokens,
        )

    def _format_comprehensive_context(self, context: list[dict[str, Any]]) -> str:
        """プロンプト用の包括的なコンテキストをフォーマットする。"""
        if not context:
            return "No graph context found"

        lines = []
        for record in context:
            lines.extend(self._format_context_record(record))

        return "\n".join(lines)

    @staticmethod
    def _collect_valid_items(items: Any, required_key: str) -> list[dict[str, Any]]:
        """Return only dict items that include a required key."""
        if not isinstance(items, list):
            return []
        return [item for item in items if isinstance(item, dict) and item.get(required_key)]

    @staticmethod
    def _append_dependency_block(
        lines: list[str],
        deps: list[dict[str, Any]],
        *,
        title: str,
        id_key: str,
        text_key: str,
        arrow: str,
    ) -> None:
        """Append formatted dependency section to output lines."""
        if not deps:
            return

        lines.append(f"\n**{title}:**")
        for dep in deps:
            dep_type = dep.get("type", "unknown")
            ref_id = dep.get(id_key, "?")
            ref_text = dep.get(text_key, "")
            desc = dep.get("description", "")
            line = f"  - [{dep_type}] {arrow} {ref_id}: {ref_text}"
            if desc:
                line += f" ({desc})"
            lines.append(line)

    @staticmethod
    def _append_group_block(lines: list[str], groups: list[dict[str, Any]]) -> None:
        """Append group membership section."""
        if not groups:
            return
        lines.append("\n**Group Memberships:**")
        for group in groups:
            lines.append(f"  - {group.get('group_name', group.get('group_id'))}")

    @staticmethod
    def _append_sibling_block(lines: list[str], siblings: list[dict[str, Any]]) -> None:
        """Append sibling section with result cap."""
        if not siblings:
            return
        lines.append("\n**Siblings (same group):**")
        for sibling in siblings[:5]:
            lines.append(
                f"  - {sibling.get('sibling_id')}: {sibling.get('sibling_text', '')}"
            )
        if len(siblings) > 5:
            lines.append(f"  - ... and {len(siblings) - 5} more")

    @staticmethod
    def _append_slide_block(lines: list[str], slides: list[dict[str, Any]]) -> None:
        """Append slide location section."""
        if not slides:
            return
        lines.append("\n**Slide Location:**")
        for slide in slides:
            lines.append(
                f"  - {slide.get('slide_title', '')} (page {slide.get('page_number', '?')})"
            )

    def _format_context_record(self, record: dict[str, Any]) -> list[str]:
        """Format a single comprehensive-context record."""
        obj_id = record.get("object_id", "?")
        obj_text = record.get("object_text", "")
        obj_role = record.get("object_role", "")

        lines = [f"\n### Object: {obj_id}", f"Text: {obj_text}"]
        if obj_role:
            lines.append(f"Role: {obj_role}")

        outbound = self._collect_valid_items(record.get("outbound_deps", []), "target_id")
        self._append_dependency_block(
            lines,
            outbound,
            title="Outbound DEPENDS_ON (this object → target)",
            id_key="target_id",
            text_key="target_text",
            arrow="→",
        )

        inbound = self._collect_valid_items(record.get("inbound_deps", []), "source_id")
        self._append_dependency_block(
            lines,
            inbound,
            title="Inbound DEPENDS_ON (source → this object)",
            id_key="source_id",
            text_key="source_text",
            arrow="←",
        )

        groups = self._collect_valid_items(record.get("groups", []), "group_id")
        self._append_group_block(lines, groups)

        siblings = self._collect_valid_items(record.get("siblings", []), "sibling_id")
        self._append_sibling_block(lines, siblings)

        slides = self._collect_valid_items(record.get("slides", []), "slide_id")
        self._append_slide_block(lines, slides)

        return lines
