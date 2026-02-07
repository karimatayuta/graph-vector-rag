"""Neo4j Graph RAG のコマンドラインインターフェース."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .orchestration.usecase import (
    execute_clear,
    execute_embed,
    execute_index,
    execute_load,
    execute_repl,
    execute_status,
)

app = typer.Typer(
    name="neo4j-graph-rag",
    help="CLI tool for natural language graph database search with Neo4j",
    add_completion=False,
)

console = Console()


def print_banner(console: Console) -> None:
    """アプリケーションバナーを表示する."""
    console.print(
        Panel(
            f"[bold blue]Neo4j Graph RAG CLI[/bold blue] v{__version__}\n"
            "[dim]Natural language search for PowerPoint slide structures[/dim]",
            border_style="blue",
        )
    )


def print_help(console: Console, search_mode: str = "vector") -> None:
    """ヘルプ情報を表示する."""
    help_table = Table(show_header=False, box=None)
    help_table.add_column("Command", style="cyan")
    help_table.add_column("Description")

    help_table.add_row("/load <file>", "Load data from a file into Neo4j")
    help_table.add_row("/embed", "Generate embeddings for all objects")
    help_table.add_row("/index", "Create vector index for semantic search")
    help_table.add_row("/clear", "Clear all data from the database")
    help_table.add_row("/status", "Show database connection status")
    help_table.add_row("/help", "Show this help message")
    help_table.add_row("/exit, /quit", "Exit the CLI")
    help_table.add_row("", "")
    help_table.add_row("[question]", "Ask a natural language question about the graph")
    help_table.add_row("", "")
    help_table.add_row(f"[dim]Mode: {search_mode}[/dim]", "[dim]Use --mode to change[/dim]")

    console.print(Panel(help_table, title="Commands", border_style="green"))


@app.command()
def load(
    file_path: Annotated[
        Path,
        typer.Argument(help="Path to the data file to load"),
    ],
    clear: Annotated[
        bool,
        typer.Option("--clear", "-c", help="Clear database before loading"),
    ] = False,
    embed: Annotated[
        bool,
        typer.Option("--embed", "-e", help="Generate embeddings after loading"),
    ] = False,
) -> None:
    """ファイルからデータを Neo4j に読み込む."""
    execute_load(file_path, clear=clear, embed=embed, console=console)


@app.command()
def clear() -> None:
    """Neo4j データベースの全データを削除する."""
    execute_clear(console=console)


@app.command()
def status() -> None:
    """データベース接続状態を表示する."""
    execute_status(console=console)


@app.command()
def embed() -> None:
    """データベース内の全オブジェクトに対して Embedding を生成する."""
    execute_embed(console=console)


@app.command()
def index(
    create: Annotated[
        bool,
        typer.Option("--create", "-c", help="Create vector index"),
    ] = False,
    drop: Annotated[
        bool,
        typer.Option("--drop", "-d", help="Drop vector index"),
    ] = False,
) -> None:
    """セマンティック検索用のベクトルインデックスを管理する."""
    execute_index(create=create, drop=drop, console=console)


@app.command()
def repl(
    mode: Annotated[
        str,
        typer.Option("--mode", "-m", help="Search mode: vector, adaptive"),
    ] = "vector",
    verbose: Annotated[
        bool,
        typer.Option("--verbose", help="Show detailed processing steps"),
    ] = False,
    debug: Annotated[
        bool,
        typer.Option("--debug", help="Enable debug logging to stderr"),
    ] = False,
) -> None:
    """対話型 REPL モードを起動する."""
    execute_repl(
        mode=mode, verbose=verbose, debug=debug,
        console=console, on_banner=print_banner, on_help=print_help,
    )


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", "-v", help="Show version"),
    ] = False,
    mode: Annotated[
        str,
        typer.Option("--mode", "-m", help="Search mode: vector, adaptive"),
    ] = "vector",
    verbose: Annotated[
        bool,
        typer.Option("--verbose", help="Show detailed processing steps"),
    ] = False,
    debug: Annotated[
        bool,
        typer.Option("--debug", help="Enable debug logging to stderr"),
    ] = False,
) -> None:
    """Neo4j Graph RAG CLI - グラフデータベースに対する自然言語検索."""
    if version:
        console.print(f"neo4j-graph-rag v{__version__}")
        raise typer.Exit(0)

    if ctx.invoked_subcommand is None:
        execute_repl(
            mode=mode, verbose=verbose, debug=debug,
            console=console, on_banner=print_banner, on_help=print_help,
        )


if __name__ == "__main__":
    app()
