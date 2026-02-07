"""検索結果から自然言語の回答を生成する AnswerGenerator."""

from typing import Any

from ..repository.llm.client import LLMClient
from .path_tracer import SearchPath


class AnswerGenerator:
    """検索結果から自然言語の回答を生成します."""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        """AnswerGenerator を初期化します.

        Args:
            llm_client: LLM クライアントインスタンス。None の場合、LLM による生成は無効になります。
        """
        self._llm = llm_client  # Don't create LLMClient if None (avoids slow import)

    def generate(
        self,
        question: str,
        results: list[dict[str, Any]],
        search_path: SearchPath,
    ) -> str:
        """クエリ結果から回答を生成します.

        Args:
            question: ユーザーの元の質問。
            results: Neo4j からのクエリ結果。
            search_path: たどった検索経路。

        Returns:
            自然言語の回答。
        """
        if not results:
            return "検索結果が見つかりませんでした。"

        if self._llm is not None:
            return self._generate_with_llm(question, results, search_path)
        else:
            return self._generate_simple(question, results, search_path)

    def _generate_simple(
        self,
        question: str,
        results: list[dict[str, Any]],
        search_path: SearchPath,
    ) -> str:
        """LLM を使わずにシンプルな回答を生成します.

        Args:
            question: ユーザーの元の質問。
            results: クエリ結果。
            search_path: たどった検索経路。

        Returns:
            シンプルな整形済み回答。
        """
        if self._is_vector_context_results(results):
            return self._format_vector_context_results(results)
        if self._is_vector_results(results):
            return self._format_vector_results(results)
        if self._is_depends_results(results):
            return self._format_depends_results(results)
        if self._is_object_results(results):
            return self._format_object_results(results)
        return self._format_generic_results(results)

    @staticmethod
    def _is_vector_context_results(results: list[dict[str, Any]]) -> bool:
        """ベクトル検索+コンテキスト展開形式かどうかを判定する。"""
        return bool(
            results
            and isinstance(results[0], dict)
            and results[0].get("mode") == "vector"
            and "comprehensive_context" in results[0]
        )

    @staticmethod
    def _format_vector_context_results(results: list[dict[str, Any]]) -> str:
        """ベクトル検索+コンテキスト展開の統合結果を整形する。"""
        combined = results[0]
        vector_results = combined.get("vector_results", [])
        comprehensive_context = combined.get("comprehensive_context", [])

        lines: list[str] = []

        # セクション 1: ベクトル検索結果
        lines.append(f"{len(vector_results)}件の類似オブジェクトが見つかりました:")
        lines.append("")
        for i, record in enumerate(vector_results, 1):
            node = record.get("node", {})
            score = record.get("score", 0.0)
            node_text = node.get("text", node.get("id", "不明"))
            node_id = node.get("id", "")
            role = node.get("role", "")

            line = f"{i}. {node_text}"
            if node_id:
                line += f" ({node_id})"
            line += f" [類似度: {score:.2f}]"
            if role:
                line += f" - {role}"
            lines.append(line)

        # セクション 2: リレーション展開結果
        if comprehensive_context:
            lines.append("")
            lines.append("[関連リレーション]")
            for record in comprehensive_context:
                obj_id = record.get("object_id", "")
                obj_text = record.get("object_text", obj_id)

                for dep in record.get("outbound_deps", []):
                    if dep and dep.get("target_id"):
                        target_text = dep.get("target_text", dep.get("target_id", ""))
                        dep_type = dep.get("type", "")
                        label = f" ({dep_type})" if dep_type else ""
                        lines.append(f"  {obj_text} → {target_text}{label}")

                for dep in record.get("inbound_deps", []):
                    if dep and dep.get("source_id"):
                        source_text = dep.get("source_text", dep.get("source_id", ""))
                        dep_type = dep.get("type", "")
                        label = f" ({dep_type})" if dep_type else ""
                        lines.append(f"  {source_text} → {obj_text}{label}")

        return "\n".join(lines)

    @staticmethod
    def _is_vector_results(results: list[dict[str, Any]]) -> bool:
        """ベクトル検索形式（node + score）かどうかを判定する。"""
        return bool(results and "node" in results[0] and "score" in results[0])

    @staticmethod
    def _is_depends_results(results: list[dict[str, Any]]) -> bool:
        """DEPENDS_ON 形式（dependent + target）かどうかを判定する。"""
        return bool(results and "dependent" in results[0] and "target" in results[0])

    @staticmethod
    def _is_object_results(results: list[dict[str, Any]]) -> bool:
        """オブジェクト一覧形式（o）かどうかを判定する。"""
        return bool(results and "o" in results[0])

    @staticmethod
    def _format_vector_results(results: list[dict[str, Any]]) -> str:
        """ベクトル検索結果を整形する。"""
        lines = [f"{len(results)}件の類似オブジェクトが見つかりました:", ""]
        for i, record in enumerate(results, 1):
            node = record.get("node", {})
            score = record.get("score", 0.0)
            node_text = node.get("text", node.get("id", "不明"))
            node_id = node.get("id", "")
            role = node.get("role", "")

            line = f"{i}. {node_text}"
            if node_id:
                line += f" ({node_id})"
            line += f" [類似度: {score:.2f}]"
            if role:
                line += f" - {role}"
            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _format_depends_results(results: list[dict[str, Any]]) -> str:
        """DEPENDS_ON 結果を整形する。"""
        target = results[0].get("target", {})
        target_text = target.get("text", target.get("id", "不明"))
        lines = [f"「{target_text}」に依存しているオブジェクトは以下の{len(results)}件です:", ""]

        for i, record in enumerate(results, 1):
            dependent = record.get("dependent", {})
            rel = record.get("d", {})
            dep_text = dependent.get("text", dependent.get("id", "不明"))
            dep_id = dependent.get("id", "")
            rel_type = rel.get("type", "不明") if isinstance(rel, dict) else "不明"
            via = rel.get("via", "") if isinstance(rel, dict) else ""

            line = f"{i}. {dep_text} ({dep_id})"
            if rel_type:
                line += f" - {rel_type}依存"
            if via and via != "direct":
                line += f" via {via}"
            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _format_object_results(results: list[dict[str, Any]]) -> str:
        """オブジェクト一覧結果を整形する。"""
        lines = [f"{len(results)}件のオブジェクトが見つかりました:", ""]
        for i, record in enumerate(results, 1):
            obj = record.get("o", {})
            obj_text = obj.get("text", obj.get("id", "不明"))
            obj_id = obj.get("id", "")
            role = obj.get("role", "")

            line = f"{i}. {obj_text}"
            if obj_id:
                line += f" ({obj_id})"
            if role:
                line += f" - {role}"

            group = record.get("g")
            if group:
                group_name = group.get("name", group.get("id", ""))
                if group_name:
                    line += f" [グループ: {group_name}]"

            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _format_generic_results(results: list[dict[str, Any]]) -> str:
        """汎用フォールバック結果を整形する。"""
        lines = [f"{len(results)}件の結果が見つかりました:"]
        for record in results:
            lines.append(f"  {record}")
        return "\n".join(lines)

    def _generate_with_llm(
        self,
        question: str,
        results: list[dict[str, Any]],
        search_path: SearchPath,
    ) -> str:
        """LLM を使って回答を生成します.

        Args:
            question: ユーザーの元の質問。
            results: クエリ結果。
            search_path: たどった検索経路。

        Returns:
            LLM が生成した回答。
        """
        try:
            return self._llm.invoke_answer(
                question=question,
                query_results=results,
                search_path=search_path.format_path(),
            )
        except Exception as e:
            # エラーを表示し、シンプルな生成にフォールバックする
            from rich.console import Console
            console = Console()
            console.print(f"[yellow]LLM error: {e}[/yellow]")
            console.print("[dim]Falling back to simple answer generation[/dim]")
            return self._generate_simple(question, results, search_path)

    def format_response(
        self,
        answer: str,
        search_path: SearchPath,
        show_path: bool = True,
        show_query: bool = False,
    ) -> str:
        """経路情報を含む完全なレスポンスをフォーマットします.

        Args:
            answer: 生成された回答。
            search_path: たどった検索経路。
            show_path: 検索経路を表示するかどうか。
            show_query: Cypher クエリを表示するかどうか。

        Returns:
            整形済みレスポンス文字列。
        """
        lines = [answer]

        if show_path and search_path.steps:
            lines.append("")
            lines.append("[検索経路]")
            lines.append(search_path.format_path())

        if show_query and search_path.cypher_query:
            lines.append("")
            query_text = search_path.cypher_query
            if len(query_text) > 200:
                query_text = f"{query_text[:200]}..."
            lines.append(f"[実行クエリ] {query_text}")

        if search_path.execution_time_ms > 0:
            lines.append("")
            lines.append(f"(検索時間: {search_path.execution_time_ms:.1f}ms, 結果: {search_path.result_count}件)")

        return "\n".join(lines)
