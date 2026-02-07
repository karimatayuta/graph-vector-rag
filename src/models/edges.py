"""グラフエッジ用の Pydantic モデル."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class RoleInGroup(str, Enum):
    """グループ内での役割."""

    HEADING = "見出し"
    BODY = "本文"
    MAIN = "主要要素"
    SUPPLEMENT = "補足"
    ICON = "アイコン"
    DATA = "データ"
    CONNECTOR = "コネクタ"
    DECORATION = "装飾"
    SEPARATOR = "区切り"


class RelationType(str, Enum):
    """DEPENDS_ON エッジの関係種別."""

    # シーケンス型
    BEFORE_AFTER = "前後"
    INPUT_OUTPUT = "入出力"
    STAGE_TRANSITION = "段階遷移"

    # ロジック型
    CAUSE_EFFECT = "原因→結果"
    CONDITION_CONSEQUENCE = "条件→帰結"
    EVIDENCE_CLAIM = "根拠→主張"
    PROBLEM_SOLUTION = "問題→解決"

    # 構造型
    PARENT_CHILD = "親子（包含）"
    PARALLEL = "同列（並列）"
    MASTER_SLAVE = "主従"
    CONTRAST = "対比"
    BRANCH = "分岐"
    AGGREGATION = "集約"

    # 説明型
    LABELING = "ラベル付け"
    ANNOTATION = "注釈・補足"
    LEGEND = "凡例"
    NUMERIC_EVIDENCE = "数値根拠"


class EndpointType(str, Enum):
    """CONNECTS エッジのエンドポイント種別."""

    START = "start"
    END = "end"
    UNDIRECTED = "undirected"


class ConnectorType(str, Enum):
    """コネクタの種別."""

    ARROW_SOLID = "矢印（実線）"
    ARROW_DASHED = "矢印（破線）"
    LINE_SOLID = "線（実線）"
    LINE_DASHED = "線（破線）"
    L_CONNECTOR = "L字コネクタ"
    CURVED_CONNECTOR = "曲線コネクタ"


class BaseEdge(BaseModel):
    """全エッジの基底クラス."""

    from_id: str = Field(
        ..., description="Source node ID"
    )
    to_id: str = Field(
        ..., description="Target node ID"
    )

    model_config = {"extra": "allow"}


class HasGroupEdge(BaseEdge):
    """Slide -> Group: スライドがこのグループを含む."""

    label: str = Field(
        default="HAS_GROUP", frozen=True
    )


class MemberOfEdge(BaseEdge):
    """Object -> Group: オブジェクトがこのグループに所属する."""

    label: str = Field(
        default="MEMBER_OF", frozen=True
    )
    role_in_group: Optional[RoleInGroup | str] = Field(
        None, description="Role within the group"
    )


class OnSlideEdge(BaseEdge):
    """Object -> Slide: オブジェクトがこのスライド上にある."""

    label: str = Field(
        default="ON_SLIDE", frozen=True
    )


class ParentOfEdge(BaseEdge):
    """Object -> Object: 視覚的な包含関係（親が子を含む）."""

    label: str = Field(
        default="PARENT_OF", frozen=True
    )


class DependsOnEdge(BaseEdge):
    """Object -> Object: 意味的な依存関係（下流 -> 上流）."""

    label: str = Field(
        default="DEPENDS_ON", frozen=True
    )
    via: Optional[str] = Field(
        None, description="Connector object ID, or 'direct' for direct contact"
    )
    relation_type: Optional[RelationType | str] = Field(
        None, alias="type", description="Type of dependency relation"
    )
    description: Optional[str] = Field(
        None, description="Description of the dependency"
    )
    confidence: Optional[str] = Field(
        None, description="Confidence level"
    )


class ConnectsEdge(BaseEdge):
    """Connector Object -> Target Object: 物理的な接続のエンドポイント."""

    label: str = Field(
        default="CONNECTS", frozen=True
    )
    endpoint: Optional[EndpointType | str] = Field(
        None, alias="role", description="Endpoint type (start/end/undirected)"
    )
    connector_type: Optional[ConnectorType | str] = Field(
        None, description="Type of connector"
    )


class GroupDependsOnEdge(BaseEdge):
    """Group -> Group: グループレベルの依存関係."""

    label: str = Field(
        default="GROUP_DEPENDS_ON", frozen=True
    )
    backed_by: list[str] | None = Field(
        None, description="Object-level DEPENDS_ON edges that back this group dependency"
    )
    relation_type: Optional[RelationType | str] = Field(
        None, description="Type of dependency relation"
    )
    description: Optional[str] = Field(
        None, description="Description of the dependency"
    )


class ContainsSlideEdge(BaseEdge):
    """Presentation -> Slide: プレゼンテーションがこのスライドを含む."""

    label: str = Field(
        default="CONTAINS_SLIDE", frozen=True
    )
    slide_order: int | None = Field(
        None, ge=1, description="Order of the slide"
    )


class ChildGroupOfEdge(BaseEdge):
    """Child Group -> Parent Group: グループのネスト構造."""

    label: str = Field(
        default="CHILD_GROUP_OF", frozen=True
    )


class MentionsEdge(BaseEdge):
    """Object -> Fact/Definition/Action/Comparison/Insight: エンティティへの言及."""

    label: str = Field(
        default="MENTIONS", frozen=True
    )
    mention_type: Optional[str] = Field(
        None, description="Type of mention: 'primary' (main source) or 'reference' (just references)"
    )


class EvidenceForEdge(BaseEdge):
    """Object -> Fact/Insight: エビデンスを提供する."""

    label: str = Field(
        default="EVIDENCE_FOR", frozen=True
    )
    quotable_text: Optional[str] = Field(
        None, description="Quotable text from the source"
    )


class DependsOnActionEdge(BaseEdge):
    """Action -> Action: アクション間の依存関係."""

    label: str = Field(
        default="DEPENDS_ON_ACTION", frozen=True
    )
    dependency_type: Optional[str] = Field(
        None, description="Type of dependency: 'blocking' or 'related'"
    )


class EdgeData(BaseModel):
    """全エッジデータのコンテナ."""

    has_group: list[HasGroupEdge] = Field(
        default_factory=list
    )
    member_of: list[MemberOfEdge] = Field(
        default_factory=list
    )
    on_slide: list[OnSlideEdge] = Field(
        default_factory=list
    )
    parent_of: list[ParentOfEdge] = Field(
        default_factory=list
    )
    depends_on: list[DependsOnEdge] = Field(
        default_factory=list
    )
    connects: list[ConnectsEdge] = Field(
        default_factory=list
    )
    group_depends_on: list[GroupDependsOnEdge] = Field(
        default_factory=list
    )
    contains_slide: list[ContainsSlideEdge] = Field(
        default_factory=list
    )
    child_group_of: list[ChildGroupOfEdge] = Field(
        default_factory=list
    )
    mentions: list[MentionsEdge] = Field(
        default_factory=list
    )
    evidence_for: list[EvidenceForEdge] = Field(
        default_factory=list
    )
    depends_on_action: list[DependsOnActionEdge] = Field(
        default_factory=list
    )
