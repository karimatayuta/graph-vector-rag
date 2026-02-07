"""Graph RAG 用クエリテンプレート選択ロジック."""

from dataclasses import dataclass
from typing import Any

from ..repository.graph_database.query_templates import (
    ALL_TEMPLATES,
    CROSS_RELATIONSHIP_EXPANSION,
    DEPENDENCIES_INBOUND,
    DEPENDENCIES_OUTBOUND,
    DEPENDENCY_CHAIN_2HOP,
    DEPENDENCY_CHAIN_3HOP,
    GROUP_CONTEXT,
    QueryTemplate,
    SLIDE_CONTEXT,
    TemplateCategory,
)

# 既存のインポーターとの後方互換性のために再エクスポート
__all__ = [
    "ALL_TEMPLATES",
    "CROSS_RELATIONSHIP_EXPANSION",
    "DEPENDENCIES_INBOUND",
    "DEPENDENCIES_OUTBOUND",
    "DEPENDENCY_CHAIN_2HOP",
    "DEPENDENCY_CHAIN_3HOP",
    "GROUP_CONTEXT",
    "QueryTemplate",
    "SLIDE_CONTEXT",
    "TemplateCategory",
    "TemplateSelection",
    "QueryTemplateSelector",
]


@dataclass
class TemplateSelection:
    """パラメータ付きテンプレート選択結果."""
    template_name: str
    template: QueryTemplate
    parameters: dict[str, Any]


