"""後方互換用の graphdb 再エクスポートパッケージは削除済みであるべき."""

from pathlib import Path


def test_graphdb_package_does_not_exist() -> None:
    """repository/graphdb/ はデッドコードであり、全コードが graph_database/ を直接使用していること.

    test_graph_database_import_paths.py でマイグレーション完了を既に検証しています。
    """
    graphdb_dir = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "repository"
        / "graphdb"
    )
    assert not graphdb_dir.exists(), (
        f"Dead backward-compat package still exists at {graphdb_dir}."
    )
