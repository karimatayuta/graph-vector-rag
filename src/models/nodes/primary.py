"""主要ノードモデル: Slide, Group, Object."""

from pydantic import BaseModel, Field
from typing import Optional

from .enums import (
    Confidence,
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
    SlideType,
)


class Slide(BaseModel):
    """Slide ノードモデル."""

    id: str = Field(
        ..., description="Slide ID (e.g., 'slide_1' or 's01')"
    )
    title: Optional[str] = Field(
        None, description="Slide title"
    )
    page_number: int | None = Field(
        None, ge=1, description="Page number"
    )
    slide_type: Optional[SlideType | str] = Field(
        None, description="Type of slide"
    )
    subject: Optional[str] = Field(
        None, description="Subject of the slide"
    )
    layout: Optional[LayoutType | str] = Field(
        None, description="Layout type"
    )
    message: Optional[str] = Field(
        None, description="Main message of the slide"
    )
    information_flow: Optional[InformationFlow | str] = Field(
        None, description="Information flow type"
    )
    object_count: int | None = Field(
        None, ge=0, description="Number of objects"
    )
    group_count: int | None = Field(
        None, ge=0, description="Number of groups"
    )
    # 検索指向の抽出で追加されたプロパティ
    role: Optional[SlideRole | str] = Field(
        None, description="Role in presentation (e.g., 導入, 詳細, 結論)"
    )
    summary: Optional[str] = Field(
        None, description="Summary of the slide (2-3 sentences)"
    )
    key_message: Optional[str] = Field(
        None, description="Key message of the slide (1 sentence)"
    )
    tone: Optional[SlideTone | str] = Field(
        None, description="Tone of the slide"
    )
    tags: list[str] | None = Field(
        None, description="Tags for filtering (time, region, category)"
    )

    model_config = {"extra": "allow"}


class Group(BaseModel):
    """Group ノードモデル."""

    id: str = Field(
        ..., description="Group ID"
    )
    name: Optional[str] = Field(
        None, description="Group name"
    )
    group_type: Optional[GroupType | str] = Field(
        None, description="Type of group"
    )
    grouping_basis: list[GroupingBasis | str] | None = Field(
        None, description="Basis for grouping"
    )
    internal_layout: Optional[InternalLayout | str] = Field(
        None, description="Internal layout"
    )
    dependency_chain: Optional[str] = Field(
        None, description="Dependency chain description"
    )
    role: Optional[str] = Field(
        None, description="Role of the group"
    )
    position: Optional[Position | str] = Field(
        None, description="Position on slide"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    color: Optional[str] = Field(
        None, description="Color of the group"
    )
    # 検索指向の抽出で追加されたプロパティ
    summary: Optional[str] = Field(
        None, description="Summary of the group (1 sentence)"
    )
    tags: list[str] | None = Field(
        None, description="Tags for filtering"
    )

    model_config = {"extra": "allow"}


class Object(BaseModel):
    """Object ノードモデル."""

    id: str = Field(
        ..., description="Object ID"
    )
    additional_labels: list[ObjectLabel | str] | None = Field(
        None, description="Additional labels (e.g., TextBox, Shape)"
    )
    type: Optional[ObjectType | str] = Field(
        None, description="Type of object"
    )
    is_connector: bool = Field(
        False, description="Whether this is a connector"
    )
    text: Optional[str] = Field(
        None, description="Text content"
    )
    description: Optional[str] = Field(
        None, description="Description of the object"
    )
    position: Optional[Position | str] = Field(
        None, description="Position on slide"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    fill_color: Optional[str] = Field(
        None, description="Fill color"
    )
    role: Optional[str] = Field(
        None, description="Role of the object"
    )
    shape_type: Optional[str] = Field(
        None, description="Shape type for shape objects"
    )
    embedding: list[float] | None = Field(
        None, description="Vector embedding for semantic search"
    )
    # 検索指向の抽出で追加されたプロパティ
    tags: list[str] | None = Field(
        None, description="Tags for filtering"
    )
    is_conclusion: bool = Field(
        False, description="Whether this states a conclusion"
    )
    is_evidence: bool = Field(
        False, description="Whether this contains evidence data"
    )
    quotable_text: Optional[str] = Field(
        None, description="Quotable text for citation"
    )

    model_config = {"extra": "allow"}
