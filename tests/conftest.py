"""pytest 設定とフィクスチャ."""

import pytest
from pathlib import Path


@pytest.fixture
def sample_data_path() -> Path:
    """サンプルデータファイルのパスを返す."""
    return Path(__file__).parent.parent / ".plan" / "sample.md"


@pytest.fixture
def sample_ver2_path(tmp_path: Path) -> Path:
    """統合テスト用の決定論的な ver2 サンプルデータファイルのパスを返す.

    テストの再現性を保証するため、固定のノード/エッジ数を持つ
    ver2 形式のサンプルファイルを一時ディレクトリに生成します。
    """
    path = tmp_path / "sample-20260206-ver2.md"
    path.write_text(_build_ver2_sample_content(), encoding="utf-8")
    return path


@pytest.fixture
def sample_xml_content() -> str:
    """テスト用のサンプル XML コンテンツを返す.

    パーサーのユニットテストで使用する最小限の XML データです。
    スライド、グループ、オブジェクト、および depends_on エッジを含みます。
    """
    return """
<slide>
  <slide_id>s01</slide_id>
  <title>Test Slide</title>
  <slide_number>1</slide_number>
</slide>

<group>
  <group_id>s01-grp-001</group_id>
  <group_name>Test Group</group_name>
  <color>Blue</color>
</group>

<object>
  <object_id>s01-obj-001</object_id>
  <text>Test Object 1</text>
  <is_connector>false</is_connector>
  <role>Main</role>
  <group_id>s01-grp-001</group_id>
</object>

<object>
  <object_id>s01-obj-002</object_id>
  <text>Test Object 2</text>
  <is_connector>false</is_connector>
</object>

<depends_on>
  <from>s01-obj-002</from>
  <to>s01-obj-001</to>
  <via>direct</via>
  <type>hierarchy</type>
</depends_on>
"""


def _build_ver2_sample_content() -> str:
    """テスト用に安定したノード/エッジ数を持つコンパクトな ver2 サンプルを構築する."""
    lines: list[str] = [
        "<slide>",
        "  <slide_id>s01</slide_id>",
        "  <slide_number>1</slide_number>",
        "  <role>詳細</role>",
        "  <tags>生成AI, テスト</tags>",
        "</slide>",
    ]

    group_members = {
        "s01-grp-001": ["s01-obj-001", "s01-obj-002", "s01-obj-003"],
        "s01-grp-002": ["s01-obj-004", "s01-obj-005", "s01-obj-006"],
        "s01-grp-003": ["s01-obj-007", "s01-obj-008", "s01-obj-009"],
        "s01-grp-004": ["s01-obj-010", "s01-obj-011", "s01-obj-012"],
        "s01-grp-005": ["s01-obj-013", "s01-obj-014", "s01-obj-015"],
    }

    for group_id, members in group_members.items():
        lines.extend(
            [
                "",
                "<group>",
                f"  <group_id>{group_id}</group_id>",
                f"  <group_name>{group_id}</group_name>",
                f"  <member_object_ids>{', '.join(members)}</member_object_ids>",
                "</group>",
            ]
        )

    for object_number in range(1, 16):
        object_id = f"s01-obj-{object_number:03d}"
        group_id = f"s01-grp-{((object_number - 1) // 3) + 1:03d}"
        lines.extend(
            [
                "",
                "<object>",
                f"  <object_id>{object_id}</object_id>",
                "  <type>テキストボックス</type>",
                "  <is_connector>false</is_connector>",
                f"  <text>Object {object_number}</text>",
                f"  <group_id>{group_id}</group_id>",
            ]
        )
        if object_number == 1:
            lines.extend(
                [
                    "  <visual_properties>",
                    "    <fill_color>白</fill_color>",
                    "  </visual_properties>",
                ]
            )
        lines.append("</object>")

    for action_number in range(1, 11):
        action_id = f"s01-act-{action_number:03d}"
        source_object_id = f"s01-obj-{action_number:03d}"
        task = (
            "知的財産権の基本方針を確認する"
            if action_number == 1
            else f"Action {action_number}"
        )
        lines.extend(
            [
                "",
                "<action>",
                f"  <action_id>{action_id}</action_id>",
                f"  <task>{task}</task>",
                f"  <source_object_id>{source_object_id}</source_object_id>",
                "</action>",
            ]
        )

    depends_pairs = [
        ("s01-obj-004", "s01-obj-001"),
        ("s01-obj-005", "s01-obj-002"),
        ("s01-obj-006", "s01-obj-003"),
        ("s01-obj-010", "s01-obj-007"),
        ("s01-obj-011", "s01-obj-008"),
        ("s01-obj-012", "s01-obj-009"),
    ]
    for from_id, to_id in depends_pairs:
        lines.extend(
            [
                "",
                "<depends_on>",
                f"  <from>{from_id}</from>",
                f"  <to>{to_id}</to>",
                "  <type>注釈・補足</type>",
                "  <via>direct</via>",
                "</depends_on>",
            ]
        )

    return "\n".join(lines) + "\n"
