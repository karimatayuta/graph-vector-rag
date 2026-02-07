"""埋め込みサーバーは repository 層ではなくトップレベルに配置する必要がある."""

import importlib
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OLD_MODULE_PATH = "src.repository.embedding.server"


def test_embedding_server_importable_from_top_level() -> None:
    """埋め込みサーバーモジュールが src.embedding_server としてインポートできることを検証する.

    埋め込みサーバーはインフラ寄りのコンポーネントなので、
    repository 層ではなくパッケージトップレベルに配置します。
    app (FastAPI インスタンス) と main 関数がエクスポートされている必要があります。
    """
    mod = importlib.import_module("src.embedding_server")
    assert hasattr(mod, "app"), "Must expose 'app' (FastAPI instance)"
    assert hasattr(mod, "main"), "Must expose 'main' function"


def test_embedding_server_not_in_repository_layer() -> None:
    """旧 repository.embedding.server のファイルが存在しないことを検証する.

    モジュール移動後に旧パスにファイルが残っていると、
    意図しないインポートパスが使われる原因になります。
    """
    old_path = (
        PROJECT_ROOT
        / "src"
        / "repository"
        / "embedding"
        / "server.py"
    )
    assert not old_path.exists(), (
        f"Embedding server still at repository layer: {old_path}"
    )


FILES_TO_CHECK = [
    "README.md",
    "src/embedding_server.py",
    "src/repository/embedding/client.py",
    "src/orchestration/usecase.py",
]


@pytest.mark.parametrize("rel_path", FILES_TO_CHECK)
def test_file_does_not_reference_old_module_path(rel_path: str) -> None:
    """対象ファイルが旧モジュールパス repository.embedding.server を参照していないことを検証する.

    旧パスへの参照が残っていると、インポートエラーや
    誤ったモジュールの利用につながるため、移行漏れを検出します。
    """
    file_path = PROJECT_ROOT / rel_path
    if not file_path.exists():
        pytest.skip(f"{rel_path} does not exist yet")
    content = file_path.read_text(encoding="utf-8")
    assert OLD_MODULE_PATH not in content, (
        f"{rel_path} still references old path '{OLD_MODULE_PATH}'"
    )
