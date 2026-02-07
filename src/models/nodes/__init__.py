"""グラフノード用の Pydantic モデル.

このパッケージはドメインごとに整理されたノードモデルを提供します:
- enums: ノードプロパティ用の列挙型
- primary: 構造の中核ノード (Slide, Group, Object)
- content: コンテンツ由来のノード (Fact, Definition, Action)
- analysis: 分析由来のノード (Comparison, Insight)
- data: コンテナモデル (GraphData)
"""

# 後方互換性のために全モデルを再エクスポート
from .enums import (
    ActionPriority,
    ActionStatus,
    Confidence,
    FactType,
    GroupType,
    GroupingBasis,
    InformationFlow,
    InternalLayout,
    LayoutType,
    ObjectLabel,
    ObjectType,
    Position,
    SlideRole,
    SlideTone,
    SourceType,
    SlideType,
)
from .primary import Group, Object, Slide
from .content import Action, Definition, Fact
from .analysis import Comparison, Insight
from .data import GraphData

__all__ = [
    # 列挙型
    "SlideType",
    "SlideRole",
    "SlideTone",
    "FactType",
    "ActionStatus",
    "ActionPriority",
    "SourceType",
    "LayoutType",
    "InformationFlow",
    "Position",
    "ObjectType",
    "ObjectLabel",
    "Confidence",
    "GroupType",
    "GroupingBasis",
    "InternalLayout",
    # 主要ノード
    "Slide",
    "Group",
    "Object",
    # コンテンツノード
    "Fact",
    "Definition",
    "Action",
    # 分析ノード
    "Comparison",
    "Insight",
    # コンテナ
    "GraphData",
]
