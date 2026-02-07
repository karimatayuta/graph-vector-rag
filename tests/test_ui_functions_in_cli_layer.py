"""UI 描画関数は orchestration ではなく CLI レイヤーに配置すべき."""

import inspect
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_usecase_does_not_define_print_banner() -> None:
    source = (PROJECT_ROOT / "src/orchestration/usecase.py").read_text()
    assert "def print_banner" not in source


def test_usecase_does_not_define_print_help() -> None:
    source = (PROJECT_ROOT / "src/orchestration/usecase.py").read_text()
    assert "def print_help" not in source


def test_cli_defines_print_banner() -> None:
    source = (PROJECT_ROOT / "src/cli.py").read_text()
    assert "def print_banner" in source


def test_cli_defines_print_help() -> None:
    source = (PROJECT_ROOT / "src/cli.py").read_text()
    assert "def print_help" in source


def test_execute_repl_accepts_banner_and_help_callbacks() -> None:
    from src.orchestration.usecase import execute_repl

    sig = inspect.signature(execute_repl)
    assert "on_banner" in sig.parameters
    assert "on_help" in sig.parameters
