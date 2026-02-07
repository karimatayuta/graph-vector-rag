"""分析由来のノードモデル: Comparison, Insight."""

from pydantic import BaseModel, Field
from typing import Optional

from .enums import Confidence, SourceType


class Comparison(BaseModel):
    """Comparison ノードモデル: A 対 B の比較."""

    id: str = Field(
        ..., description="Comparison ID (e.g., 's01-cmp-001')"
    )
    subject_a: Optional[str] = Field(
        None, description="Subject A"
    )
    subject_b: Optional[str] = Field(
        None, description="Subject B"
    )
    comparison_axis: list[str] | None = Field(
        None, description="Axes of comparison"
    )
    summary: Optional[str] = Field(
        None, description="Summary of comparison"
    )
    raw_text: Optional[str] = Field(
        None, description="Original text"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    source_object_ids: list[str] | None = Field(
        None, description="Source object IDs for MENTIONS edges"
    )

    model_config = {"extra": "allow"}


class Insight(BaseModel):
    """Insight ノードモデル: グラフや表から得られる観察と示唆."""

    id: str = Field(
        ..., description="Insight ID (e.g., 's01-ins-001')"
    )
    observation: Optional[str] = Field(
        None, description="Factual observation"
    )
    implication: Optional[str] = Field(
        None, description="Interpretation/implication"
    )
    source_type: Optional[SourceType | str] = Field(
        None, description="Source type"
    )
    confidence: Optional[Confidence | str] = Field(
        None, description="Confidence level"
    )
    source_object_id: Optional[str] = Field(
        None, description="Source object ID for MENTIONS edge"
    )

    model_config = {"extra": "allow"}
