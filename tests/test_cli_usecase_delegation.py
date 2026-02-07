"""CLI は実行ロジックを orchestration usecase に委譲すべき."""

from pathlib import Path

import typer

from src import cli


def test_load_command_delegates_to_usecase(monkeypatch, tmp_path: Path) -> None:
    """load コマンドは引数を execute_load に転送するだけであるべき."""
    called: dict[str, object] = {}

    def _fake_execute_load(
        file_path: Path,
        *,
        clear: bool,
        embed: bool,
        console: object,
    ) -> None:
        called["file_path"] = file_path
        called["clear"] = clear
        called["embed"] = embed
        called["console"] = console

    monkeypatch.setattr(cli, "execute_load", _fake_execute_load)

    target = tmp_path / "sample.md"
    cli.load(target, clear=True, embed=False)

    assert called == {
        "file_path": target,
        "clear": True,
        "embed": False,
        "console": cli.console,
    }


def test_index_command_delegates_to_usecase(monkeypatch) -> None:
    """index コマンドはフラグを execute_index に転送するだけであるべき."""
    called: dict[str, object] = {}

    def _fake_execute_index(*, create: bool, drop: bool, console: object) -> None:
        called["create"] = create
        called["drop"] = drop
        called["console"] = console

    monkeypatch.setattr(cli, "execute_index", _fake_execute_index)

    cli.index(create=True, drop=False)

    assert called == {
        "create": True,
        "drop": False,
        "console": cli.console,
    }


def test_repl_command_delegates_to_usecase(monkeypatch) -> None:
    """repl コマンドはランタイムオプションを execute_repl に転送するだけであるべき."""
    called: dict[str, object] = {}

    def _fake_execute_repl(
        *,
        mode: str,
        verbose: bool,
        debug: bool,
        console: object,
        on_banner: object,
        on_help: object,
    ) -> None:
        called["mode"] = mode
        called["verbose"] = verbose
        called["debug"] = debug
        called["console"] = console
        called["on_banner"] = on_banner
        called["on_help"] = on_help

    monkeypatch.setattr(cli, "execute_repl", _fake_execute_repl)

    cli.repl(mode="adaptive", verbose=True, debug=True)

    assert called == {
        "mode": "adaptive",
        "verbose": True,
        "debug": True,
        "console": cli.console,
        "on_banner": cli.print_banner,
        "on_help": cli.print_help,
    }


def test_main_callback_delegates_to_usecase_when_no_subcommand(monkeypatch) -> None:
    """サブコマンド未指定時、callback は execute_repl 経由で REPL を起動すべき."""
    called: dict[str, object] = {}

    def _fake_execute_repl(
        *,
        mode: str,
        verbose: bool,
        debug: bool,
        console: object,
        on_banner: object,
        on_help: object,
    ) -> None:
        called["mode"] = mode
        called["verbose"] = verbose
        called["debug"] = debug
        called["console"] = console
        called["on_banner"] = on_banner
        called["on_help"] = on_help

    monkeypatch.setattr(cli, "execute_repl", _fake_execute_repl)

    click_app = typer.main.get_command(cli.app)
    ctx = typer.Context(click_app)
    cli.main(
        ctx,
        version=False,
        mode="vector",
        verbose=False,
        debug=False,
    )

    assert called == {
        "mode": "vector",
        "verbose": False,
        "debug": False,
        "console": cli.console,
        "on_banner": cli.print_banner,
        "on_help": cli.print_help,
    }
