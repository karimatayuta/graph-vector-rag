"""LLM出力のXMLライクなダイレクトタグ形式を解析するパーサ."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from ...models.edges import (
    ChildGroupOfEdge,
    ContainsSlideEdge,
    DependsOnActionEdge,
    DependsOnEdge,
    EdgeData,
    HasGroupEdge,
    MemberOfEdge,
    MentionsEdge,
    OnSlideEdge,
)
from ...models.nodes import (
    Action,
    Comparison,
    Definition,
    Fact,
    GraphData,
    Group,
    Insight,
    Object,
    Slide,
)


class ParsedData:
    """パース済みグラフデータのコンテナ."""

    def __init__(self) -> None:
        self.nodes = GraphData()
        self.edges = EdgeData()


def _extract_tag_content(text: str, tag: str) -> list[str]:
    """指定タグ内のコンテンツをすべて抽出する."""
    pattern = rf"<{tag}>(.*?)</{tag}>"
    return re.findall(pattern, text, re.DOTALL)


def _parse_properties(properties_text: str) -> dict[str, Any]:
    """XMLライク形式からプロパティを解析する."""
    props: dict[str, Any] = {}
    pattern = r"<(\w+)>(.*?)</\1>"

    for match in re.finditer(pattern, properties_text, re.DOTALL):
        key = match.group(1)
        value = match.group(2).strip()

        if re.search(r"<\w+>", value):
            props.update(_parse_properties(value))
        elif value.lower() == "true":
            props[key] = True
        elif value.lower() == "false":
            props[key] = False
        else:
            # 文字列のまま保持し、Pydantic にプリミティブ型の変換を任せます。
            props[key] = value

    return props


def _parse_comma_list(value: str) -> list[str]:
    """カンマ区切りの値を正規化されたリストに変換する."""
    return [item.strip() for item in value.split(",") if item.strip()]


def _extract_slide_id_from_object_id(object_id: str) -> Optional[str]:
    """オブジェクト/グループIDのプレフィックスからスライドIDを抽出する (例: s01-obj-001 -> s01)."""
    match = re.match(r"^(s\d+)-", object_id)
    return match.group(1) if match else None


def _has_new_format_tags(content: str) -> bool:
    """ダイレクトタグ形式のマーカーが含まれている場合に True を返す."""
    tags = (
        "slide",
        "group",
        "object",
        "depends_on",
        "fact",
        "definition",
        "action",
        "comparison",
        "insight",
        "mentions",
        "contains_slide",
        "child_group_of",
    )
    return any(f"<{tag}>" in content for tag in tags)


def _append_mentions_from_source(
    parsed: ParsedData,
    source_object_id: Optional[str],
    target_id: str,
) -> None:
    """ソースIDから推論される MENTIONS エッジを生成する."""
    if not source_object_id:
        return
    for src_id in _parse_comma_list(source_object_id):
        parsed.edges.mentions.append(
            MentionsEdge(from_id=src_id, to_id=target_id, mention_type="primary")
        )


def _extract_tags_list(props: dict[str, Any]) -> list[str] | None:
    """Extract and normalize optional `tags` field from properties."""
    tags_str = props.pop("tags", None)
    if isinstance(tags_str, str) and tags_str:
        return _parse_comma_list(tags_str)
    return None


def _parse_slide_nodes(content: str, parsed: ParsedData) -> set[str]:
    """Parse `<slide>` nodes and return discovered slide IDs."""
    slide_ids: set[str] = set()
    for slide_text in _extract_tag_content(content, "slide"):
        props = _parse_properties(slide_text)
        slide_id = props.pop("slide_id", None)
        slide_number = props.pop("slide_number", None)
        if not slide_id:
            continue

        slide_kwargs: dict[str, Any] = {"id": slide_id, **props}
        if slide_number is not None:
            slide_kwargs["page_number"] = slide_number
        tags = _extract_tags_list(props)
        if tags:
            slide_kwargs["tags"] = tags

        parsed.nodes.slides.append(Slide(**slide_kwargs))
        slide_ids.add(slide_id)
    return slide_ids


def _parse_group_nodes(content: str, parsed: ParsedData) -> dict[str, list[str]]:
    """Parse `<group>` nodes and return deferred member mapping."""
    group_members: dict[str, list[str]] = {}
    for group_text in _extract_tag_content(content, "group"):
        props = _parse_properties(group_text)
        group_id = props.pop("group_id", None)
        group_name = props.pop("group_name", None)
        member_ids_str = props.pop("所属オブジェクト", None) or props.pop(
            "member_object_ids", None
        )
        if not group_id:
            continue

        group_kwargs: dict[str, Any] = {"id": group_id, **props}
        if group_name:
            group_kwargs["name"] = group_name
        tags = _extract_tags_list(props)
        if tags:
            group_kwargs["tags"] = tags

        parsed.nodes.groups.append(Group(**group_kwargs))
        if isinstance(member_ids_str, str) and member_ids_str:
            group_members[group_id] = _parse_comma_list(member_ids_str)

    return group_members


def _parse_object_nodes(content: str, parsed: ParsedData, slide_ids: set[str]) -> None:
    """Parse `<object>` nodes and inferred MEMBER_OF/ON_SLIDE edges."""
    for object_text in _extract_tag_content(content, "object"):
        props = _parse_properties(object_text)
        object_id = props.pop("object_id", None)
        group_id = props.pop("group_id", None)
        role_in_group = props.pop("role_in_group", None)
        if not object_id:
            continue

        object_kwargs: dict[str, Any] = {"id": object_id, **props}
        tags = _extract_tags_list(props)
        if tags:
            object_kwargs["tags"] = tags

        parsed.nodes.objects.append(Object(**object_kwargs))

        if group_id:
            parsed.edges.member_of.append(
                MemberOfEdge(
                    from_id=object_id,
                    to_id=group_id,
                    role_in_group=role_in_group,
                )
            )

        slide_id = _extract_slide_id_from_object_id(object_id)
        if slide_id and slide_id in slide_ids:
            parsed.edges.on_slide.append(
                OnSlideEdge(from_id=object_id, to_id=slide_id)
            )


def _link_groups_to_slides(parsed: ParsedData, slide_ids: set[str]) -> None:
    """Create HAS_GROUP edges when group IDs indicate a known slide."""
    for group in parsed.nodes.groups:
        slide_id = _extract_slide_id_from_object_id(group.id)
        if slide_id and slide_id in slide_ids:
            parsed.edges.has_group.append(
                HasGroupEdge(from_id=slide_id, to_id=group.id)
            )


def _merge_group_member_edges(
    parsed: ParsedData,
    group_members: dict[str, list[str]],
) -> None:
    """Merge inferred MEMBER_OF edges from `member_object_ids`."""
    existing_member_of = {
        (edge.from_id, edge.to_id) for edge in parsed.edges.member_of
    }
    for group_id, member_ids in group_members.items():
        for object_id in member_ids:
            key = (object_id, group_id)
            if key in existing_member_of:
                continue
            parsed.edges.member_of.append(
                MemberOfEdge(from_id=object_id, to_id=group_id)
            )
            existing_member_of.add(key)


def _parse_tagged_edges(
    content: str,
    tag: str,
    edge_cls: Any,
    target_list: list[Any],
) -> None:
    """Parse simple `<from>/<to>` edge tags into target edge list."""
    for edge_text in _extract_tag_content(content, tag):
        props = _parse_properties(edge_text)
        from_id = props.pop("from", None)
        to_id = props.pop("to", None)
        if from_id and to_id:
            target_list.append(edge_cls(from_id=from_id, to_id=to_id, **props))


def _parse_fact_nodes(content: str, parsed: ParsedData) -> None:
    """Parse `<fact>` nodes and inferred mentions."""
    for fact_text in _extract_tag_content(content, "fact"):
        props = _parse_properties(fact_text)
        fact_id = props.pop("fact_id", None)
        source_object_id = props.pop("source_object_id", None)
        if not fact_id:
            continue
        parsed.nodes.facts.append(
            Fact(id=fact_id, source_object_id=source_object_id, **props)
        )
        _append_mentions_from_source(parsed, source_object_id, fact_id)


def _parse_definition_nodes(content: str, parsed: ParsedData) -> None:
    """Parse `<definition>` nodes and inferred mentions."""
    for def_text in _extract_tag_content(content, "definition"):
        props = _parse_properties(def_text)
        definition_id = props.pop("definition_id", None)
        source_object_id = props.pop("source_object_id", None)
        if not definition_id:
            continue
        parsed.nodes.definitions.append(
            Definition(id=definition_id, source_object_id=source_object_id, **props)
        )
        _append_mentions_from_source(parsed, source_object_id, definition_id)


def _parse_action_nodes(content: str, parsed: ParsedData) -> None:
    """Parse `<action>` nodes, inferred mentions, and depends-on-action edges."""
    for action_text in _extract_tag_content(content, "action"):
        props = _parse_properties(action_text)
        action_id = props.pop("action_id", None)
        source_object_id = props.pop("source_object_id", None)
        depends_on_action = props.pop("depends_on_action", None)
        if not action_id:
            continue

        parsed.nodes.actions.append(
            Action(
                id=action_id,
                source_object_id=source_object_id,
                depends_on_action=depends_on_action or None,
                **props,
            )
        )
        _append_mentions_from_source(parsed, source_object_id, action_id)

        if depends_on_action:
            parsed.edges.depends_on_action.append(
                DependsOnActionEdge(
                    from_id=action_id,
                    to_id=depends_on_action,
                    dependency_type="blocking",
                )
            )


def _parse_comparison_nodes(content: str, parsed: ParsedData) -> None:
    """Parse `<comparison>` nodes and source-object mentions."""
    for cmp_text in _extract_tag_content(content, "comparison"):
        props = _parse_properties(cmp_text)
        comparison_id = props.pop("comparison_id", None)
        source_object_ids_str = props.pop("source_object_ids", None)
        axis_str = props.pop("comparison_axis", None)
        if not comparison_id:
            continue

        comparison_kwargs: dict[str, Any] = {"id": comparison_id, **props}
        if isinstance(axis_str, str) and axis_str:
            comparison_kwargs["comparison_axis"] = _parse_comma_list(axis_str)

        source_object_ids = (
            _parse_comma_list(source_object_ids_str)
            if isinstance(source_object_ids_str, str) and source_object_ids_str
            else []
        )
        if source_object_ids:
            comparison_kwargs["source_object_ids"] = source_object_ids

        parsed.nodes.comparisons.append(Comparison(**comparison_kwargs))
        for source_id in source_object_ids:
            parsed.edges.mentions.append(
                MentionsEdge(
                    from_id=source_id,
                    to_id=comparison_id,
                    mention_type="primary",
                )
            )


def _parse_insight_nodes(content: str, parsed: ParsedData) -> None:
    """Parse `<insight>` nodes and inferred mentions."""
    for insight_text in _extract_tag_content(content, "insight"):
        props = _parse_properties(insight_text)
        insight_id = props.pop("insight_id", None)
        source_object_id = props.pop("source_object_id", None)
        if not insight_id:
            continue
        parsed.nodes.insights.append(
            Insight(id=insight_id, source_object_id=source_object_id, **props)
        )
        _append_mentions_from_source(parsed, source_object_id, insight_id)


def _merge_standalone_mentions(content: str, parsed: ParsedData) -> None:
    """Merge standalone `<mentions>` tags without duplicating inferred edges."""
    existing_mentions = {(edge.from_id, edge.to_id) for edge in parsed.edges.mentions}
    for mention_text in _extract_tag_content(content, "mentions"):
        props = _parse_properties(mention_text)
        from_id = props.get("from_object_id")
        to_id = props.get("to_entity_id")
        mention_type = props.get("mention_type")
        key = (from_id, to_id)

        if from_id and to_id and key not in existing_mentions:
            parsed.edges.mentions.append(
                MentionsEdge(from_id=from_id, to_id=to_id, mention_type=mention_type)
            )
            existing_mentions.add(key)


def _parse_new_format(content: str) -> ParsedData:
    """ダイレクトタグ形式 (<slide>, <group>, <object>, ...) を解析する."""
    parsed = ParsedData()

    slide_ids = _parse_slide_nodes(content, parsed)
    group_members = _parse_group_nodes(content, parsed)
    _parse_object_nodes(content, parsed, slide_ids)

    _link_groups_to_slides(parsed, slide_ids)
    _merge_group_member_edges(parsed, group_members)

    _parse_tagged_edges(content, "depends_on", DependsOnEdge, parsed.edges.depends_on)
    _parse_tagged_edges(
        content,
        "contains_slide",
        ContainsSlideEdge,
        parsed.edges.contains_slide,
    )
    _parse_tagged_edges(
        content,
        "child_group_of",
        ChildGroupOfEdge,
        parsed.edges.child_group_of,
    )

    _parse_fact_nodes(content, parsed)
    _parse_definition_nodes(content, parsed)
    _parse_action_nodes(content, parsed)
    _parse_comparison_nodes(content, parsed)
    _parse_insight_nodes(content, parsed)
    _merge_standalone_mentions(content, parsed)

    return parsed


def parse_xml_data(content: str) -> ParsedData:
    """XMLライクなタグデータを構造化グラフデータに変換する."""
    if not content.strip():
        return ParsedData()

    if "<node>" in content or "<edge>" in content:
        raise ValueError(
            "Legacy <node>/<edge> format is no longer supported. "
            "Use direct tags such as <slide>, <group>, <object>, and <depends_on>."
        )

    if not _has_new_format_tags(content):
        raise ValueError(
            "No supported tags found. Use direct-tag format "
            "(e.g., <slide>, <group>, <object>, <depends_on>)."
        )

    return _parse_new_format(content)


def parse_file(file_path: str | Path) -> ParsedData:
    """XMLライクなタグデータを含むファイルを解析する."""
    path = Path(file_path)
    return parse_xml_data(path.read_text(encoding="utf-8"))
