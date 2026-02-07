"""パース済みデータを Neo4j に一括ロードするローダ."""

from pathlib import Path

from rich.console import Console
from rich.progress import Progress

from .parser import ParsedData, parse_file
from ..graph_database.connection import Neo4jConnection
from ..graph_database.repository import GraphDBRepository


class GraphLoader:
    """グラフデータを Neo4j にインポートするためのローダ."""

    def __init__(
        self,
        connection: Neo4jConnection,
        console: Console | None = None,
    ) -> None:
        """ローダを初期化する.

        Args:
            connection: Neo4j 接続インスタンス。
            console: 出力用の Rich コンソール。None の場合は新規作成されます。
        """
        self._conn = connection
        self._repo = GraphDBRepository(connection)
        self._console = console or Console()

    def load_parsed_data(
        self,
        data: ParsedData,
        clear_first: bool = False,
    ) -> dict[str, int]:
        """パース済みデータを Neo4j にロードする.

        Args:
            data: ノードとエッジを含む ParsedData。
            clear_first: True の場合、ロード前にデータベースをクリアします。

        Returns:
            作成されたノード数・エッジ数を含む辞書。
        """
        stats = {
            "slides": 0,
            "groups": 0,
            "objects": 0,
            "facts": 0,
            "definitions": 0,
            "actions": 0,
            "comparisons": 0,
            "insights": 0,
            "has_group": 0,
            "member_of": 0,
            "on_slide": 0,
            "parent_of": 0,
            "depends_on": 0,
            "connects": 0,
            "group_depends_on": 0,
            "contains_slide": 0,
            "child_group_of": 0,
            "mentions": 0,
            "evidence_for": 0,
            "depends_on_action": 0,
        }

        # インジェスション前に MERGE キーの一意性制約を確保します。
        self._repo.ensure_constraints()

        if clear_first:
            self._console.print("[yellow]Clearing database...[/yellow]")
            self._conn.clear_database()

        with Progress(console=self._console) as progress:
            # ノードの作成
            task = progress.add_task("[cyan]Creating nodes...", total=None)

            stats["slides"] = self._repo.bulk_upsert_slides(data.nodes.slides)
            progress.update(task, description=f"[cyan]Created {stats['slides']} slides")

            stats["groups"] = self._repo.bulk_upsert_groups(data.nodes.groups)
            progress.update(
                task, description=f"[cyan]Created {stats['groups']} groups"
            )

            stats["objects"] = self._repo.bulk_upsert_objects(data.nodes.objects)
            progress.update(
                task,
                description=f"[cyan]Created {stats['objects']} objects",
            )

            stats["facts"] = self._repo.bulk_upsert_facts(data.nodes.facts)
            stats["definitions"] = self._repo.bulk_upsert_definitions(
                data.nodes.definitions
            )
            stats["actions"] = self._repo.bulk_upsert_actions(data.nodes.actions)
            stats["comparisons"] = self._repo.bulk_upsert_comparisons(
                data.nodes.comparisons
            )
            stats["insights"] = self._repo.bulk_upsert_insights(data.nodes.insights)

            new_nodes = (
                stats["facts"]
                + stats["definitions"]
                + stats["actions"]
                + stats["comparisons"]
                + stats["insights"]
            )
            progress.update(
                task,
                description=(
                    f"[cyan]Created {stats['slides']} slides, {stats['groups']} groups, "
                    f"{stats['objects']} objects, {new_nodes} semantic entities"
                ),
                completed=True,
            )

            # エッジの作成
            task = progress.add_task("[green]Creating edges...", total=None)

            stats["has_group"] = self._repo.bulk_upsert_has_group(data.edges.has_group)
            stats["member_of"] = self._repo.bulk_upsert_member_of(data.edges.member_of)
            stats["on_slide"] = self._repo.bulk_upsert_on_slide(data.edges.on_slide)
            stats["parent_of"] = self._repo.bulk_upsert_parent_of(data.edges.parent_of)
            stats["depends_on"] = self._repo.bulk_upsert_depends_on(
                data.edges.depends_on
            )
            stats["connects"] = self._repo.bulk_upsert_connects(data.edges.connects)
            stats["group_depends_on"] = self._repo.bulk_upsert_group_depends_on(
                data.edges.group_depends_on
            )
            stats["contains_slide"] = self._repo.bulk_upsert_contains_slide(
                data.edges.contains_slide
            )
            stats["child_group_of"] = self._repo.bulk_upsert_child_group_of(
                data.edges.child_group_of
            )
            stats["mentions"] = self._repo.bulk_upsert_mentions(data.edges.mentions)
            stats["evidence_for"] = self._repo.bulk_upsert_evidence_for(
                data.edges.evidence_for
            )
            stats["depends_on_action"] = self._repo.bulk_upsert_depends_on_action(
                data.edges.depends_on_action
            )

            total_edges = sum(
                [
                    stats["has_group"],
                    stats["member_of"],
                    stats["on_slide"],
                    stats["parent_of"],
                    stats["depends_on"],
                    stats["connects"],
                    stats["group_depends_on"],
                    stats["contains_slide"],
                    stats["child_group_of"],
                    stats["mentions"],
                    stats["evidence_for"],
                    stats["depends_on_action"],
                ]
            )
            progress.update(
                task,
                description=f"[green]Created {total_edges} edges",
                completed=True,
            )

        return stats

    def generate_embeddings(self, show_progress: bool = True) -> int:
        """テキストを持つがエンベディング未生成の全オブジェクトにエンベディングを生成する.

        エンベディング生成と DB 更新の両方にバッチ API を使い、
        ラウンドトリップを最小限に抑えます。

        Args:
            show_progress: プログレスバーを表示するかどうか。

        Returns:
            エンベディングが生成されたオブジェクト数。
        """
        # エンベディング未生成のオブジェクトを取得
        objects_to_embed = self._repo.get_objects_without_embedding()

        if not objects_to_embed:
            self._console.print("[yellow]No objects need embeddings.[/yellow]")
            return 0

        # バッチ処理用にテキストとIDを準備
        object_ids: list[str] = []
        texts: list[str] = []
        for obj_data in objects_to_embed:
            obj = obj_data.get("o", {})
            object_id = obj.get("id")
            text = obj.get("text", "")
            description = obj.get("description", "")

            if object_id and text:
                embed_text = text
                if description:
                    embed_text += f" {description}"
                object_ids.append(object_id)
                texts.append(embed_text)

        if not texts:
            self._console.print("[yellow]No objects with text need embeddings.[/yellow]")
            return 0

        from ..embedding.client import EmbeddingClient

        embedder = EmbeddingClient()

        # バッチエンベディング: 全テキストを1回のHTTPリクエストで処理
        self._console.print(f"[cyan]Generating embeddings for {len(texts)} objects...[/cyan]")
        embeddings = embedder.embed_batch(texts, is_query=False)

        # バッチDB更新: 全エンベディングを1トランザクションで反映
        rows = [
            {"object_id": oid, "embedding": emb}
            for oid, emb in zip(object_ids, embeddings)
        ]
        count = self._repo.bulk_update_object_embeddings(rows)

        self._console.print(f"[green]Generated embeddings for {count} objects.[/green]")
        return count

    def create_vector_index(self) -> None:
        """Object ノード用のベクトルインデックスを作成する."""
        self._console.print("[cyan]Creating vector index...[/cyan]")
        # 起動時の重い torch ロードを避けるため遅延インポート
        from ..embedding.client import EmbeddingClient

        embedder = EmbeddingClient()
        self._repo.create_vector_index(dimension=embedder.dimension)
        self._console.print("[green]Vector index created.[/green]")

    def drop_vector_index(self) -> None:
        """Object ノード用のベクトルインデックスを削除する."""
        self._console.print("[cyan]Dropping vector index...[/cyan]")
        self._repo.drop_vector_index()
        self._console.print("[green]Vector index dropped.[/green]")

    def load_file(
        self,
        file_path: str | Path,
        clear_first: bool = False,
        with_embeddings: bool = False,
    ) -> dict[str, int]:
        """ファイルを Neo4j にロードする.

        Args:
            file_path: ロード対象のファイルパス。
            clear_first: True の場合、ロード前にデータベースをクリアします。
            with_embeddings: True の場合、ロード後にエンベディングを生成します。

        Returns:
            作成されたノード数・エッジ数を含む辞書。
        """
        path = Path(file_path)
        self._console.print(f"[blue]Loading file: {path}[/blue]")

        # ファイルをパース
        parsed_data = parse_file(path)

        # パース結果を表示
        self._console.print(
            f"  Parsed: {len(parsed_data.nodes.slides)} slides, "
            f"{len(parsed_data.nodes.groups)} groups, "
            f"{len(parsed_data.nodes.objects)} objects"
        )
        # 新規エンティティ数を表示
        new_entity_parts = []
        if parsed_data.nodes.facts:
            new_entity_parts.append(f"{len(parsed_data.nodes.facts)} facts")
        if parsed_data.nodes.definitions:
            new_entity_parts.append(f"{len(parsed_data.nodes.definitions)} definitions")
        if parsed_data.nodes.actions:
            new_entity_parts.append(f"{len(parsed_data.nodes.actions)} actions")
        if parsed_data.nodes.comparisons:
            new_entity_parts.append(f"{len(parsed_data.nodes.comparisons)} comparisons")
        if parsed_data.nodes.insights:
            new_entity_parts.append(f"{len(parsed_data.nodes.insights)} insights")
        if new_entity_parts:
            self._console.print(f"  Semantic entities: {', '.join(new_entity_parts)}")

        # Neo4j にロード
        stats = self.load_parsed_data(parsed_data, clear_first=clear_first)

        # 結果を表示
        self._console.print("[green]Load complete![/green]")
        self._console.print(
            f"  Nodes: {stats['slides']} slides, {stats['groups']} groups, {stats['objects']} objects"
        )
        new_nodes = stats["facts"] + stats["definitions"] + stats["actions"] + stats["comparisons"] + stats["insights"]
        if new_nodes > 0:
            self._console.print(
                f"  Semantic: {stats['facts']} facts, {stats['definitions']} definitions, "
                f"{stats['actions']} actions, {stats['comparisons']} comparisons, {stats['insights']} insights"
            )
        self._console.print(
            f"  Edges: {stats['has_group']} HAS_GROUP, {stats['member_of']} MEMBER_OF, "
            f"{stats['on_slide']} ON_SLIDE, {stats['parent_of']} PARENT_OF, "
            f"{stats['depends_on']} DEPENDS_ON, "
            f"{stats['connects']} CONNECTS, {stats['group_depends_on']} GROUP_DEPENDS_ON, "
            f"{stats['contains_slide']} CONTAINS_SLIDE, {stats['child_group_of']} CHILD_GROUP_OF"
        )
        new_edges = stats["mentions"] + stats["evidence_for"] + stats["depends_on_action"]
        if new_edges > 0:
            self._console.print(
                f"  Semantic edges: {stats['mentions']} MENTIONS, "
                f"{stats['evidence_for']} EVIDENCE_FOR, {stats['depends_on_action']} DEPENDS_ON_ACTION"
            )

        # リクエストがあればエンベディングを生成
        if with_embeddings:
            self._console.print("")
            self.create_vector_index()
            embedded_count = self.generate_embeddings()
            stats["embeddings"] = embedded_count

        return stats
