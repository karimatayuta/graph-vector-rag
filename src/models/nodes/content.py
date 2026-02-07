"""コンテンツ由来のノードモデル: Fact, Definition, Action."""

from pydantic import BaseModel, Field
from typing import Optional

from .enums import ActionPriority, ActionStatus, Confidence, FactType


class Fact(BaseModel):
    """Fact ノードモデル: 事実情報（数値、日付、人名、KPI など）."""

    id: str = Field(
        ..., description="Fact ID (e.g., 's01-fact-001')"
    )
    fact_type: Optional[FactType | str] = Field(
        None, description="Type of fact"
    )
    name: Optional[str] = Field(
        None, description="What this fact is about (e.g., '売上目標')"
    )
    value: Optional[str] = Field(
        None, description="The value itself (e.g., '100億円')"
    )
    raw_text: Optional[str] = Field(
        None, description="Original text"
    )
    unit: Optional[str] = Field(
        None, description="Unit if applicable"
    )
    time_scope: Optional[str] = Field(
        None, description="Time scope if applicable"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    source_object_id: Optional[str] = Field(
        None, description="Source object ID for MENTIONS edge"
    )

    model_config = {"extra": "allow"}


class Definition(BaseModel):
    """Definition ノードモデル: 資料中で定義されている用語."""

    id: str = Field(
        ..., description="Definition ID (e.g., 's01-def-001')"
    )
    term: Optional[str] = Field(
        None, description="The term being defined"
    )
    definition_text: Optional[str] = Field(
        None, description="The definition text"
    )
    context: Optional[str] = Field(
        None, description="Context or supplementary info"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    source_object_id: Optional[str] = Field(
        None, description="Source object ID for MENTIONS edge"
    )

    model_config = {"extra": "allow"}


class Action(BaseModel):
    """Action ノードモデル: タスク、TODO、アクションアイテム."""

    id: str = Field(
        ..., description="Action ID (e.g., 's01-act-001')"
    )
    task: Optional[str] = Field(
        None, description="Task description"
    )
    owner: Optional[str] = Field(
        None, description="Person responsible"
    )
    due_date: Optional[str] = Field(
        None, description="Due date"
    )
    status: Optional[ActionStatus | str] = Field(
        None, description="Status"
    )
    priority: Optional[ActionPriority | str] = Field(
        None, description="Priority"
    )
    raw_text: Optional[str] = Field(
        None, description="Original text"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    source_object_id: Optional[str] = Field(
        None, description="Source object ID for MENTIONS edge"
    )
    depends_on_action: Optional[str] = Field(
        None, description="Preceding action ID for DEPENDS_ON_ACTION edge"
    )

    model_config = {"extra": "allow"}
