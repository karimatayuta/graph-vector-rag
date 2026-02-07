"""Pydantic モデルのテスト."""

from src.models.nodes import Slide, Group, Object
from src.models.edges import (
    HasGroupEdge,
    MemberOfEdge,
    DependsOnEdge,
)


class TestSlideModel:
    """Slide モデルのテスト."""

    def test_最小スライドを作成できる(self):
        """最小限のフィールドでスライドを作成できることを確認する。

        PydanticはオプションフィールドをNoneにできる必要があり、
        部分的なデータでノードを柔軟に作成できます。
        """
        slide = Slide(id="s01")
        assert slide.id == "s01"
        assert slide.title is None

    def test_完全スライドを作成できる(self):
        """すべてのフィールドでスライドを作成できることを確認する。

        予想されるすべてのプロパティが受け入れられ、
        Neo4j挿入のために正しく保存されることを検証します。
        """
        slide = Slide(
            id="s01",
            title="Test Slide",
            page_number=1,
            slide_type="フロー",
            subject="Test Subject",
        )
        assert slide.id == "s01"
        assert slide.title == "Test Slide"
        assert slide.page_number == 1


class TestGroupModel:
    """Group モデルのテスト."""

    def test_最小グループを作成できる(self):
        """最小限のフィールドでグループを作成できることを確認する。

        グループはIDのみが必要で、名前や色などの他のフィールドは
        視覚的プレゼンテーションのためにオプションです。
        """
        group = Group(id="g01")
        assert group.id == "g01"

    def test_色付きグループを作成できる(self):
        """色付きグループを作成できることを確認する。

        色情報は視覚的類似性クエリとナレッジグラフの
        UIレンダリングをサポートします。
        """
        group = Group(id="g01", name="Test Group", color="Blue")
        assert group.color == "Blue"


class TestObjectModel:
    """Object モデルのテスト."""

    def test_最小オブジェクトを作成できる(self):
        """最小限のフィールドでオブジェクトを作成できることを確認する。

        is_connectorフラグはデフォルトでFalseになり、
        オブジェクトを視覚コネクタではなくコンテンツとして扱います。
        """
        obj = Object(id="obj01")
        assert obj.id == "obj01"
        assert obj.is_connector is False

    def test_ラベル付きオブジェクトを作成できる(self):
        """追加ラベル付きオブジェクトを作成できることを確認する。

        追加ラベルにより、Neo4jでタイプ固有のクエリが可能になり、
        オブジェクトカテゴリ（TextBox、Shapeなど）でのフィルタリングができます。
        """
        obj = Object(
            id="obj01",
            additional_labels=["TextBox"],
            text="Hello",
        )
        assert obj.additional_labels == ["TextBox"]

    def test_コネクタオブジェクトを作成できる(self):
        """コネクタオブジェクトを作成できることを確認する。

        コネクタ（矢印、線）は、意味のない結果を返さないように、
        検索時にコンテンツオブジェクトとは異なる扱いを受けます。
        """
        obj = Object(id="arr01", is_connector=True, additional_labels=["Arrow"])
        assert obj.is_connector is True


class TestEdgeModels:
    """エッジモデルのテスト."""

    def test_ハズグループエッジを作成できる(self):
        """HAS_GROUPエッジを作成できることを確認する。

        HAS_GROUPエッジはコンテナ階層を提供し、スライドから
        そのグループ化された要素への走査を可能にします。
        """
        edge = HasGroupEdge(from_id="s01", to_id="g01")
        assert edge.label == "HAS_GROUP"
        assert edge.from_id == "s01"

    def test_メンバーオブエッジを作成できる(self):
        """MEMBER_OFエッジ（ロール付き）を作成できることを確認する。

        role_in_groupプロパティは、コンテキストを意識した検索のために
        意味的リレーションシップ（例: 「主要要素」）をキャプチャします。
        """
        edge = MemberOfEdge(from_id="obj01", to_id="g01", role_in_group="主要要素")
        assert edge.label == "MEMBER_OF"
        assert edge.role_in_group == "主要要素"

    def test_ディペンズオンエッジを作成できる(self):
        """DEPENDS_ONエッジを作成できることを確認する。

        viaとrelation_typeプロパティは、表現力豊かな依存関係クエリ
        （例: 「すべての直接階層依存関係を見つける」）を可能にします。
        """
        edge = DependsOnEdge(
            from_id="obj02",
            to_id="obj01",
            via="arr01",
            relation_type="hierarchy",
        )
        assert edge.label == "DEPENDS_ON"
        assert edge.via == "arr01"
