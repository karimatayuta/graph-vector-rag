"""CLI エントリポイントが実行するアプリケーションユースケース."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Any

from collections.abc import Callable

import typer
from rich.console import Console

from ..config import get_settings
from ..utils import IMEAwarePrompt
from ..repository.graph_database.connection import Neo4jConnection


def execute_load(
    file_path: Path,
    *,
    clear: bool = False,
    embed: bool = False,
    console: Console,
) -> None:
    """ファイルからデータを Neo4j に読み込みます."""
    from ..repository.graph_ingestion import GraphLoader

    settings = get_settings()

    try:
        with Neo4jConnection(settings.neo4j) as conn:
            conn.verify_connectivity()
            loader = GraphLoader(conn, console)
            loader.load_file(file_path, clear_first=clear, with_embeddings=embed)
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1)


def execute_clear(*, console: Console) -> None:
    """Neo4j データベースの全データをクリアします."""
    settings = get_settings()

    if not typer.confirm("Are you sure you want to clear all data?"):
        console.print("[yellow]Cancelled.[/yellow]")
        raise typer.Exit(0)

    try:
        with Neo4jConnection(settings.neo4j) as conn:
            conn.verify_connectivity()
            conn.clear_database()
            console.print("[green]Database cleared successfully.[/green]")
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1)


def execute_status(*, console: Console) -> None:
    """データベース接続のステータスを表示します."""
    settings = get_settings()
    from ..repository.llm.client import LLMClient

    llm_client = LLMClient(settings.llm)
    console.print(f"[blue]Neo4j URI:[/blue] {settings.neo4j.uri}")
    console.print(f"[blue]Neo4j User:[/blue] {settings.neo4j.user}")
    console.print(f"[blue]LLM Service:[/blue] {llm_client.service}")
    console.print(f"[blue]LLM API Base:[/blue] {settings.llm.api_base}")
    console.print(f"[blue]LLM Model:[/blue] {settings.llm.model}")
    api_key_status = "[green]configured[/green]" if settings.llm.api_key else "[dim]not set[/dim]"
    console.print(f"[blue]LLM API Key:[/blue] {api_key_status}")
    console.print(f"[blue]Embedding Model:[/blue] {settings.embedding.model_name}")

    try:
        with Neo4jConnection(settings.neo4j) as conn:
            conn.verify_connectivity()
            console.print("[green]Connection: OK[/green]")

            from ..repository.graph_database.repository import GraphDBRepository

            repo = GraphDBRepository(conn)
            results = repo.count_nodes_by_primary_label()
            if results:
                console.print("\n[blue]Node counts:[/blue]")
                for row in results:
                    console.print(f"  {row['label']}: {row['count']}")

            embed_count = repo.count_objects_with_embedding()
            total = repo.count_objects_with_text()
            console.print(f"\n[blue]Embeddings:[/blue] {embed_count}/{total} objects")
    except Exception as exc:
        console.print(f"[red]Connection: FAILED - {exc}[/red]")


def execute_embed(*, console: Console) -> None:
    """データベース内の全オブジェクトのエンベディングを生成します."""
    from ..repository.graph_ingestion import GraphLoader

    settings = get_settings()

    try:
        with Neo4jConnection(settings.neo4j) as conn:
            conn.verify_connectivity()
            loader = GraphLoader(conn, console)
            loader.generate_embeddings()
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1)


def execute_index(*, create: bool = False, drop: bool = False, console: Console) -> None:
    """セマンティック検索用のベクトルインデックスを管理します."""
    settings = get_settings()
    from ..repository.graph_ingestion import GraphLoader

    if not create and not drop:
        console.print("[yellow]Specify --create or --drop[/yellow]")
        raise typer.Exit(1)

    try:
        with Neo4jConnection(settings.neo4j) as conn:
            conn.verify_connectivity()
            loader = GraphLoader(conn, console)

            if create:
                loader.create_vector_index()

            if drop:
                loader.drop_vector_index()
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1)


@dataclass
class _ReplRuntime:
    """REPL ループ内で使用するランタイム依存関係."""

    llm_client: Any
    retriever: Any
    answer_generator: Any
    loader: Any
    search_logger: Any | None


def _configure_repl_logging(
    *,
    verbose: bool,
    debug: bool,
    console: Console,
) -> Any | None:
    """REPL のログ設定を行い、拡張ロガーがあればそれを返します."""
    from ..utils.logger import EnhancedSearchLogger, setup_logger

    if debug:
        setup_logger("src", logging.DEBUG, enable_console=True)
    elif verbose:
        setup_logger("src", logging.INFO, enable_console=False)

    return EnhancedSearchLogger(console, verbose=verbose) if verbose else None


def _validate_repl_mode(mode: str, console: Console) -> None:
    """REPL モードを検証し、未対応の値は即座にエラーにします."""
    if mode not in ("vector", "adaptive"):
        console.print(f"[red]Invalid mode: {mode}. Use: vector, adaptive[/red]")
        raise typer.Exit(1)


def _connect_repl(settings: Any, console: Console) -> Neo4jConnection:
    """REPL 用の Neo4j 接続を作成し検証します."""
    try:
        conn = Neo4jConnection(settings.neo4j)
        conn.verify_connectivity()
        console.print(f"[green]Connected to:[/green] {settings.neo4j.uri}")
        return conn
    except Exception as exc:
        console.print(f"[red]Failed to connect to Neo4j: {exc}[/red]")
        console.print("[yellow]Please ensure Neo4j is running (docker compose up -d)[/yellow]")
        raise typer.Exit(1)


def _prepare_vector_mode(
    *,
    mode: str,
    conn: Neo4jConnection,
    console: Console,
) -> None:
    """ベクトルモードの事前チェック（エンベディング + エンベディングサーバー）を実行します."""
    if mode not in ("vector", "adaptive"):
        return

    from ..repository.graph_database.repository import GraphDBRepository
    from ..repository.embedding.client import EmbeddingClient

    repo = GraphDBRepository(conn)
    embed_count = repo.count_objects_with_embedding()
    if embed_count == 0:
        console.print("[yellow]Warning: No embeddings found.[/yellow]")
        console.print("[dim]Run '/embed' to generate embeddings for vector search.[/dim]")

    embed_client = EmbeddingClient()
    try:
        embed_client.check_server_available()
        console.print("[green]Embedding server:[/green] connected")
    except ConnectionError:
        console.print("[red]Error: Embedding server is not running.[/red]")
        console.print("[dim]Start the server first:[/dim]")
        console.print("[dim]  uv run python -m src.embedding_server[/dim]")


def _create_repl_runtime(
    *,
    mode: str,
    settings: Any,
    conn: Neo4jConnection,
    console: Console,
    search_logger: Any | None,
) -> _ReplRuntime:
    """REPL のコラボレーターを初期化します."""
    from ..repository.llm.client import LLMClient
    from ..orchestration.retriever import GraphRetriever
    from ..orchestration.answer_generator import AnswerGenerator
    from ..repository.graph_ingestion import GraphLoader

    llm_client = LLMClient(settings.llm)
    retriever = GraphRetriever(
        conn,
        enable_vector_search=(mode in ("vector", "adaptive")),
        llm_client=llm_client,
    )
    answer_generator = AnswerGenerator(llm_client)
    loader = GraphLoader(conn, console)

    return _ReplRuntime(
        llm_client=llm_client,
        retriever=retriever,
        answer_generator=answer_generator,
        loader=loader,
        search_logger=search_logger,
    )


def _parse_repl_command(command_input: str) -> tuple[str, str]:
    """`/command args` を正規化されたコマンドと引数文字列に分割します."""
    parts = command_input[1:].split(maxsplit=1)
    cmd = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""
    return cmd, args


def _handle_load_command(*, args: str, loader: Any, console: Console) -> None:
    """`/load` コマンドを実行します."""
    if not args:
        console.print("[yellow]Usage: /load <file_path>[/yellow]")
        return

    try:
        loader.load_file(args)
    except Exception as exc:
        console.print(f"[red]Load failed: {exc}[/red]")


def _handle_embed_command(*, loader: Any, console: Console) -> None:
    """`/embed` コマンドを実行します."""
    try:
        loader.create_vector_index()
        loader.generate_embeddings()
    except Exception as exc:
        console.print(f"[red]Embed failed: {exc}[/red]")


def _handle_index_command(*, loader: Any, console: Console) -> None:
    """`/index` コマンドを実行します."""
    try:
        loader.create_vector_index()
    except Exception as exc:
        console.print(f"[red]Index creation failed: {exc}[/red]")


def _handle_repl_command(
    *,
    cmd: str,
    args: str,
    mode: str,
    console: Console,
    conn: Neo4jConnection,
    loader: Any,
    on_help: Callable[[Console, str], None] | None,
) -> bool:
    """スラッシュコマンドを処理し、REPL を終了すべきなら True を返します."""
    if cmd in ("exit", "quit", "q"):
        console.print("[yellow]Goodbye![/yellow]")
        return True

    if cmd == "help":
        if on_help:
            on_help(console, mode)
        return False

    if cmd == "clear":
        if typer.confirm("Clear all data?"):
            conn.clear_database()
            console.print("[green]Database cleared.[/green]")
        return False

    if cmd == "status":
        execute_status(console=console)
        return False

    if cmd == "load":
        _handle_load_command(args=args, loader=loader, console=console)
        return False

    if cmd == "embed":
        _handle_embed_command(loader=loader, console=console)
        return False

    if cmd == "index":
        _handle_index_command(loader=loader, console=console)
        return False

    console.print(f"[yellow]Unknown command: /{cmd}[/yellow]")
    if on_help:
        on_help(console, mode)
    return False


def _run_repl_search(
    *,
    mode: str,
    retriever: Any,
    query_text: str,
    search_logger: Any | None,
    console: Console,
) -> tuple[list[dict[str, Any]], Any] | None:
    """現在のモードで検索を実行します. 失敗時は None を返します."""
    try:
        if mode == "vector":
            return retriever.vector_search_with_context(query_text)
        return retriever.adaptive_search(query_text, search_logger=search_logger)
    except Exception as exc:
        console.print(f"[red]Search failed: {exc}[/red]")
        return None


def _generate_repl_answer(
    *,
    mode: str,
    question: str,
    results: list[dict[str, Any]],
    search_path: Any,
    llm_client: Any,
    answer_generator: Any,
) -> str:
    """検索結果から回答テキストを生成します."""
    if mode == "adaptive" and results and llm_client:
        combined = results[0]
        return llm_client.invoke_adaptive_answer(
            question=question,
            vector_results=combined.get("vector_results", []),
            comprehensive_context=combined.get("comprehensive_context", []),
        )
    return answer_generator.generate(question, results, search_path)


def _handle_repl_query(
    *,
    query_text: str,
    mode: str,
    runtime: _ReplRuntime,
    console: Console,
    verbose: bool = False,
) -> None:
    """コマンド以外の REPL クエリパスを処理します."""
    console.print("[dim]Searching...[/dim]")
    search_output = _run_repl_search(
        mode=mode,
        retriever=runtime.retriever,
        query_text=query_text,
        search_logger=runtime.search_logger,
        console=console,
    )
    if search_output is None:
        return

    results, search_path = search_output
    answer = _generate_repl_answer(
        mode=mode,
        question=query_text,
        results=results,
        search_path=search_path,
        llm_client=runtime.llm_client,
        answer_generator=runtime.answer_generator,
    )

    # デバッグ出力（verbose時のみ）
    if verbose:
        console.print("\n[dim yellow]=== RAG Debug ===[/dim yellow]")
        console.print(f"[dim]Query:[/dim] {query_text}")
        console.print(f"[dim]Mode:[/dim] {mode}")
        console.print(f"[dim]Results:[/dim] {len(results)} items")

        # 探索経路（Search Path）
        console.print("[dim]--- Search Path (探索経路) ---[/dim]")
        if hasattr(search_path, "cypher_query") and search_path.cypher_query:
            console.print(f"[dim]Cypher Query:[/dim] {search_path.cypher_query}")
        if hasattr(search_path, "execution_time_ms"):
            console.print(f"[dim]Execution Time:[/dim] {search_path.execution_time_ms:.2f}ms")
        if hasattr(search_path, "result_count"):
            console.print(f"[dim]Result Count:[/dim] {search_path.result_count}")

        if hasattr(search_path, "steps") and search_path.steps:
            console.print(f"[dim]Steps ({len(search_path.steps)}ステップ):[/dim]")
            for i, step in enumerate(search_path.steps):
                # ステップの説明を生成
                step_desc = f"  [dim]{i+1}. {step.node_id} ({step.node_label})[/dim]"

                # ノードのテキストがあれば追加
                if step.node_text:
                    text_preview = step.node_text[:50] + "..." if len(step.node_text) > 50 else step.node_text
                    step_desc += f" - [cyan]{text_preview}[/cyan]"

                # エッジ（リレーションシップ）があれば追加
                if step.edge_label:
                    edge_desc = f" [dim]← {step.edge_label}[/dim]"
                    if step.edge_properties:
                        props_str = ", ".join(f"{k}={v}" for k, v in step.edge_properties.items())
                        edge_desc += f" [dim]({props_str})[/dim]"
                    step_desc += edge_desc

                console.print(step_desc)

        # 生成された回答
        console.print("[dim]--- Generated Answer (生成された回答) ---[/dim]")
        console.print(answer)
        console.print("[dim yellow]=====================[/dim yellow]\n")

    response = runtime.answer_generator.format_response(
        answer,
        search_path,
        show_path=True,
        show_query=False,
    )
    console.print()
    console.print(response)
    console.print()


def execute_repl(
    *,
    mode: str = "vector",
    verbose: bool = False,
    debug: bool = False,
    console: Console,
    on_banner: Callable[[Console], None] | None = None,
    on_help: Callable[[Console, str], None] | None = None,
) -> None:
    """対話型 REPL モードを起動します."""
    search_logger = _configure_repl_logging(verbose=verbose, debug=debug, console=console)
    _validate_repl_mode(mode, console)

    settings = get_settings()

    if on_banner:
        on_banner(console)

    conn = _connect_repl(settings, console)
    _prepare_vector_mode(mode=mode, conn=conn, console=console)

    if mode == "adaptive":
        console.print("[dim]Adaptive mode: Auto-adapts to any query without manual adjustments[/dim]")

    runtime = _create_repl_runtime(
        mode=mode,
        settings=settings,
        conn=conn,
        console=console,
        search_logger=search_logger,
    )

    console.print(f"[cyan]Search mode:[/cyan] {mode}")
    console.print("[cyan]LLM enabled[/cyan] for answer generation")

    console.print("\nType [cyan]/help[/cyan] for commands, or ask a question.\n")

    ime_prompt = IMEAwarePrompt(console)

    try:
        while True:
            try:
                user_input = ime_prompt.ask("[bold green]>[/bold green]").strip()

                if not user_input:
                    continue

                if user_input.startswith("/"):
                    cmd, args = _parse_repl_command(user_input)
                    should_exit = _handle_repl_command(
                        cmd=cmd,
                        args=args,
                        mode=mode,
                        console=console,
                        conn=conn,
                        loader=runtime.loader,
                        on_help=on_help,
                    )
                    if should_exit:
                        break
                    continue

                _handle_repl_query(
                    query_text=user_input,
                    mode=mode,
                    runtime=runtime,
                    console=console,
                    verbose=verbose,
                )

            except KeyboardInterrupt:
                console.print("\n[yellow]Use /exit to quit[/yellow]")
            except EOFError:
                console.print("\n[yellow]Goodbye![/yellow]")
                break

    finally:
        conn.close()
