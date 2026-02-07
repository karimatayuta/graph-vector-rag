"""データ取り込み（パーサーとローダー）のテスト."""

import pytest
from pathlib import Path
from src.repository.graph_ingestion import parse_xml_data, parse_file


class TestParser:
    """XML パーサーのテスト."""

    def test_空コンテンツを解析できる(self):
        """空のコンテンツを解析できることを確認する。

        空の入力でクラッシュせず空のノードセットを生成することで、
        ファイルの欠落や不正な形式に対する堅牢性を保証します。
        """
        result = parse_xml_data("")
        assert len(result.nodes.slides) == 0
        assert len(result.nodes.groups) == 0
        assert len(result.nodes.objects) == 0

    def test_スライドを解析できる(self, sample_xml_content: str):
        """スライドノードを解析できることを確認する。

        スライドはグラフモデルのトップレベルコンテナであり、
        すべての後続のリレーションシップのために正しく解析される必要があります。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.nodes.slides) == 1
        slide = result.nodes.slides[0]
        assert slide.id == "s01"
        assert slide.title == "Test Slide"
        assert slide.page_number == 1

    def test_グループを解析できる(self, sample_xml_content: str):
        """グループノードを解析できることを確認する。

        グループは視覚的なクラスタリングを提供し、
        ナレッジグラフで関連するオブジェクトを整理するために使用されます。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.nodes.groups) == 1
        group = result.nodes.groups[0]
        assert group.id == "s01-grp-001"
        assert group.name == "Test Group"
        assert group.color == "Blue"

    def test_オブジェクトを解析できる(self, sample_xml_content: str):
        """オブジェクトノードを解析できることを確認する。

        オブジェクトは主要なコンテンツエンティティ（テキストボックス、図形）を
        表し、RAG検索の主要ノードです。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.nodes.objects) == 2

        obj1 = result.nodes.objects[0]
        assert obj1.id == "s01-obj-001"
        assert obj1.text == "Test Object 1"
        assert obj1.is_connector is False

    def test_ハズグループエッジを解析できる(self, sample_xml_content: str):
        """HAS_GROUPエッジを解析できることを確認する。

        HAS_GROUPエッジはスライドと視覚グループをリンクし、
        グラフ内の構造を意識した走査を可能にします。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.edges.has_group) == 1
        edge = result.edges.has_group[0]
        assert edge.from_id == "s01"
        assert edge.to_id == "s01-grp-001"

    def test_メンバーオブエッジを解析できる(self, sample_xml_content: str):
        """MEMBER_OFエッジを解析できることを確認する。

        MEMBER_OFエッジはオブジェクトからグループへのリレーションシップを
        確立し、クラスタ化された検索とコンテキスト集約をサポートします。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.edges.member_of) == 1
        edge = result.edges.member_of[0]
        assert edge.from_id == "s01-obj-001"
        assert edge.to_id == "s01-grp-001"

    def test_ディペンズオンエッジを解析できる(self, sample_xml_content: str):
        """DEPENDS_ONエッジ（プロパティ付き）を解析できることを確認する。

        DEPENDS_ONエッジはフロー/依存関係をキャプチャし、
        プロセス図の推論に不可欠です。
        """
        result = parse_xml_data(sample_xml_content)
        assert len(result.edges.depends_on) == 1
        edge = result.edges.depends_on[0]
        assert edge.from_id == "s01-obj-002"
        assert edge.to_id == "s01-obj-001"
        assert edge.via == "direct"

    def test_真偽値文字列を変換できる(self):
        """真偽値文字列が変換されることを確認する。

        XMLはすべての値を文字列として生成するため、Neo4jの
        真偽値クエリとフィルタリングには適切な型への変換が必要です。
        """
        content = """
<object>
<object_id>s01-obj-001</object_id>
<is_connector>true</is_connector>
</object>
"""
        result = parse_xml_data(content)
        assert result.nodes.objects[0].is_connector is True

    def test_整数文字列を変換できる(self):
        """整数文字列が変換されることを確認する。

        整数に変換することで、Neo4jクエリでの数値比較や
        ソート（例: page_number順序）が可能になります。
        """
        content = """
<slide>
<slide_id>s01</slide_id>
<slide_number>5</slide_number>
</slide>
"""
        result = parse_xml_data(content)
        assert result.nodes.slides[0].page_number == 5

    def test_旧形式は拒否される(self):
        """レガシーな<node>/<edge>形式が早期に失敗することを確認する。

        非推奨の形式を早期に拒否することで、データ整合性の問題を防ぎ、
        ユーザーを現在のスキーマへ誘導します。
        """
        content = """
