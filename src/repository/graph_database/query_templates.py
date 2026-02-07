"""
Pre-defined Cypher query templates for Graph RAG.

These templates replace unstable LLM-generated Cypher with reliable,
parameterized queries for common graph traversal patterns.

Schema Reference:
- Object: id, text, type, is_connector, fill_color, role, description
- Group: id, name, group_type, color, role
- Slide: id, title, page_number, slide_type, subject
- Relationships: MEMBER_OF, ON_SLIDE, DEPENDS_ON, HAS_GROUP, CONNECTS
"""

from dataclasses import dataclass
from enum import Enum


class TemplateCategory(Enum):
    """Categories of query templates."""
    DEPENDENCY = "dependency"
    GROUP = "group"
    SLIDE = "slide"
    COMBINED = "combined"


@dataclass
class QueryTemplate:
    """A parameterized Cypher query template."""
    name: str
    description: str
    category: TemplateCategory
    cypher: str
    required_params: list[str]
    optional_params: list[str] | None = None

    def __post_init__(self) -> None:
        if self.optional_params is None:
            self.optional_params = []


# =============================================================================
# DEPENDENCY TEMPLATES
# =============================================================================

DEPENDENCIES_OUTBOUND = QueryTemplate(
    name="DEPENDENCIES_OUTBOUND",
    description="Find what objects the target depends on (outgoing DEPENDS_ON relationships)",
    category=TemplateCategory.DEPENDENCY,
    cypher="""
    MATCH (source:Object)
    WHERE source.id IN $object_ids
    OPTIONAL MATCH (source)-[r:DEPENDS_ON]->(target:Object)
    RETURN source.id AS source_id,
           source.text AS source_text,
           source.type AS source_type,
           source.role AS source_role,
           collect(DISTINCT {
               target_id: target.id,
               target_text: target.text,
               target_type: target.type,
               dep_type: r.type,
               dep_via: r.via,
               dep_description: r.description
           }) AS dependencies
    """,
    required_params=["object_ids"],
)

DEPENDENCIES_INBOUND = QueryTemplate(
    name="DEPENDENCIES_INBOUND",
    description="Find objects that depend on the target (incoming DEPENDS_ON relationships)",
    category=TemplateCategory.DEPENDENCY,
    cypher="""
    MATCH (target:Object)
    WHERE target.id IN $object_ids
    OPTIONAL MATCH (source:Object)-[r:DEPENDS_ON]->(target)
    RETURN target.id AS target_id,
           target.text AS target_text,
           target.type AS target_type,
           target.role AS target_role,
           collect(DISTINCT {
               source_id: source.id,
               source_text: source.text,
               source_type: source.type,
               dep_type: r.type,
               dep_via: r.via,
               dep_description: r.description
           }) AS dependents
    """,
    required_params=["object_ids"],
)

DEPENDENCY_CHAIN_2HOP = QueryTemplate(
    name="DEPENDENCY_CHAIN_2HOP",
    description="Multi-hop traversal (1-2 hops) for dependency chains",
    category=TemplateCategory.DEPENDENCY,
    cypher="""
    MATCH (start:Object)
    WHERE start.id IN $object_ids
    OPTIONAL MATCH path = (start)-[:DEPENDS_ON*1..2]-(end:Object)
    WHERE end.id <> start.id
    WITH start, path, end,
         CASE WHEN path IS NOT NULL THEN length(path) ELSE 0 END AS hop_count
    RETURN start.id AS start_id,
           start.text AS start_text,
           collect(DISTINCT {
               end_id: end.id,
               end_text: end.text,
               end_type: end.type,
               end_role: end.role,
               hops: hop_count,
               path_texts: [n IN nodes(path) | n.text]
           }) AS dependency_chain
    ORDER BY start_id
    """,
    required_params=["object_ids"],
)

DEPENDENCY_CHAIN_3HOP = QueryTemplate(
    name="DEPENDENCY_CHAIN_3HOP",
    description="Extended dependency chain traversal (up to 3 hops) with safety limit",
    category=TemplateCategory.DEPENDENCY,
    cypher="""
    MATCH (start:Object)
    WHERE start.id IN $object_ids
    OPTIONAL MATCH path = (start)-[:DEPENDS_ON*1..3]-(end:Object)
    WHERE end.id <> start.id
    WITH start, path, end,
         CASE WHEN path IS NOT NULL THEN length(path) ELSE 0 END AS hop_count
    RETURN start.id AS start_id,
           start.text AS start_text,
           collect(DISTINCT {
               end_id: end.id,
               end_text: end.text,
               end_type: end.type,
               hops: hop_count,
               path_texts: [n IN nodes(path) | n.text]
           })[0..$max_results] AS dependency_chain
    ORDER BY start_id
    LIMIT $limit
    """,
    required_params=["object_ids"],
    optional_params=["max_results", "limit"],
)

# =============================================================================
# GROUP TEMPLATES
# =============================================================================

