"""グラフ内の検索経路を記録する PathTracer."""

from dataclasses import dataclass, field
from typing import Any, Optional
import time


@dataclass
class TraversalStep:
    """グラフ走査における1ステップ."""

    node_id: str
    node_label: str
    node_text: Optional[str] = None
    edge_label: Optional[str] = None
    edge_properties: dict[str, Any] = field(default_factory=dict)
    depth: int = 0


@dataclass
class SearchPath:
    """メタデータ付きの完全な検索経路."""

    steps: list[TraversalStep] = field(default_factory=list)
    cypher_query: str = ""
    execution_time_ms: float = 0.0
    result_count: int = 0

    def add_step(self, step: TraversalStep) -> None:
        """経路にステップを追加します.

        Args:
            step: 追加する TraversalStep。
        """
        self.steps.append(step)

    def format_path(self) -> str:
        """検索経路を表示用にフォーマットします.

        Returns:
            経路の整形済み文字列表現。
        """
        if not self.steps:
            return "No path recorded"

        lines = []

        # ステップをターゲット（指し先のノード）ごとにグループ化する
        # 最初のステップは通常ターゲット/ルート
        if self.steps:
            root = self.steps[0]
            root_text = root.node_text or root.node_id
            lines.append(f"{root.node_id} ({root_text})")

            # 後続のステップはノードを指すリレーションシップ
            for step in self.steps[1:]:
                edge_info = step.edge_label or ""
                if step.edge_properties:
                    props = ", ".join(
                        f"{k}={v}" for k, v in step.edge_properties.items()
                    )
                    edge_info = f"{edge_info}({props})"

                node_text = step.node_text or step.node_id
                indent = "  " * step.depth
                lines.append(
                    f"{indent}<- {edge_info} <- {step.node_id} ({node_text})"
                )

        return "\n".join(lines)


class PathTracer:
    """グラフ内の検索経路をトレースし記録します."""

    def __init__(self) -> None:
        """PathTracer を初期化します."""
        self._current_path: Optional[SearchPath] = None
        self._start_time: float = 0.0

    def start_trace(self, cypher_query: str) -> None:
        """新しい検索のトレースを開始します.

        Args:
            cypher_query: 実行する Cypher クエリ。
        """
        self._current_path = SearchPath(cypher_query=cypher_query)
        self._start_time = time.time()

    def end_trace(self, result_count: int = 0) -> SearchPath:
        """現在のトレースを終了し経路を返します.

        Args:
            result_count: 見つかった結果の件数。

        Returns:
            完成した SearchPath。
        """
        if self._current_path is None:
            return SearchPath()

        elapsed_ms = (time.time() - self._start_time) * 1000
        self._current_path.execution_time_ms = elapsed_ms
        self._current_path.result_count = result_count

        path = self._current_path
        self._current_path = None
        return path

    def add_node(
        self,
        node_id: str,
        node_label: str,
        node_text: Optional[str] = None,
        depth: int = 0,
    ) -> None:
        """現在の経路にノードを追加します.

        Args:
            node_id: ノード ID。
            node_label: ノードラベル（例: 'Object', 'Group'）。
            node_text: ノードのテキスト内容。
            depth: 走査の深さ。
        """
        if self._current_path is None:
            return

        step = TraversalStep(
            node_id=node_id,
            node_label=node_label,
            node_text=node_text,
            depth=depth,
        )
        self._current_path.add_step(step)

    def add_relationship(
        self,
        from_id: str,
        to_id: str,
        rel_type: str,
        rel_properties: dict[str, Any] | None = None,
        from_text: Optional[str] = None,
        from_label: str = "Object",
        depth: int = 1,
    ) -> None:
        """現在の経路にリレーションシップの走査を追加します.

        Args:
            from_id: 始点ノード ID。
            to_id: 終点ノード ID。
            rel_type: リレーションシップの種類（例: 'DEPENDS_ON'）。
            rel_properties: リレーションシップのプロパティ。
            from_text: 始点ノードのテキスト内容。
            from_label: 始点ノードのラベル。
            depth: 走査の深さ。
        """
        if self._current_path is None:
            return

        step = TraversalStep(
            node_id=from_id,
            node_label=from_label,
            node_text=from_text,
            edge_label=rel_type,
            edge_properties=rel_properties or {},
            depth=depth,
        )
        self._current_path.add_step(step)

    def trace_comprehensive_results(
        self, comprehensive_context: list[dict[str, Any]]
    ) -> None:
        """comprehensive_expand結果のリレーションをトレースに記録します.

        Args:
            comprehensive_context: comprehensive_expandの結果レコードリスト。
        """
        for record in comprehensive_context:
            obj_id = record.get("object_id", "")
            # 送出依存関係
            for dep in record.get("outbound_deps", []):
                if dep and dep.get("target_id"):
                    self.add_relationship(
                        from_id=obj_id,
                        to_id=dep.get("target_id", ""),
                        rel_type="DEPENDS_ON",
                        rel_properties={
                            "direction": "outbound",
                            "type": dep.get("type", ""),
                        },
                        from_text=record.get("object_text", ""),
                        from_label="Object",
                        depth=1,
                    )
            # 受入依存関係
            for dep in record.get("inbound_deps", []):
                if dep and dep.get("source_id"):
                    self.add_relationship(
                        from_id=dep.get("source_id", ""),
                        to_id=obj_id,
                        rel_type="DEPENDS_ON",
                        rel_properties={
                            "direction": "inbound",
                            "type": dep.get("type", ""),
                        },
                        from_text=dep.get("source_text", ""),
                        from_label="Object",
                        depth=1,
                    )

    def trace_results(self, results: list[dict[str, Any]]) -> SearchPath:
        """クエリ結果からトレースを構築します.

        クエリ結果からパス情報を抽出し、SearchPath を組み立てます。

        Args:
            results: ノードとリレーションシップを含むクエリ結果。

        Returns:
            結果から構築された SearchPath。
        """
        if self._current_path is None:
            self.start_trace("")

        seen_nodes: set[str] = set()

        for record in results:
            # 異なる結果フォーマットを処理する
            for key, value in record.items():
                if isinstance(value, dict):
                    # ノードの場合
                    node_id = value.get("id", "")
                    if node_id and node_id not in seen_nodes:
                        self.add_node(
                            node_id=node_id,
                            node_label=key,
                            node_text=value.get("text"),
                            depth=0 if key == "target" else 1,
                        )
                        seen_nodes.add(node_id)

        return self.end_trace(len(results))
