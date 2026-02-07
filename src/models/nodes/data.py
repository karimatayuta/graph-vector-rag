"""グラフデータのコンテナモデル."""

from pydantic import BaseModel, Field

from .primary import Slide, Group, Object
from .content import Fact, Definition, Action
from .analysis import Comparison, Insight


class GraphData(BaseModel):
    """全グラフデータのコンテナ."""

    slides: list[Slide] = Field(
        default_factory=list
    )
    groups: list[Group] = Field(
        default_factory=list
    )
    objects: list[Object] = Field(
        default_factory=list
    )
    facts: list[Fact] = Field(
        default_factory=list
    )
    definitions: list[Definition] = Field(
        default_factory=list
    )
    actions: list[Action] = Field(
        default_factory=list
    )
    comparisons: list[Comparison] = Field(
        default_factory=list
    )
    insights: list[Insight] = Field(
        default_factory=list
    )
