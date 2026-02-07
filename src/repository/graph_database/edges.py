"""Neo4j グラフデータベースのエッジ操作."""

from __future__ import annotations

from typing import Any

from ...models.edges import (
    ChildGroupOfEdge,
    ContainsSlideEdge,
    HasGroupEdge,
    MemberOfEdge,
    OnSlideEdge,
    DependsOnEdge,
    ConnectsEdge,
    GroupDependsOnEdge,
    ParentOfEdge,
    MentionsEdge,
    EvidenceForEdge,
    DependsOnActionEdge,
)
from .connection import Neo4jConnection
from .crud import GenericCRUD


class EdgeOperations:
    """単体およびバルク操作を含むエッジ固有のオペレーション."""

    def __init__(self, connection: Neo4jConnection) -> None:
        """コネクションを使ってエッジ操作を初期化します.

        Args:
            connection: Neo4j コネクションインスタンス。
        """
        self._conn = connection
        self._crud = GenericCRUD(connection)

    def bulk_upsert_has_group(self, edges: list[HasGroupEdge]) -> int:
        """HAS_GROUP リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [{"from_id": edge.from_id, "to_id": edge.to_id} for edge in edges]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id
        MATCH (s:Slide {id: from_id})
        MATCH (g:Group {id: to_id})
        MERGE (s)-[:HAS_GROUP]->(g)
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_member_of(self, edges: list[MemberOfEdge]) -> int:
        """MEMBER_OF リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": (
                    {"role_in_group": str(edge.role_in_group)}
                    if edge.role_in_group
                    else {}
                ),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (o:Object {id: from_id})
        MATCH (g:Group {id: to_id})
        MERGE (o)-[r:MEMBER_OF]->(g)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_on_slide(self, edges: list[OnSlideEdge]) -> int:
        """ON_SLIDE リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [{"from_id": edge.from_id, "to_id": edge.to_id} for edge in edges]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id
        MATCH (o:Object {id: from_id})
        MATCH (s:Slide {id: to_id})
        MERGE (o)-[:ON_SLIDE]->(s)
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_parent_of(self, edges: list[ParentOfEdge]) -> int:
        """PARENT_OF リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [{"from_id": edge.from_id, "to_id": edge.to_id} for edge in edges]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id
        MATCH (parent:Object {id: from_id})
        MATCH (child:Object {id: to_id})
        MERGE (parent)-[:PARENT_OF]->(child)
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_depends_on(self, edges: list[DependsOnEdge]) -> int:
        """DEPENDS_ON リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows: list[dict[str, Any]] = []
        for edge in edges:
            props = edge.model_dump(mode="json", exclude_none=True, exclude={"from_id", "to_id", "label"})
            if "relation_type" in props:
                props["type"] = props.pop("relation_type")
            rows.append({"from_id": edge.from_id, "to_id": edge.to_id, "props": props})

        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (from:Object {id: from_id})
        MATCH (to:Object {id: to_id})
        MERGE (from)-[r:DEPENDS_ON]->(to)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_connects(self, edges: list[ConnectsEdge]) -> int:
        """CONNECTS リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows: list[dict[str, Any]] = []
        for edge in edges:
            props = edge.model_dump(mode="json", exclude_none=True, exclude={"from_id", "to_id", "label"})
            if "endpoint" in props:
                props["role"] = props.pop("endpoint")
            rows.append({"from_id": edge.from_id, "to_id": edge.to_id, "props": props})

        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (connector:Object {id: from_id})
        MATCH (target:Object {id: to_id})
        MERGE (connector)-[r:CONNECTS]->(target)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_group_depends_on(self, edges: list[GroupDependsOnEdge]) -> int:
        """GROUP_DEPENDS_ON リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": edge.model_dump(mode="json", exclude_none=True, exclude={"from_id", "to_id", "label"}),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (from:Group {id: from_id})
        MATCH (to:Group {id: to_id})
        MERGE (from)-[r:GROUP_DEPENDS_ON]->(to)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_contains_slide(self, edges: list[ContainsSlideEdge]) -> int:
        """CONTAINS_SLIDE リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": (
                    {"slide_order": edge.slide_order}
                    if edge.slide_order is not None
                    else {}
                ),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (p {id: from_id})
        MATCH (s:Slide {id: to_id})
        MERGE (p)-[r:CONTAINS_SLIDE]->(s)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_child_group_of(self, edges: list[ChildGroupOfEdge]) -> int:
        """CHILD_GROUP_OF リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [{"from_id": edge.from_id, "to_id": edge.to_id} for edge in edges]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id
        MATCH (child:Group {id: from_id})
        MATCH (parent:Group {id: to_id})
        MERGE (child)-[:CHILD_GROUP_OF]->(parent)
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_mentions(self, edges: list[MentionsEdge]) -> int:
        """MENTIONS リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": (
                    {"mention_type": edge.mention_type}
                    if edge.mention_type
                    else {}
                ),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (o {id: from_id})
        MATCH (target {id: to_id})
        MERGE (o)-[r:MENTIONS]->(target)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_evidence_for(self, edges: list[EvidenceForEdge]) -> int:
        """EVIDENCE_FOR リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": (
                    {"quotable_text": edge.quotable_text}
                    if edge.quotable_text
                    else {}
                ),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (o:Object {id: from_id})
        MATCH (target {id: to_id})
        MERGE (o)-[r:EVIDENCE_FOR]->(target)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def bulk_upsert_depends_on_action(self, edges: list[DependsOnActionEdge]) -> int:
        """DEPENDS_ON_ACTION リレーションシップを一括 upsert します."""
        if not edges:
            return 0

        rows = [
            {
                "from_id": edge.from_id,
                "to_id": edge.to_id,
                "props": (
                    {"dependency_type": edge.dependency_type}
                    if edge.dependency_type
                    else {}
                ),
            }
            for edge in edges
        ]
        query = """
        UNWIND $rows AS row
        WITH DISTINCT row.from_id AS from_id, row.to_id AS to_id, row.props AS props
        MATCH (a1:Action {id: from_id})
        MATCH (a2:Action {id: to_id})
        MERGE (a1)-[r:DEPENDS_ON_ACTION]->(a2)
        SET r += props
        RETURN count(*) AS count
        """
        return self._crud._count_from_result(self._conn.execute_write(query, {"rows": rows}))

    def create_has_group(self, edge: HasGroupEdge) -> dict[str, Any]:
        """HAS_GROUP リレーションシップを作成します.

        Args:
            edge: HasGroupEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        query = """
        MATCH (s:Slide {id: $slide_id})
        MATCH (g:Group {id: $group_id})
        CREATE (s)-[r:HAS_GROUP]->(g)
        RETURN r
        """
        result = self._conn.execute_write(
            query, {"slide_id": edge.from_id, "group_id": edge.to_id}
        )
        return result[0] if result else {}

    def create_member_of(self, edge: MemberOfEdge) -> dict[str, Any]:
        """MEMBER_OF リレーションシップを作成します.

        Args:
            edge: MemberOfEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = {}
        if edge.role_in_group:
            props["role_in_group"] = str(edge.role_in_group)

        query = """
        MATCH (o:Object {id: $object_id})
        MATCH (g:Group {id: $group_id})
        CREATE (o)-[r:MEMBER_OF $props]->(g)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"object_id": edge.from_id, "group_id": edge.to_id, "props": props},
        )
        return result[0] if result else {}

    def create_on_slide(self, edge: OnSlideEdge) -> dict[str, Any]:
        """ON_SLIDE リレーションシップを作成します.

        Args:
            edge: OnSlideEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        query = """
        MATCH (o:Object {id: $object_id})
        MATCH (s:Slide {id: $slide_id})
        CREATE (o)-[r:ON_SLIDE]->(s)
        RETURN r
        """
        result = self._conn.execute_write(
            query, {"object_id": edge.from_id, "slide_id": edge.to_id}
        )
        return result[0] if result else {}

    def create_depends_on(self, edge: DependsOnEdge) -> dict[str, Any]:
        """DEPENDS_ON リレーションシップを作成します.

        Args:
            edge: DependsOnEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = edge.model_dump(
            exclude_none=True, exclude={"from_id", "to_id", "label"}
        )
        # エイリアス処理: type -> relation_type
        if "relation_type" in props:
            props["type"] = props.pop("relation_type")

        query = """
        MATCH (from:Object {id: $from_id})
        MATCH (to:Object {id: $to_id})
        CREATE (from)-[r:DEPENDS_ON $props]->(to)
        RETURN r
        """
        result = self._conn.execute_write(
            query, {"from_id": edge.from_id, "to_id": edge.to_id, "props": props}
        )
        return result[0] if result else {}

    def create_connects(self, edge: ConnectsEdge) -> dict[str, Any]:
        """CONNECTS リレーションシップを作成します.

        Args:
            edge: ConnectsEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = edge.model_dump(
            exclude_none=True, exclude={"from_id", "to_id", "label"}
        )
        # エイリアス処理: role -> endpoint
        if "endpoint" in props:
            props["role"] = props.pop("endpoint")

        query = """
        MATCH (connector:Object {id: $connector_id})
        MATCH (target:Object {id: $target_id})
        CREATE (connector)-[r:CONNECTS $props]->(target)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"connector_id": edge.from_id, "target_id": edge.to_id, "props": props},
        )
        return result[0] if result else {}

    def create_group_depends_on(self, edge: GroupDependsOnEdge) -> dict[str, Any]:
        """GROUP_DEPENDS_ON リレーションシップを作成します.

        Args:
            edge: GroupDependsOnEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = edge.model_dump(
            exclude_none=True, exclude={"from_id", "to_id", "label"}
        )

        query = """
        MATCH (from:Group {id: $from_id})
        MATCH (to:Group {id: $to_id})
        CREATE (from)-[r:GROUP_DEPENDS_ON $props]->(to)
        RETURN r
        """
        result = self._conn.execute_write(
            query, {"from_id": edge.from_id, "to_id": edge.to_id, "props": props}
        )
        return result[0] if result else {}

    def create_parent_of(self, edge: ParentOfEdge) -> dict[str, Any]:
        """PARENT_OF リレーションシップを作成します.

        Args:
            edge: ParentOfEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        query = """
        MATCH (parent:Object {id: $parent_id})
        MATCH (child:Object {id: $child_id})
        CREATE (parent)-[r:PARENT_OF]->(child)
        RETURN r
        """
        result = self._conn.execute_write(
            query, {"parent_id": edge.from_id, "child_id": edge.to_id}
        )
        return result[0] if result else {}

    def create_mentions(self, edge: MentionsEdge) -> dict[str, Any]:
        """MENTIONS リレーションシップを作成します (Object -> Fact/Definition/Action/Comparison/Insight).

        Args:
            edge: MentionsEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = {}
        if edge.mention_type:
            props["mention_type"] = edge.mention_type

        query = """
        MATCH (o {id: $from_id})
        MATCH (target {id: $to_id})
        CREATE (o)-[r:MENTIONS $props]->(target)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"from_id": edge.from_id, "to_id": edge.to_id, "props": props},
        )
        return result[0] if result else {}

    def create_evidence_for(self, edge: EvidenceForEdge) -> dict[str, Any]:
        """EVIDENCE_FOR リレーションシップを作成します (Object -> Fact/Insight).

        Args:
            edge: EvidenceForEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = {}
        if edge.quotable_text:
            props["quotable_text"] = edge.quotable_text

        query = """
        MATCH (o:Object {id: $from_id})
        MATCH (target {id: $to_id})
        CREATE (o)-[r:EVIDENCE_FOR $props]->(target)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"from_id": edge.from_id, "to_id": edge.to_id, "props": props},
        )
        return result[0] if result else {}

    def create_depends_on_action(self, edge: DependsOnActionEdge) -> dict[str, Any]:
        """DEPENDS_ON_ACTION リレーションシップを作成します (Action -> Action).

        Args:
            edge: DependsOnActionEdge モデルインスタンス。

        Returns:
            作成されたリレーションシップのデータ。
        """
        props = {}
        if edge.dependency_type:
            props["dependency_type"] = edge.dependency_type

        query = """
        MATCH (a1:Action {id: $from_id})
        MATCH (a2:Action {id: $to_id})
        CREATE (a1)-[r:DEPENDS_ON_ACTION $props]->(a2)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"from_id": edge.from_id, "to_id": edge.to_id, "props": props},
        )
        return result[0] if result else {}
