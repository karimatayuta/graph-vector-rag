"""RAG コンポーネントのテスト."""

from src.orchestration.path_tracer import PathTracer, SearchPath, TraversalStep
# QueryGenerator は削除済み - テストも削除



class TestPathTracer:
    """PathTracer のテスト."""

    def test_空の検索パスを作成できる(self):
        """空の検索パスを作成できることを確認する。

        空のパスはクラッシュせず、結果が見つからない場合に
        有意義なメッセージを返す必要があります。
        """
        path = SearchPath()
        assert len(path.steps) == 0
        assert path.format_path() == "No path recorded"

    def test_ステップを追加できる(self):
        """パスにステップを追加できることを確認する。

        ステップの蓄積は、デバッグのためにグラフ走査履歴を
        記録するための中核メカニズムです。
        """
        path = SearchPath()
        step = TraversalStep(
            node_id="obj1",
            node_label="Object",
            node_text="Test",
            depth=0,
        )
        path.add_step(step)
        assert len(path.steps) == 1

    def test_トレーサー開始終了ができる(self):
        """トレースの開始と終了ができることを確認する。

        トレースライフサイクル（start → add nodes → end）は、
        適切なクエリコンテキスト追跡と結果記録を保証します。
        """
        tracer = PathTracer()
        tracer.start_trace("MATCH (n) RETURN n")
        tracer.add_node("obj1", "Object", "Test Node", depth=0)
        path = tracer.end_trace(1)

        assert path.cypher_query == "MATCH (n) RETURN n"
        assert path.result_count == 1
        assert len(path.steps) == 1

    def test_リレーション付きパスを整形できる(self):
        """リレーションシップ付きパスを整形できることを確認する。

        人間が読めるパス出力は、グラフ走査の問題のデバッグや
        RAG結果の説明に不可欠です。
        """
        tracer = PathTracer()
        tracer.start_trace("test query")
        tracer.add_node("obj1", "Object", "Target", depth=0)
        tracer.add_relationship(
            from_id="obj2",
            to_id="obj1",
            rel_type="DEPENDS_ON",
            rel_properties={"type": "hierarchy"},
            from_text="Source",
            depth=1,
        )
        path = tracer.end_trace(1)

        formatted = path.format_path()
        assert "obj1 (Target)" in formatted
        assert "DEPENDS_ON" in formatted
        assert "obj2 (Source)" in formatted


class TestTraversalStep:
    """TraversalStep データクラスのテスト."""

    def test_トラバーサルステップを作成できる(self):
        """トラバーサルステップを作成できることを確認する。

        TraversalStepは、グラフ走査を再構築および視覚化するために
        必要なすべてのコンテキスト（ノード、エッジ、深さ）を記録します。
        """
        step = TraversalStep(
            node_id="obj1",
            node_label="Object",
            node_text="Test",
            edge_label="DEPENDS_ON",
            edge_properties={"type": "hierarchy"},
            depth=1,
        )
        assert step.node_id == "obj1"
        assert step.edge_label == "DEPENDS_ON"
        assert step.edge_properties["type"] == "hierarchy"
