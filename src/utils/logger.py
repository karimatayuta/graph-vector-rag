"""Neo4j Graph RAG 検索用のロギングユーティリティ."""

import logging
import sys
from typing import Any, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table


def setup_logger(
    name: str = "src",
    level: int = logging.WARNING,
    enable_console: bool = False,
) -> logging.Logger:
    """ロガーインスタンスを設定して返す.

    Args:
        name: ロガー名（通常はモジュール名）。
        level: ログレベル（DEBUG, INFO, WARNING, ERROR）。
        enable_console: stderr への出力を有効にするかどうか。

    Returns:
        設定済みのロガーインスタンス。
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # ハンドラの重複登録を防止
    if not logger.handlers and enable_console:
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(level)
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


class EnhancedSearchLogger:
    """拡張検索の処理ステップを Rich コンソールで表示するロガー."""

    def __init__(self, console: Console, verbose: bool = False) -> None:
        """ロガーを初期化する.

        Args:
            console: Rich Console インスタンス。
            verbose: 詳細ログを出力するかどうか。
        """
        self.console = console
        self.verbose = verbose

    def step_start(self, step_num: int, step_name: str) -> None:
        """処理ステップの開始をログに記録する.

        Args:
            step_num: ステップ番号（1〜5）。
            step_name: ステップ名。
        """
        if self.verbose:
            self.console.print(f"[cyan][Step {step_num}][/cyan] {step_name}...")

    def step_result(self, message: str, count: int | None = None) -> None:
        """ステップの結果サマリーをログに記録する.

        Args:
            message: 結果メッセージ。
            count: 結果件数（任意）。
        """
        if self.verbose:
            if count is not None:
                self.console.print(f"  [dim]-> {message} ({count}件)[/dim]")
            else:
                self.console.print(f"  [dim]-> {message}[/dim]")

    @staticmethod
    def _format_preview_text(value: Any, max_length: int = 40) -> str:
        """任意の値を安全にトランケートしたプレビュー文字列に変換する."""
        if value is None:
            text = ""
        else:
            text = str(value)
        if len(text) > max_length:
            return text[: max_length - 3] + "..."
        return text

    @staticmethod
    def _format_object_id(node: dict[str, Any], max_length: int = 20) -> str:
        """結果ノードからオブジェクト識別子を抽出してトランケートする."""
        return str(node.get("id", "N/A"))[:max_length]

    @staticmethod
    def _format_score(result: dict[str, Any]) -> str:
        """スコアフィールドを固定小数点テキストにフォーマットする."""
        score = result.get("score", 0.0)
        try:
            return f"{float(score):.3f}"
        except (TypeError, ValueError):
            return "0.000"

    @staticmethod
    def _build_vector_results_table() -> Table:
        """ベクトル検索プレビュー用のテーブル骨格を作成する."""
        table = Table(show_header=True, box=None, padding=(0, 1))
        table.add_column("#", style="dim", width=3)
        table.add_column("Object ID", style="cyan", max_width=20)
        table.add_column("Score", style="green", width=7)
        table.add_column("Text", max_width=40)
        return table

    def vector_results(self, results: list[dict[str, Any]]) -> None:
        """ベクトル検索結果を詳細にログ出力する.

        Args:
            results: ベクトル検索の結果リスト。
        """
        if self.verbose and results:
            table = self._build_vector_results_table()

            for i, r in enumerate(results[:5], 1):
                node = r.get("node", {})
                obj_id = self._format_object_id(node)
                score_text = self._format_score(r)
                text = self._format_preview_text(node.get("text", ""))

                table.add_row(str(i), obj_id, score_text, text)

            self.console.print(table)

            if len(results) > 5:
                self.console.print(f"  [dim]... and {len(results) - 5} more[/dim]")

    def template_selection(
        self,
        detected_keywords: set[str],
        selected_templates: list[str],
        reason: str,
    ) -> None:
        """テンプレート選択の詳細をログに記録する.

        Args:
            detected_keywords: クエリから検出されたキーワード。
            selected_templates: 選択されたテンプレート名。
            reason: 選択理由。
        """
        if self.verbose:
            kw_str = ", ".join(detected_keywords) if detected_keywords else "(none)"
            self.console.print(f"  [dim]検出キーワード: {kw_str}[/dim]")
            self.console.print(
                f"  [dim]選択テンプレート: {', '.join(selected_templates)}[/dim]"
            )
            self.console.print(f"  [dim]理由: {reason}[/dim]")

    def cypher_execution(
        self,
        template_name: str,
        execution_time_ms: float,
        result_count: int,
        cypher: Optional[str] = None,
    ) -> None:
        """Cypher 実行の詳細をログに記録する.

        Args:
            template_name: 実行されたテンプレート名。
            execution_time_ms: 実行時間（ミリ秒）。
            result_count: 返却された結果の件数。
            cypher: Cypher クエリ（デバッグ用、任意）。
        """
        if self.verbose:
            self.console.print(f"  [yellow]{template_name}[/yellow]")
            self.console.print(
                f"    [dim]実行時間: {execution_time_ms:.1f}ms, 結果: {result_count}件[/dim]"
            )
            if cypher and len(cypher) > 100:
                self.console.print(f"    [dim]Cypher: {cypher[:100]}...[/dim]")

    def summary(
        self,
        vector_count: int,
        expansion_count: int,
        templates_used: list[str],
        total_time_ms: float,
    ) -> None:
        """最終サマリーをログに記録する.

        Args:
            vector_count: ベクトル検索の結果件数。
            expansion_count: グラフ展開の結果件数。
            templates_used: 使用されたテンプレート名。
            total_time_ms: 合計処理時間（ミリ秒）。
        """
        if self.verbose:
            panel_content = (
                f"ベクトル結果: {vector_count}件\n"
                f"グラフ展開結果: {expansion_count}件\n"
                f"合計: {vector_count + expansion_count}件\n"
                f"使用テンプレート: {', '.join(templates_used) if templates_used else 'なし'}\n"
                f"処理時間: {total_time_ms:.1f}ms"
            )
            self.console.print(
                Panel(
                    panel_content,
                    title="[bold]Enhanced Search Summary[/bold]",
                    border_style="green",
                )
            )