class QueryTemplateSelector:
    """
    クエリテキストとベクトル検索結果を分析し、適切な Cypher テンプレートを選択します.

    日本語・英語のキーワードを基に、ユーザーの意図に合ったテンプレートを自動で選びます。
    """

    # クエリ意図ごとの日本語・英語キーワード
    DEPENDENCY_KEYWORDS = {
        "依存", "depends", "dependency", "依存関係", "参照", "reference",
        "使用", "uses", "利用", "requires", "必要", "影響", "impact",
        "上流", "下流", "upstream", "downstream"
    }

    GROUP_KEYWORDS = {
        "グループ", "group", "所属", "belongs", "メンバー", "member",
        "カテゴリ", "category", "分類", "classification", "同じ", "same",
        "仲間", "兄弟", "sibling", "関連オブジェクト"
    }

    SLIDE_KEYWORDS = {
        "スライド", "slide", "ページ", "page", "表示", "appears",
        "プレゼン", "presentation", "資料", "document", "配置", "位置"
    }

    CHAIN_KEYWORDS = {
        "チェーン", "chain", "連鎖", "多段", "multi-hop", "間接",
        "indirect", "全て", "all", "辿", "traverse", "経由", "via",
        "波及", "propagate", "影響範囲", "範囲"
    }

    INBOUND_KEYWORDS = {
        "から", "from", "誰が", "何が", "who", "what", "逆",
        "reverse", "被依存", "依存される", "参照される", "元"
    }

    def __init__(
        self,
        default_limit: int = 100,
        default_max_results: int = 50,
    ) -> None:
        self.default_limit = default_limit
        self.default_max_results = default_max_results

    def _keyword_map(self) -> dict[str, set[str]]:
        """意図名からキーワードセットへのマッピングを返します."""
        return {
            "dependency": self.DEPENDENCY_KEYWORDS,
            "group": self.GROUP_KEYWORDS,
            "slide": self.SLIDE_KEYWORDS,
            "chain": self.CHAIN_KEYWORDS,
            "inbound": self.INBOUND_KEYWORDS,
        }

    @staticmethod
    def _matches_any(text_lower: str, keywords: set[str]) -> bool:
        """正規化されたクエリテキストにいずれかのキーワードが含まれていれば True を返します."""
        return any(keyword.lower() in text_lower for keyword in keywords)

    def _extract_keywords(self, text: str) -> set[str]:
        """クエリテキストから潜在的なキーワードを抽出します."""
        text_lower = text.lower()
        return {
            intent
            for intent, keywords in self._keyword_map().items()
            if self._matches_any(text_lower, keywords)
        }

    def _extract_object_ids_from_results(
        self,
        vector_results: list[dict[str, Any]]
    ) -> list[str]:
        """ベクトル検索結果からオブジェクト ID を抽出します."""
        object_ids: list[str] = []

        for result in vector_results:
            # ベクトル検索のネストされた node 構造を処理する
            node = result.get("node", result)
            obj_id = (
                node.get("id")
                or node.get("object_id")
                or result.get("id")
            )
            if obj_id:
                object_ids.append(str(obj_id))

        # ランキング順序を保持しつつ重複を除去する
        return list(dict.fromkeys(object_ids))

    def _build_base_params(
        self,
        object_ids: list[str],
        additional_params: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """すべての選択で共通のテンプレートパラメータを構築します."""
        base_params: dict[str, Any] = {
            "object_ids": object_ids,
            "limit": self.default_limit,
            "max_results": self.default_max_results,
        }
        if additional_params:
            base_params.update(additional_params)
        return base_params

    @staticmethod
    def _make_selection(
        template_name: str,
        template: QueryTemplate,
        params: dict[str, Any],
    ) -> TemplateSelection:
        """パラメータをコピーして選択結果を作成します."""
        return TemplateSelection(
            template_name=template_name,
            template=template,
            parameters=params.copy(),
        )

    def _select_dependency_templates(
        self,
        keywords: set[str],
        base_params: dict[str, Any],
    ) -> list[TemplateSelection]:
        """検出されたキーワードから依存関係系テンプレートを選択します."""
        if "dependency" not in keywords:
            return []

        if "chain" in keywords:
            return [
                self._make_selection(
                    "DEPENDENCY_CHAIN_3HOP",
                    DEPENDENCY_CHAIN_3HOP,
                    base_params,
                )
            ]

        if "inbound" in keywords:
            return [
                self._make_selection(
                    "DEPENDENCIES_INBOUND",
                    DEPENDENCIES_INBOUND,
                    base_params,
                )
            ]

        return [
            self._make_selection(
                "DEPENDENCIES_OUTBOUND",
                DEPENDENCIES_OUTBOUND,
                base_params,
            ),
            self._make_selection(
                "DEPENDENCIES_INBOUND",
                DEPENDENCIES_INBOUND,
                base_params,
            ),
        ]

    def _select_context_templates(
        self,
        keywords: set[str],
        base_params: dict[str, Any],
    ) -> list[TemplateSelection]:
        """検出されたキーワードからグループ/スライドのコンテキストテンプレートを選択します."""
        selections: list[TemplateSelection] = []
        if "group" in keywords:
            selections.append(
                self._make_selection("GROUP_CONTEXT", GROUP_CONTEXT, base_params)
            )
        if "slide" in keywords:
            selections.append(
                self._make_selection("SLIDE_CONTEXT", SLIDE_CONTEXT, base_params)
            )
        return selections

    def select_templates(
        self,
        query_text: str,
        vector_results: list[dict[str, Any]],
        additional_params: dict[str, Any] | None = None,
    ) -> list[TemplateSelection]:
        """クエリとベクトル結果を分析し、適切なテンプレートを選択します."""
        selections: list[TemplateSelection] = []
        keywords = self._extract_keywords(query_text)
        object_ids = self._extract_object_ids_from_results(vector_results)

        if not object_ids:
            return selections

        base_params = self._build_base_params(object_ids, additional_params)
        selections.extend(self._select_dependency_templates(keywords, base_params))
        selections.extend(self._select_context_templates(keywords, base_params))

        # デフォルト: クロスリレーションシップ展開
        if not selections:
            selections.append(
                self._make_selection(
                    "CROSS_RELATIONSHIP_EXPANSION",
                    CROSS_RELATIONSHIP_EXPANSION,
                    base_params,
                )
            )

        return selections

    def get_template_by_name(self, name: str) -> QueryTemplate | None:
        """名前でテンプレートを取得します."""
        return ALL_TEMPLATES.get(name)

    def list_available_templates(self) -> list[str]:
        """利用可能なすべてのテンプレート名を一覧で返します."""
        return list(ALL_TEMPLATES.keys())

    def get_templates_by_category(
        self,
        category: TemplateCategory
    ) -> list[QueryTemplate]:
        """指定カテゴリのすべてのテンプレートを取得します."""
        return [
            template for template in ALL_TEMPLATES.values()
            if template.category == category
        ]
