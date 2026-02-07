"""冗長なルートレベル main.py は存在すべきでない."""

from pathlib import Path


def test_root_main_py_does_not_exist() -> None:
    """プロジェクトルートに冗長な main.py エントリーポイントがないこと.

    正規のエントリーポイントは pyproject.toml の [project.scripts] と __main__.py です。
    """
    project_root = Path(__file__).resolve().parent.parent
    assert not (project_root / "main.py").exists(), (
        "main.py at project root is redundant -- "
        "use __main__.py or pyproject.toml entry points instead."
    )