<node>
<label>Slide</label>
<properties>
<id>legacy-1</id>
</properties>
</node>
"""
        with pytest.raises(ValueError, match="Legacy <node>/<edge> format"):
            parse_xml_data(content)


class TestNestedTags:
    """ネストタグ解析（ver2形式）のテスト."""

    def test_視覚プロパティをフラット化できる(self):
        """ネストされたvisual_propertiesタグがフラット化されることを確認する。

        ネストタグをフラット化することで、すべての視覚的コンテキストを
        保存しながら、Neo4jプロパティストレージのデータモデルを簡素化します。
        """
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
  <slide_type>図解</slide_type>
  <subject>Test</subject>
</slide>

<object>
  <object_id>s01-obj-001</object_id>
  <type>テキストボックス</type>
  <is_connector>false</is_connector>
  <text>Hello</text>
  <visual_properties>
    <fill_color>白</fill_color>
    <text_color>黒</text_color>
    <border>あり（青）</border>
    <font_size_relative>中</font_size_relative>
    <font_weight>太字</font_weight>
  </visual_properties>
  <position>左上</position>
  <group_id>s01-grp-001</group_id>
  <tags>テスト</tags>
</object>
"""
        result = parse_xml_data(content)
        assert len(result.nodes.objects) == 1
        obj = result.nodes.objects[0]
        assert obj.id == "s01-obj-001"
        assert obj.fill_color == "白"
        # model_config extra="allow" により追加フィールドが保存される
        assert obj.model_extra.get("text_color") == "黒"
        assert obj.model_extra.get("border") == "あり（青）"
        assert obj.model_extra.get("font_weight") == "太字"

    def test_空間近傍情報をフラット化できる(self):
        """ネストされたspatial_neighborsタグがフラット化されることを確認する。

        空間的なリレーションシップはレイアウトを意識した検索をサポートし、
        「Xの右側にあるオブジェクトを見つける」ようなクエリを可能にします。
        """
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
</slide>

<object>
  <object_id>s01-obj-001</object_id>
  <type>テキストボックス</type>
  <is_connector>false</is_connector>
  <text>Hello</text>
  <spatial_neighbors>
    <right>s01-obj-002</right>
    <below>s01-obj-003</below>
  </spatial_neighbors>
</object>
"""
        result = parse_xml_data(content)
        obj = result.nodes.objects[0]
        assert obj.model_extra.get("right") == "s01-obj-002"
        assert obj.model_extra.get("below") == "s01-obj-003"


class TestMemberObjectIds:
    """グループ内の member_object_ids フィールドのテスト."""

    def test_メンバーオブジェクト識別子からエッジを生成できる(self):
        """member_object_idsフィールドがMEMBER_OFエッジを推論することを確認する。

        このフィールドは、各オブジェクトにgroup_idを追加せずに
        グループメンバーシップを指定する別の方法を提供し、
        一括定義に便利です。
        """
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
</slide>

<group>
  <group_id>s01-grp-001</group_id>
  <group_name>Test Group</group_name>
  <member_object_ids>s01-obj-001, s01-obj-002</member_object_ids>
</group>

<object>
  <object_id>s01-obj-001</object_id>
  <text>Obj 1</text>
  <is_connector>false</is_connector>
</object>

<object>
  <object_id>s01-obj-002</object_id>
  <text>Obj 2</text>
  <is_connector>false</is_connector>
</object>
"""
        result = parse_xml_data(content)
        member_of_edges = result.edges.member_of
        pairs = {(e.from_id, e.to_id) for e in member_of_edges}
        assert ("s01-obj-001", "s01-grp-001") in pairs
        assert ("s01-obj-002", "s01-grp-001") in pairs


class TestStandaloneMentions:
    """単独 <mentions> タグ解析のテスト."""

    def test_単独メンションタグを解析できる(self):
        """単独のmentionsタグがMENTIONSエッジを作成することを確認する。

        単独の<mentions>タグは、source_object_idだけでは推論できない
        明示的な相互参照を可能にします。
        """
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
</slide>

<object>
  <object_id>s01-obj-001</object_id>
  <text>Hello</text>
  <is_connector>false</is_connector>
</object>

<action>
  <action_id>s01-act-001</action_id>
  <task>Do something</task>
  <source_object_id>s01-obj-001</source_object_id>
</action>

<mentions>
  <from_object_id>s01-obj-001</from_object_id>
  <to_entity_id>s01-act-001</to_entity_id>
  <mention_type>primary</mention_type>
