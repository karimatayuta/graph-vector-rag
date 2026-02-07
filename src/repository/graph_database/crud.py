"""Neo4j グラフデータベースの汎用 CRUD 操作."""

from __future__ import annotations

import re
from typing import Any

from .connection import Neo4jConnection


class GenericCRUD:
    """ノードとエッジに対する汎用 CRUD 操作を提供するクラスです."""

    _IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

    def __init__(self, connection: Neo4jConnection) -> None:
        """接続を指定して CRUD 操作を初期化する.

        Args:
            connection: Neo4jConnection インスタンス。
        """
        self._conn = connection

    @staticmethod
    def _to_props(model: Any, exclude: set[str] | None = None) -> dict[str, Any]:
        """Pydantic モデルを JSON シリアライズ可能なプロパティ辞書に変換する."""
        return model.model_dump(mode="json", exclude_none=True, exclude=exclude or set())

    @staticmethod
    def _count_from_result(result: list[dict[str, Any]]) -> int:
        """Cypher の実行結果から count フィールドを取得する."""
        if not result:
            return 0
        return int(result[0].get("count", 0))

    @classmethod
    def _validate_identifier(cls, value: str, kind: str) -> str:
        """Cypher の識別子に相当する値（ラベル、リレーションシップタイプ、キー）を検証する."""
        if not cls._IDENTIFIER_RE.match(value):
            raise ValueError(f"Invalid {kind}: {value!r}")
        return value

    @classmethod
    def _build_filter_clause(
        cls,
        alias: str,
        filters: dict[str, Any] | None,
        prefix: str,
    ) -> tuple[str, dict[str, Any]]:
        """ノードエイリアスに対する Cypher フィルター句とパラメーターを構築する."""
        if not filters:
            return "", {}

        conditions: list[str] = []
        params: dict[str, Any] = {}
        for key, value in filters.items():
            prop = cls._validate_identifier(str(key), "property key")
            param_name = f"{prefix}_{prop}"
            conditions.append(f"{alias}.{prop} = ${param_name}")
            params[param_name] = value

        return "WHERE " + " AND ".join(conditions), params

    def create_node(
        self,
        label: str,
        props: dict[str, Any],
        additional_labels: list[str] | None = None,
    ) -> dict[str, Any]:
        """汎用 CRUD インターフェースでノードを作成する."""
        base_label = self._validate_identifier(label, "node label")
        labels = [base_label]
        for add_label in additional_labels or []:
            labels.append(self._validate_identifier(add_label, "node label"))
        label_str = ":".join(labels)
        query = f"CREATE (n:{label_str} $props) RETURN n"
        result = self._conn.execute_write(query, {"props": props})
        return result[0] if result else {}

    def read_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """汎用 CRUD インターフェースでノードを読み取る."""
        safe_label = self._validate_identifier(label, "node label")
        where_clause, params = self._build_filter_clause("n", filters, "node")
        limit_clause = " LIMIT $limit" if limit is not None else ""
        if limit is not None:
            params["limit"] = int(limit)
        query = f"MATCH (n:{safe_label}) {where_clause} RETURN n{limit_clause}"
        return self._conn.execute_query(query, params)

    def update_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None,
        updates: dict[str, Any],
    ) -> int:
        """汎用 CRUD インターフェースでノードを更新する."""
        safe_label = self._validate_identifier(label, "node label")
        where_clause, params = self._build_filter_clause("n", filters, "node")
        params["updates"] = updates
        query = (
            f"MATCH (n:{safe_label}) {where_clause} "
            "SET n += $updates RETURN count(n) AS count"
        )
        return self._count_from_result(self._conn.execute_write(query, params))

    def delete_nodes(
        self,
        label: str,
        filters: dict[str, Any] | None = None,
        detach: bool = True,
    ) -> int:
        """汎用 CRUD インターフェースでノードを削除する."""
        safe_label = self._validate_identifier(label, "node label")
        where_clause, params = self._build_filter_clause("n", filters, "node")
        delete_clause = "DETACH DELETE node" if detach else "DELETE node"
        query = (
            f"MATCH (n:{safe_label}) {where_clause} "
            "WITH collect(n) AS nodes "
            f"FOREACH (node IN nodes | {delete_clause}) "
            "RETURN size(nodes) AS count"
        )
        return self._count_from_result(self._conn.execute_write(query, params))

    def create_edge(
        self,
        rel_type: str,
        from_label: str,
        from_id: str,
        to_label: str,
        to_id: str,
        props: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """汎用 CRUD インターフェースでリレーションシップを作成する."""
        safe_rel = self._validate_identifier(rel_type, "relationship type")
        safe_from = self._validate_identifier(from_label, "node label")
        safe_to = self._validate_identifier(to_label, "node label")
        query = f"""
        MATCH (from:{safe_from} {{id: $from_id}})
        MATCH (to:{safe_to} {{id: $to_id}})
        CREATE (from)-[r:{safe_rel} $props]->(to)
        RETURN r
        """
        result = self._conn.execute_write(
            query,
            {"from_id": from_id, "to_id": to_id, "props": props or {}},
        )
        return result[0] if result else {}

    def read_edges(
        self,
        rel_type: str | None = None,
        from_filters: dict[str, Any] | None = None,
        to_filters: dict[str, Any] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """汎用 CRUD インターフェースでリレーションシップを読み取る."""
        rel_pattern = ""
        if rel_type is not None:
            safe_rel = self._validate_identifier(rel_type, "relationship type")
            rel_pattern = f":{safe_rel}"

        from_where, from_params = self._build_filter_clause("a", from_filters, "from")
        to_where, to_params = self._build_filter_clause("b", to_filters, "to")
        where_parts = [part for part in (from_where, to_where) if part]
        where_clause = ""
        if where_parts:
            merged = " AND ".join(part.removeprefix("WHERE ") for part in where_parts)
            where_clause = f"WHERE {merged}"

        params = {**from_params, **to_params}
        limit_clause = " LIMIT $limit" if limit is not None else ""
        if limit is not None:
            params["limit"] = int(limit)

        query = (
            f"MATCH (a)-[r{rel_pattern}]->(b) {where_clause} "
            f"RETURN a, r, b, type(r) AS rel_type{limit_clause}"
        )
        return self._conn.execute_query(query, params)

    def update_edges(
        self,
        rel_type: str,
        from_filters: dict[str, Any] | None,
        to_filters: dict[str, Any] | None,
        updates: dict[str, Any],
    ) -> int:
        """汎用 CRUD インターフェースでリレーションシップを更新する."""
        safe_rel = self._validate_identifier(rel_type, "relationship type")
        from_where, from_params = self._build_filter_clause("a", from_filters, "from")
        to_where, to_params = self._build_filter_clause("b", to_filters, "to")
        where_parts = [part for part in (from_where, to_where) if part]
        where_clause = ""
        if where_parts:
            merged = " AND ".join(part.removeprefix("WHERE ") for part in where_parts)
            where_clause = f"WHERE {merged}"

        params = {**from_params, **to_params, "updates": updates}
        query = (
            f"MATCH (a)-[r:{safe_rel}]->(b) {where_clause} "
            "SET r += $updates RETURN count(r) AS count"
        )
        return self._count_from_result(self._conn.execute_write(query, params))

    def delete_edges(
        self,
        rel_type: str,
        from_filters: dict[str, Any] | None = None,
        to_filters: dict[str, Any] | None = None,
    ) -> int:
        """汎用 CRUD インターフェースでリレーションシップを削除する."""
        safe_rel = self._validate_identifier(rel_type, "relationship type")
        from_where, from_params = self._build_filter_clause("a", from_filters, "from")
        to_where, to_params = self._build_filter_clause("b", to_filters, "to")
        where_parts = [part for part in (from_where, to_where) if part]
        where_clause = ""
        if where_parts:
            merged = " AND ".join(part.removeprefix("WHERE ") for part in where_parts)
            where_clause = f"WHERE {merged}"

        params = {**from_params, **to_params}
        query = (
            f"MATCH (a)-[r:{safe_rel}]->(b) {where_clause} "
            "WITH collect(r) AS rels "
            "FOREACH (rel IN rels | DELETE rel) "
            "RETURN size(rels) AS count"
        )
        return self._count_from_result(self._conn.execute_write(query, params))
