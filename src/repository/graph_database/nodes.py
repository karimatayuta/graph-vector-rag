"""Neo4j グラフデータベースのノード固有操作."""

from __future__ import annotations

from typing import Any

from ...models.nodes import (
    Action,
    Comparison,
    Definition,
    Fact,
    FactType,
    Group,
    Insight,
    Object,
    ObjectLabel,
    Slide,
)
from .connection import Neo4jConnection
from .crud import GenericCRUD


class NodeOperations:
    """単体操作とバルク操作を含むノード固有の操作を提供するクラスです."""

    _OBJECT_LABEL_VALUES: tuple[str, ...] = tuple(label.value for label in ObjectLabel)
    _FACT_TYPE_VALUES: tuple[str, ...] = tuple(fact_type.value for fact_type in FactType)

    def __init__(self, connection: Neo4jConnection) -> None:
        """接続を指定してノード操作を初期化する.

        Args:
            connection: Neo4jConnection インスタンス。
        """
        self._conn = connection
        self._crud = GenericCRUD(connection)

    @classmethod
    def _object_label_setters(cls) -> str:
        """既知の ObjectLabel 値に対する Cypher FOREACH 句を構築する."""
        return "\n".join(
            "        FOREACH (_ IN CASE WHEN "
            f"'{label}' IN row.labels THEN [1] ELSE [] END | SET o:{label})"
            for label in cls._OBJECT_LABEL_VALUES
        )

    @classmethod
    def _fact_type_setters(cls) -> str:
        """既知の FactType 値に対する Cypher FOREACH 句を構築する."""
        return "\n".join(
            "        FOREACH (_ IN CASE WHEN "
            f"row.fact_type = '{fact_type}' THEN [1] ELSE [] END | SET f:{fact_type})"
            for fact_type in cls._FACT_TYPE_VALUES
        )

    def _bulk_upsert_nodes(self, label: str, rows: list[dict[str, Any]]) -> int:
        """MERGE を使用してノードを id ベースで一括 upsert する."""
        if not rows:
            return 0

        query = f"""
        UNWIND $rows AS row
        WITH row
        WHERE row.id IS NOT NULL
        MERGE (n:{label} {{id: row.id}})
        SET n += row.props
        RETURN count(DISTINCT n) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_slides(self, slides: list[Slide]) -> int:
        """Slide ノードを一括 upsert する."""
        rows = [{"id": slide.id, "props": self._crud._to_props(slide)} for slide in slides]
        return self._bulk_upsert_nodes("Slide", rows)

    def bulk_upsert_groups(self, groups: list[Group]) -> int:
        """Group ノードを一括 upsert する."""
        rows = [{"id": group.id, "props": self._crud._to_props(group)} for group in groups]
        return self._bulk_upsert_nodes("Group", rows)

    def bulk_upsert_objects(self, objects: list[Object]) -> int:
        """Object ノードを一括 upsert し、既知の追加ラベルを付与する."""
        if not objects:
            return 0

        rows: list[dict[str, Any]] = []
        for obj in objects:
            rows.append(
                {
                    "id": obj.id,
                    "props": self._crud._to_props(obj, exclude={"additional_labels"}),
                    "labels": [str(label) for label in (obj.additional_labels or [])],
                }
            )

        query = f"""
        UNWIND $rows AS row
        WITH row
        WHERE row.id IS NOT NULL
        MERGE (o:Object {{id: row.id}})
        SET o += row.props
        WITH o, row
{self._object_label_setters()}
        RETURN count(DISTINCT o) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_facts(self, facts: list[Fact]) -> int:
        """Fact ノードを一括 upsert し、fact_type ラベルを付与する."""
        if not facts:
            return 0

        rows: list[dict[str, Any]] = []
        for fact in facts:
            props = self._crud._to_props(fact, exclude={"source_object_id"})
            rows.append(
                {
                    "id": fact.id,
                    "props": props,
                    "fact_type": props.get("fact_type"),
                }
            )

        query = f"""
        UNWIND $rows AS row
        WITH row
        WHERE row.id IS NOT NULL
        MERGE (f:Fact {{id: row.id}})
        SET f += row.props
        WITH f, row
{self._fact_type_setters()}
        RETURN count(DISTINCT f) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_definitions(self, definitions: list[Definition]) -> int:
        """Definition ノードを一括 upsert する."""
        rows = [
            {"id": definition.id, "props": self._crud._to_props(definition, exclude={"source_object_id"})}
            for definition in definitions
        ]
        return self._bulk_upsert_nodes("Definition", rows)

    def bulk_upsert_actions(self, actions: list[Action]) -> int:
        """Action ノードを一括 upsert する."""
        rows = [
            {
                "id": action.id,
                "props": self._crud._to_props(action, exclude={"source_object_id", "depends_on_action"}),
            }
            for action in actions
        ]
        return self._bulk_upsert_nodes("Action", rows)

    def bulk_upsert_comparisons(self, comparisons: list[Comparison]) -> int:
        """Comparison ノードを一括 upsert する."""
        rows = [
            {"id": comparison.id, "props": self._crud._to_props(comparison, exclude={"source_object_ids"})}
            for comparison in comparisons
        ]
        return self._bulk_upsert_nodes("Comparison", rows)

    def bulk_upsert_insights(self, insights: list[Insight]) -> int:
        """Insight ノードを一括 upsert する."""
        rows = [
            {"id": insight.id, "props": self._crud._to_props(insight, exclude={"source_object_id"})}
            for insight in insights
        ]
        return self._bulk_upsert_nodes("Insight", rows)

    def create_slide(self, slide: Slide) -> dict[str, Any]:
        """Slide ノードを作成する.

        Args:
            slide: Slide モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = slide.model_dump(exclude_none=True)
        query = "CREATE (s:Slide $props) RETURN s"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_group(self, group: Group) -> dict[str, Any]:
        """Group ノードを作成する.

        Args:
            group: Group モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = group.model_dump(exclude_none=True)
        query = "CREATE (g:Group $props) RETURN g"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_object(self, obj: Object) -> dict[str, Any]:
        """Object ノードをオプションの追加ラベル付きで作成する.

        Args:
            obj: Object モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = obj.model_dump(exclude_none=True, exclude={"additional_labels"})
        additional_labels = obj.additional_labels or []

        if additional_labels:
            # 動的ラベリングを使って追加ラベル付きで作成する
            labels = ["Object"] + [str(label) for label in additional_labels]
            label_str = ":".join(labels)
            query = f"CREATE (o:{label_str} $props) RETURN o"
        else:
            query = "CREATE (o:Object $props) RETURN o"

        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_fact(self, fact: Fact) -> dict[str, Any]:
        """Fact ノードを fact_type に基づくオプションの追加ラベル付きで作成する.

        Args:
            fact: Fact モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = fact.model_dump(exclude_none=True, exclude={"source_object_id"})
        fact_type = props.get("fact_type")

        if fact_type and str(fact_type) in self._FACT_TYPE_VALUES:
            query = f"CREATE (f:Fact:{fact_type} $props) RETURN f"
        else:
            query = "CREATE (f:Fact $props) RETURN f"

        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_definition(self, definition: Definition) -> dict[str, Any]:
        """Definition ノードを作成する.

        Args:
            definition: Definition モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = definition.model_dump(exclude_none=True, exclude={"source_object_id"})
        query = "CREATE (d:Definition $props) RETURN d"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_action(self, action: Action) -> dict[str, Any]:
        """Action ノードを作成する.

        Args:
            action: Action モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = action.model_dump(exclude_none=True, exclude={"source_object_id", "depends_on_action"})
        query = "CREATE (a:Action $props) RETURN a"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_comparison(self, comparison: Comparison) -> dict[str, Any]:
        """Comparison ノードを作成する.

        Args:
            comparison: Comparison モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = comparison.model_dump(exclude_none=True, exclude={"source_object_ids"})
        query = "CREATE (c:Comparison $props) RETURN c"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def create_insight(self, insight: Insight) -> dict[str, Any]:
        """Insight ノードを作成する.

        Args:
            insight: Insight モデルのインスタンス。

        Returns:
            作成されたノードのデータ。
        """
        props = insight.model_dump(exclude_none=True, exclude={"source_object_id"})
        query = "CREATE (i:Insight $props) RETURN i"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}