</mentions>
"""
        result = parse_xml_data(content)
        # 重複排除: source_object_idの推論と単独タグで重複が生じないこと
        mentions = [(e.from_id, e.to_id) for e in result.edges.mentions]
        assert mentions.count(("s01-obj-001", "s01-act-001")) == 1

    def test_ソースオブジェクト識別子なしメンションを解析できる(self):
        """エンティティにsource_object_idがない場合の単独メンションを確認する。

        一部のエンティティ（アクション、ファクト）には直接の
        ソースオブジェクトがない場合があり、その場合単独タグが
        唯一のリンキングメカニズムを提供します。
        """
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
</slide>

<object>
  <object_id>s01-obj-001</object_id>
  <text>Hello</text>
  <is_connector>false</is_connector>
</object>

<action>
  <action_id>s01-act-001</action_id>
  <task>Do something</task>
</action>

<mentions>
  <from_object_id>s01-obj-001</from_object_id>
  <to_entity_id>s01-act-001</to_entity_id>
  <mention_type>primary</mention_type>
</mentions>
"""
        result = parse_xml_data(content)
        assert len(result.edges.mentions) == 1
        edge = result.edges.mentions[0]
        assert edge.from_id == "s01-obj-001"
        assert edge.to_id == "s01-act-001"
        assert edge.mention_type == "primary"


class TestAdditionalEdgeTags:
    """スキーマに追加されたエッジタグのテスト."""

    def test_contains_slide_and_child_group_of_tags_are_parsed(self):
        """パーサーがタグから CONTAINS_SLIDE と CHILD_GROUP_OF エッジを構築することを確認する."""
        content = """
<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
</slide>

<group>
  <group_id>s01-grp-parent</group_id>
</group>

<group>
  <group_id>s01-grp-child</group_id>
</group>

<contains_slide>
  <from>deck-001</from>
  <to>s01</to>
  <slide_order>1</slide_order>
</contains_slide>

<child_group_of>
  <from>s01-grp-child</from>
  <to>s01-grp-parent</to>
</child_group_of>
"""
        result = parse_xml_data(content)

        assert len(result.edges.contains_slide) == 1
        contains = result.edges.contains_slide[0]
        assert contains.from_id == "deck-001"
        assert contains.to_id == "s01"
        assert contains.slide_order == 1

        assert len(result.edges.child_group_of) == 1
        child_group = result.edges.child_group_of[0]
        assert child_group.from_id == "s01-grp-child"
        assert child_group.to_id == "s01-grp-parent"


class TestVer2Integration:
    """実際の ver2 サンプルファイルを使った統合テスト."""

    def test_バージョン二ファイルを解析できる(self, sample_ver2_path: Path):
        """完全なver2サンプルファイルを解析できることを確認する。

        この統合テストは、パーサーを実際のデータに対して検証し、
        ver2スキーマの予想されるノード/エッジ数を文書化します。
        """
        result = parse_file(sample_ver2_path)

        # ノード数
        assert len(result.nodes.slides) == 1
        assert len(result.nodes.groups) == 5
        assert len(result.nodes.objects) == 15
        assert len(result.nodes.actions) == 10
        assert len(result.nodes.facts) == 0  # {該当なし}
        assert len(result.nodes.definitions) == 0  # {該当なし}
        assert len(result.nodes.comparisons) == 0  # {該当なし}
        assert len(result.nodes.insights) == 0  # {該当なし}

        # エッジ数
        assert len(result.edges.has_group) == 5
        assert len(result.edges.on_slide) == 15
        assert len(result.edges.depends_on) == 6
        assert len(result.edges.mentions) == 10

        # MEMBER_OF エッジ（オブジェクトの group_id + グループの member_object_ids から）
        assert len(result.edges.member_of) == 15

    def test_バージョン二スライドプロパティを解析できる(self, sample_ver2_path: Path):
        """スライドプロパティが正しく解析されることを確認する。

        Ver2は、ナレッジグラフでの強化されたカテゴリ分類と
        フィルタリングのためにroleとtagsフィールドを追加しています。
        """
        result = parse_file(sample_ver2_path)
        slide = result.nodes.slides[0]
        assert slide.id == "s01"
        assert slide.page_number == 1
        assert slide.role == "詳細"
        assert "生成AI" in slide.tags

    def test_バージョン二オブジェクト視覚プロパティを解析できる(self, sample_ver2_path: Path):
        """オブジェクトでネストされたvisual_propertiesがフラット化されることを確認する。

        視覚プロパティは、視覚的コンテキストが関連するマルチモーダルクエリ
        （例: 「青いオブジェクトを見つける」）をサポートします。
        """
        result = parse_file(sample_ver2_path)
        obj = result.nodes.objects[0]  # s01-obj-001
        assert obj.fill_color == "白"

    def test_バージョン二アクションプロパティを解析できる(self, sample_ver2_path: Path):
        """アクションプロパティが正しく解析されることを確認する。

        アクションは手続き型知識を表し、タスク指向のRAGクエリの
        主要なノードです。
        """
        result = parse_file(sample_ver2_path)
        action = result.nodes.actions[0]
        assert action.id == "s01-act-001"
        assert "知的財産権" in action.task