GROUP_CONTEXT = QueryTemplate(
    name="GROUP_CONTEXT",
    description="Get object with its group membership and sibling objects in the same group",
    category=TemplateCategory.GROUP,
    cypher="""
    MATCH (obj:Object)
    WHERE obj.id IN $object_ids
    OPTIONAL MATCH (obj)-[m:MEMBER_OF]->(grp:Group)
    OPTIONAL MATCH (sibling:Object)-[:MEMBER_OF]->(grp)
    WHERE sibling.id <> obj.id
    RETURN obj.id AS object_id,
           obj.text AS object_text,
           obj.type AS object_type,
           obj.role AS object_role,
           collect(DISTINCT {
               group_id: grp.id,
               group_name: grp.name,
               group_type: grp.group_type,
               group_color: grp.color,
               role_in_group: m.role_in_group
           }) AS groups,
           collect(DISTINCT {
               sibling_id: sibling.id,
               sibling_text: sibling.text,
               sibling_type: sibling.type,
               sibling_role: sibling.role
           }) AS siblings
    """,
    required_params=["object_ids"],
)

# =============================================================================
# SLIDE TEMPLATES
# =============================================================================

SLIDE_CONTEXT = QueryTemplate(
    name="SLIDE_CONTEXT",
    description="Get object with its slide context and other objects on the same slide",
    category=TemplateCategory.SLIDE,
    cypher="""
    MATCH (obj:Object)
    WHERE obj.id IN $object_ids
    OPTIONAL MATCH (obj)-[:ON_SLIDE]->(slide:Slide)
    OPTIONAL MATCH (other:Object)-[:ON_SLIDE]->(slide)
    WHERE other.id <> obj.id
    RETURN obj.id AS object_id,
           obj.text AS object_text,
           obj.type AS object_type,
           collect(DISTINCT {
               slide_id: slide.id,
               slide_title: slide.title,
               page_number: slide.page_number
           }) AS slides,
           collect(DISTINCT {
               other_id: other.id,
               other_text: other.text,
               other_type: other.type
           }) AS slide_neighbors
    """,
    required_params=["object_ids"],
)

# =============================================================================
# COMBINED / CROSS-RELATIONSHIP TEMPLATES
# =============================================================================

CROSS_RELATIONSHIP_EXPANSION = QueryTemplate(
    name="CROSS_RELATIONSHIP_EXPANSION",
    description="Combined expansion: dependencies + groups + siblings in one query",
    category=TemplateCategory.COMBINED,
    cypher="""
    MATCH (obj:Object)
    WHERE obj.id IN $object_ids

    // Outbound dependencies
    OPTIONAL MATCH (obj)-[dep_out:DEPENDS_ON]->(dep_target:Object)

    // Inbound dependencies
    OPTIONAL MATCH (dep_source:Object)-[dep_in:DEPENDS_ON]->(obj)

    // Group membership and siblings
    OPTIONAL MATCH (obj)-[m:MEMBER_OF]->(grp:Group)
    OPTIONAL MATCH (sibling:Object)-[:MEMBER_OF]->(grp)
    WHERE sibling.id <> obj.id

    // Slide context
    OPTIONAL MATCH (obj)-[:ON_SLIDE]->(slide:Slide)

    RETURN obj.id AS object_id,
           obj.text AS object_text,
           obj.type AS object_type,
           obj.role AS object_role,
           obj.description AS object_description,

           collect(DISTINCT {
               target_id: dep_target.id,
               target_text: dep_target.text,
               dep_type: dep_out.type,
               relation: 'DEPENDS_ON_OUTBOUND'
           }) AS outbound_deps,

           collect(DISTINCT {
               source_id: dep_source.id,
               source_text: dep_source.text,
               dep_type: dep_in.type,
               relation: 'DEPENDS_ON_INBOUND'
           }) AS inbound_deps,

           collect(DISTINCT {
               group_id: grp.id,
               group_name: grp.name,
               group_color: grp.color,
               role_in_group: m.role_in_group
           }) AS groups,

           collect(DISTINCT {
               sibling_id: sibling.id,
               sibling_text: sibling.text,
               sibling_role: sibling.role
           }) AS siblings,

           collect(DISTINCT {
               slide_id: slide.id,
               slide_title: slide.title,
               page_number: slide.page_number
           }) AS slides
    """,
    required_params=["object_ids"],
)

# =============================================================================
# TEMPLATE REGISTRY
# =============================================================================

ALL_TEMPLATES: dict[str, QueryTemplate] = {
    "DEPENDENCIES_OUTBOUND": DEPENDENCIES_OUTBOUND,
    "DEPENDENCIES_INBOUND": DEPENDENCIES_INBOUND,
    "DEPENDENCY_CHAIN_2HOP": DEPENDENCY_CHAIN_2HOP,
    "DEPENDENCY_CHAIN_3HOP": DEPENDENCY_CHAIN_3HOP,
    "GROUP_CONTEXT": GROUP_CONTEXT,
    "SLIDE_CONTEXT": SLIDE_CONTEXT,
    "CROSS_RELATIONSHIP_EXPANSION": CROSS_RELATIONSHIP_EXPANSION,
}
