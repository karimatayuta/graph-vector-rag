"""Neo4j データベース接続の管理."""

import logging
from contextlib import contextmanager
from typing import Any, Generator

from neo4j import GraphDatabase, Driver, Session, Result

from ...config import get_settings, Neo4jSettings

# Neo4j ドライバーのプロパティ未設定に関する警告を抑制する
logging.getLogger("neo4j").setLevel(logging.ERROR)


class Neo4jConnection:
    """Neo4j データベースへの接続を管理するクラスです."""

    def __init__(self, settings: Neo4jSettings | None = None) -> None:
        """接続設定を使って初期化する.

        Args:
            settings: Neo4j の接続設定。None の場合は環境変数から読み込みます。
        """
        if settings is None:
            settings = get_settings().neo4j
        self._settings = settings
        self._driver: Driver | None = None

    @property
    def driver(self) -> Driver:
        """Neo4j ドライバーを取得または作成する."""
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                self._settings.uri,
                auth=(self._settings.user, self._settings.password),
            )
        return self._driver

    def close(self) -> None:
        """ドライバー接続を閉じる."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """接続が正常に動作しているか検証する.

        Returns:
            接続が成功した場合は True。

        Raises:
            Exception: 接続に失敗した場合。
        """
        self.driver.verify_connectivity()
        return True

    @contextmanager
    def session(self, database: str = "neo4j") -> Generator[Session, None, None]:
        """セッションのコンテキストマネージャーを作成する.

        Args:
            database: 接続先のデータベース名。

        Yields:
            Neo4j セッション。
        """
        session = self.driver.session(database=database)
        try:
            yield session
        finally:
            session.close()

    def execute_query(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        """Cypher クエリを実行して結果を返す.

        Args:
            query: Cypher クエリ文字列。
            parameters: クエリパラメーター。
            database: データベース名。

        Returns:
            結果レコードの辞書リスト。
        """
        with self.session(database) as session:
            result: Result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        """書き込みクエリをトランザクション内で実行する.

        Args:
            query: Cypher クエリ文字列。
            parameters: クエリパラメーター。
            database: データベース名。

        Returns:
            結果レコードの辞書リスト。
        """

        def _write_tx(tx: Any) -> list[dict[str, Any]]:
            result = tx.run(query, parameters or {})
            return [record.data() for record in result]

        with self.session(database) as session:
            return session.execute_write(_write_tx)

    def clear_database(self, database: str = "neo4j") -> None:
        """データベースからすべてのノードとリレーションシップを削除する.

        Args:
            database: データベース名。
        """
        self.execute_write("MATCH (n) DETACH DELETE n", database=database)

    def __enter__(self) -> "Neo4jConnection":
        """コンテキストマネージャーに入る."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """コンテキストマネージャーから出る."""
        self.close()
