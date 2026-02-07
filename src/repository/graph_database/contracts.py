"""グラフDBリポジトリの CRUD 操作で使用するコア契約と値オブジェクト."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


PropertyMap = dict[str, Any]


@dataclass(frozen=True)
class NodeSelector:
    """ノード CRUD 操作用のセレクター."""

    label: str
    filters: PropertyMap = field(default_factory=dict)


@dataclass(frozen=True)
class EdgeSelector:
    """エッジ CRUD 操作用のセレクター."""

    rel_type: str | None = None
    from_filters: PropertyMap = field(default_factory=dict)
    to_filters: PropertyMap = field(default_factory=dict)


@dataclass(frozen=True)
class CRUDResult:
    """影響件数を持つ汎用 CRUD 結果."""

    count: int
