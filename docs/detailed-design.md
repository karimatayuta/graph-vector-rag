# Neo4j Graph RAG 詳細設計書

## 1. アーキテクチャ概要

本システムは3層アーキテクチャを採用し、各層の責務を明確に分離している。

```mermaid
graph TB
    subgraph CLI["CLI Layer (cli.py)"]
        direction LR
        TYPER["Typer Application"]
        BANNER["Banner / Help"]
    end

    subgraph Orchestration["Orchestration Layer"]
        direction LR
        UC["Use Cases"]
        RET["GraphRetriever"]
        AG["AnswerGenerator"]
        PT["PathTracer"]
    end

    subgraph Repository["Repository Layer"]
        direction LR
        GDB["Graph Database"]
        ING["Graph Ingestion"]
        EMB["Embedding"]
        LLM["LLM"]
    end

    CLI --> Orchestration
    Orchestration --> Repository
```

| 層 | 責務 | 主要モジュール |
|----|------|-------------|
| **CLI** | ユーザーインタフェース、入力受付、表示 | `cli.py` |
| **Orchestration** | ビジネスロジック、検索パイプライン、回答生成 | `orchestration/` |
| **Repository** | データアクセス、外部サービス連携 | `repository/` |

---

## 2. モジュール構成

```
src/neo4j_graph_rag/
├── __init__.py                    # バージョン定義 (0.1.0)
├── __main__.py                    # python -m エントリポイント
├── cli.py                         # Typer CLI アプリケーション
├── config.py                      # Pydantic Settings 設定管理
├── embedding_server.py            # FastAPI 埋め込みサーバー
│
├── models/                        # Pydantic データモデル
│   ├── __init__.py               # 全モデルの re-export
│   ├── edges.py                  # エッジモデル (12種)
│   └── nodes/                    # ノードモデル
│       ├── __init__.py
│       ├── enums.py              # 列挙型 (16種)
│       ├── primary.py            # Slide, Group, Object
│       ├── content.py            # Fact, Definition, Action
│       ├── analysis.py           # Comparison, Insight
│       └── data.py               # GraphData コンテナ
│
├── orchestration/                 # オーケストレーション層
│   ├── __init__.py               # 遅延インポート
│   ├── usecase.py                # アプリケーションユースケース
│   ├── answer_generator.py       # 回答生成・フォーマット
│   ├── path_tracer.py            # 検索経路追跡
│   ├── query_templates.py        # クエリテンプレート選択
│   └── retriever/                # 検索エンジン
│       ├── __init__.py
│       ├── retriever.py          # GraphRetriever Facade
│       ├── basic.py              # 基本検索オペレーション
│       ├── vector.py             # ベクトル検索オペレーション
│       ├── adaptive.py           # Adaptive 検索オーケストレーション
│       ├── context.py            # グラフ展開オペレーション
│       └── cache.py              # クエリキャッシュ Mixin
│
├── repository/                    # リポジトリ層
│   ├── __init__.py
│   ├── graph_database/           # Neo4j データアクセス
│   │   ├── __init__.py
│   │   ├── connection.py         # 接続管理
│   │   ├── repository.py         # GraphDBRepository Facade
│   │   ├── contracts.py          # 型契約 (NodeSelector, etc.)
│   │   ├── crud.py               # 汎用 CRUD
│   │   ├── nodes.py              # ノード操作
│   │   ├── edges.py              # エッジ操作
│   │   ├── vectors.py            # ベクトルインデックス操作
│   │   ├── schema.py             # スキーマ操作
│   │   ├── queries.py            # 基本クエリテンプレート
│   │   └── query_templates.py    # 高度クエリテンプレート
│   ├── graph_ingestion/          # データ投入
│   │   ├── __init__.py
│   │   ├── parser.py             # 直タグ形式パーサー
│   │   └── loader.py             # Neo4j ローダー
│   ├── embedding/                # 埋め込み
│   │   ├── __init__.py
│   │   ├── core.py               # 抽象バックエンド
│   │   └── client.py             # HTTP 埋め込みクライアント
│   └── llm/                      # LLM
│       ├── __init__.py
│       ├── contracts.py          # LLM 型契約
│       ├── backend.py            # LiteLLM バックエンド
│       ├── client.py             # LLMClient Facade
│       ├── routing.py            # サービスルーティング
│       ├── cache.py              # レスポンスキャッシュ
│       ├── prompts.py            # プロンプト定義
│       └── specialized.py        # 特化 LLM 操作
│
└── utils/                        # ユーティリティ
    ├── __init__.py
    └── logger.py                 # EnhancedSearchLogger
```

---

## 3. データモデル設計

全モデルは Pydantic `BaseModel` を継承し、`extra="allow"` で未定義フィールドの受け入れを許容する。

### 3.1 ノードモデル

#### Primary ノード

**Slide** — スライド

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `title` | str | No | スライドタイトル |
| `page_number` | int | No | ページ番号 |
| `slide_type` | SlideType | No | スライド種別 |
| `slide_role` | SlideRole | No | スライドの役割 |
| `subject` | str | No | 主題 |
| `layout` | LayoutType | No | レイアウト種別 |
| `message` | str | No | メッセージ |
| `information_flow` | InformationFlow | No | 情報の流れ |
| `summary` | str | No | 要約 |
| `key_message` | str | No | キーメッセージ |
| `tone` | SlideTone | No | トーン |
| `tags` | list[str] | No | タグ |

**Group** — グルーピング

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `name` | str | No | グループ名 |
| `group_type` | GroupType | No | グループ種別 |
| `grouping_basis` | GroupingBasis | No | グルーピング根拠 |
| `internal_layout` | InternalLayout | No | 内部レイアウト |
| `position` | Position | No | 配置位置 |
| `confidence` | Confidence | No | 信頼度 |
| `summary` | str | No | 要約 |
| `tags` | list[str] | No | タグ |

**Object** — オブジェクト（テキストボックス、図形等）

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `additional_labels` | list[ObjectLabel] | No | 追加ラベル |
| `type` | ObjectType | No | オブジェクト種別 |
| `is_connector` | bool | No | コネクタか否か |
| `text` | str | No | テキスト内容 |
| `description` | str | No | 説明 |
| `embedding` | list[float] | No | 埋め込みベクトル (768次元) |
| `confidence` | Confidence | No | 信頼度 |
| `shape_type` | str | No | 図形タイプ |
| `tags` | list[str] | No | タグ |

#### Content ノード

**Fact** — 事実情報（数値・日付・KPI 等）

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `fact_type` | FactType | No | 事実タイプ |
| `name` | str | No | 名称 |
| `value` | str | No | 値 |
| `unit` | str | No | 単位 |
| `time_scope` | str | No | 時間範囲 |
| `source_object_id` | str | No | 出典オブジェクト ID |

**Definition** — 用語定義

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `term` | str | No | 用語 |
| `definition_text` | str | No | 定義テキスト |
| `context` | str | No | 文脈 |
| `source_object_id` | str | No | 出典オブジェクト ID |

**Action** — タスク・アクション

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `task` | str | No | タスク内容 |
| `owner` | str | No | 担当者 |
| `due_date` | str | No | 期限 |
| `status` | ActionStatus | No | ステータス |
| `priority` | ActionPriority | No | 優先度 |
| `source_object_id` | str | No | 出典オブジェクト ID |

#### Analysis ノード

**Comparison** — 比較

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `subject_a` | str | No | 比較対象 A |
| `subject_b` | str | No | 比較対象 B |
| `comparison_axis` | str | No | 比較軸 |
| `summary` | str | No | 要約 |
| `source_object_ids` | list[str] | No | 出典オブジェクト ID 群 |

**Insight** — 洞察

| フィールド | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `id` | str | Yes | 一意識別子 |
| `observation` | str | No | 観察事項 |
| `implication` | str | No | 示唆 |
| `source_type` | SourceType | No | ソース種別 |
| `source_object_id` | str | No | 出典オブジェクト ID |

### 3.2 エッジモデル

全エッジは `BaseEdge` を継承し、`from_id`（ソース）と `to_id`（ターゲット）を持つ。

| エッジクラス | Neo4j ラベル | 方向 | 固有プロパティ |
|------------|------------|------|-------------|
| `HasGroupEdge` | `HAS_GROUP` | Slide → Group | — |
| `MemberOfEdge` | `MEMBER_OF` | Object → Group | `role_in_group: RoleInGroup` |
| `OnSlideEdge` | `ON_SLIDE` | Object → Slide | — |
| `ParentOfEdge` | `PARENT_OF` | Object → Object | — |
| `DependsOnEdge` | `DEPENDS_ON` | Object → Object | `relation_type`, `via`, `description`, `confidence` |
| `ConnectsEdge` | `CONNECTS` | Connector → Object | `endpoint: EndpointType`, `connector_type` |
| `GroupDependsOnEdge` | `GROUP_DEPENDS_ON` | Group → Group | `backed_by`, `relation_type`, `description` |
| `ContainsSlideEdge` | `CONTAINS_SLIDE` | Presentation → Slide | `slide_order` |
| `ChildGroupOfEdge` | `CHILD_GROUP_OF` | Group → Group | — |
| `MentionsEdge` | `MENTIONS` | Object → Entity | `mention_type` |
| `EvidenceForEdge` | `EVIDENCE_FOR` | Object → Fact/Insight | `quotable_text` |
| `DependsOnActionEdge` | `DEPENDS_ON_ACTION` | Action → Action | `dependency_type` |

`EdgeData` コンテナが全エッジタイプのリストを保持する。

### 3.3 列挙型一覧

| 列挙型 | 値の例 | 用途 |
|-------|-------|------|
| `SlideType` | TITLE, TOC, BODY, DIAGRAM, FLOW, MATRIX, SUMMARY, ... | スライド種別 |
| `SlideRole` | COVER, INTRODUCTION, PROBLEM, SOLUTION, CONCLUSION, ... | スライドの役割 |
| `SlideTone` | EXPLANATORY, PERSUASIVE, REPORTING, PROPOSAL, ... | スライドのトーン |
| `GroupType` | FLOW_STEP, COMPARISON_CARD, HIERARCHY, MATRIX_CELL, ... | グループ種別 |
| `GroupingBasis` | PROXIMITY, SIMILARITY, ENCLOSURE, CONNECTION, SEMANTIC, ... | グルーピング根拠 |
| `InternalLayout` | HORIZONTAL, VERTICAL, GRID, FLOW, RADIAL, ... | 内部レイアウト |
| `ObjectType` | TEXTBOX, SHAPE, ARROW, LINE, IMAGE, TABLE, CHART, ... | オブジェクト種別 |
| `ObjectLabel` | TEXTBOX, SHAPE, ARROW, LINE, IMAGE, TABLE, CHART, ... | 追加ラベル |
| `LayoutType` | SINGLE_COLUMN, TWO_COLUMN, GRID, FLOW_DIAGRAM, ... | レイアウト種別 |
| `InformationFlow` | SEQUENTIAL, COMPARISON, HIERARCHICAL, RADIAL, ... | 情報の流れ |
| `Position` | TOP_LEFT, TOP_CENTER, CENTER, BOTTOM_RIGHT, ... | 配置位置 (9分割) |
| `Confidence` | HIGH, MEDIUM, LOW | 信頼度 |
| `FactType` | NUMBER, DATE, PERSON, ORGANIZATION, KPI, METRIC, ... | 事実タイプ |
| `ActionStatus` | NOT_STARTED, IN_PROGRESS, COMPLETED, ON_HOLD, UNKNOWN | ステータス |
| `ActionPriority` | HIGH, MEDIUM, LOW, UNKNOWN | 優先度 |
| `SourceType` | GRAPH, TABLE, DIAGRAM, TEXT | ソース種別 |
| `RoleInGroup` | HEADING, BODY, MAIN, SUPPLEMENT, ICON, DATA, ... | グループ内役割 |
| `RelationType` | BEFORE_AFTER, CAUSE_EFFECT, PARENT_CHILD, ANNOTATION, ... | 関係種別 (17種) |
| `EndpointType` | START, END, UNDIRECTED | コネクタ端点 |
| `ConnectorType` | ARROW_SOLID, ARROW_DASHED, LINE_SOLID, L_CONNECTOR, ... | コネクタ種別 |

### 3.4 GraphData コンテナ

```python
class GraphData(BaseModel):
    slides: list[Slide]
    groups: list[Group]
    objects: list[Object]
    facts: list[Fact]
    definitions: list[Definition]
    actions: list[Action]
    comparisons: list[Comparison]
    insights: list[Insight]
```

---

## 4. Repository 層詳細

### 4.1 Graph Database (`repository/graph_database/`)

#### Neo4jConnection (`connection.py`)

Neo4j ドライバーのライフサイクル管理を担う。

| メソッド | 説明 |
|---------|------|
| `__init__(settings)` | ドライバー生成 |
| `__enter__() / __exit__()` | コンテキストマネージャ |
| `verify_connectivity()` | 接続確認 |
| `clear_database()` | 全データ削除 |
| `close()` | ドライバークローズ |

#### GraphDBRepository (`repository.py`)

Neo4j 操作の Facade。内部で各操作モジュールに委譲する。

```mermaid
graph LR
    REPO["GraphDBRepository"] --> CRUD["GenericCRUD"]
    REPO --> NODES["NodeOperations"]
    REPO --> EDGES["EdgeOperations"]
    REPO --> VECTORS["VectorOperations"]
    REPO --> SCHEMA["SchemaOperations"]
    REPO --> QUERY["QueryOperations"]
```

| 操作モジュール | ファイル | 責務 |
|-------------|---------|------|
| `GenericCRUD` | `crud.py` | ノード・エッジの汎用 CRUD |
| `NodeOperations` | `nodes.py` | ノード固有のバルク操作 |
| `EdgeOperations` | `edges.py` | エッジ固有のバルク操作 |
| `VectorOperations` | `vectors.py` | ベクトルインデックス・検索 |
| `SchemaOperations` | `schema.py` | 制約・インデックス管理 |
| `QueryOperations` | `queries.py`, `query_templates.py` | クエリテンプレート |

#### 型契約 (`contracts.py`)

```python
@dataclass
class NodeSelector:
    label: str
    properties: dict[str, Any]

@dataclass
class EdgeSelector:
    type: str
    from_label: str
    to_label: str

@dataclass
class CRUDResult:
    created: int
    updated: int
    deleted: int
```

### 4.2 Graph Ingestion (`repository/graph_ingestion/`)

#### Parser (`parser.py`)

直タグ形式のテキストファイルをパースし、ノードとエッジのデータ構造に変換する。

**対応タグ:**
- ノード: `<slide>`, `<group>`, `<object>`, `<fact>`, `<definition>`, `<action>`, `<comparison>`, `<insight>`
- エッジ: `<depends_on>`, `<connects>`, `<mentions>`, `<contains_slide>`, `<child_group_of>`

**推論機能:**
- `<group>` の `member_object_ids` から `MEMBER_OF` エッジを自動推論
- `<group>` の `slide_id` から `HAS_GROUP` エッジを自動推論
- `<object>` の `slide_id` から `ON_SLIDE` エッジを自動推論

**型変換:**
- `"true"` / `"false"` → Python `bool`
- 数値文字列 → Python `int`

#### GraphLoader (`loader.py`)

パース済みデータを Neo4j に投入するバルクローダー。

| メソッド | 説明 |
|---------|------|
| `load_file(path, clear_first, with_embeddings)` | ファイルから一括投入 |
| `generate_embeddings()` | 未埋め込みオブジェクトの埋め込み生成 |
| `create_vector_index()` | HNSW ベクトルインデックス作成 |
| `drop_vector_index()` | ベクトルインデックス削除 |

### 4.3 Embedding (`repository/embedding/`)

#### EmbeddingClient (`client.py`)

HTTP 経由で埋め込みサーバーと通信するクライアント。**Singleton パターン**を採用。

| メソッド | 説明 |
|---------|------|
| `embed(text)` | クエリ用埋め込み（`"クエリ: "` プレフィックス） |
| `embed_document(text)` | ドキュメント用埋め込み（`"文章: "` プレフィックス） |
| `embed_batch(texts)` | バッチ埋め込み |
| `check_server_available()` | サーバー稼働確認 |

**キャッシュ:** LRU キャッシュ（1,000エントリ、TTL なし）

### 4.4 LLM (`repository/llm/`)

#### LLMClient (`client.py`) — Facade

```mermaid
graph LR
    CLI["LLMClient"] --> BACK["LiteLLMBackend"]
    CLI --> CACHE["LLMCache"]
    CLI --> SPEC["SpecializedInvokes"]
    BACK --> ROUTE["ServiceRouting"]
```

| コンポーネント | ファイル | 責務 |
|-------------|---------|------|
| `LiteLLMBackend` | `backend.py` | LiteLLM ライブラリを介した API 呼び出し |
| `LLMCache` | `cache.py` | LRU + TTL によるレスポンスキャッシュ |
| `ServiceRouting` | `routing.py` | サービス種別によるルーティング |
| `SpecializedInvokes` | `specialized.py` | ドメイン固有の LLM 操作 |
| `Prompts` | `prompts.py` | プロンプトテンプレート |

#### 特化メソッド (`specialized.py`)

| メソッド | 説明 | 用途 |
|---------|------|------|
| `invoke_answer()` | 検索結果から自然言語回答を生成 | Vector Mode |
| `invoke_adaptive_answer()` | 包括コンテキストをフィルタリングし回答 | Adaptive Mode |

---

## 5. Orchestration 層詳細

### 5.1 GraphRetriever (`orchestration/retriever/`)

**設計パターン: Facade + Composition + Mixin**

```mermaid
classDiagram
    class GraphRetriever {
        +vector_search(query_text, top_k, threshold)
        +adaptive_search(query_text, vector_top_k)
        +find_dependents(target_text)
        +search_objects(search_term)
        +get_group_members(group_name)
    }

    class QueryCacheMixin {
        -_cache: OrderedDict
        -_cache_timestamps: dict
        +_get_from_query_cache(key)
        +_store_in_query_cache(key, value)
        +get_cache_stats()
    }

    class BasicSearchOperations {
        +find_dependents(target_text)
        +search_objects(search_term)
        +get_group_members(group_name)
    }

    class VectorSearchOperations {
        +vector_search(query_text, top_k, threshold)
    }

    class ContextExpansionOperations {
        +expand_context(object_ids, ...)
        +comprehensive_expand(object_ids, ...)
    }

    class AdaptiveSearchOperations {
        +adaptive_search(query_text, vector_top_k)
    }

    GraphRetriever --|> QueryCacheMixin
    GraphRetriever *-- BasicSearchOperations
    GraphRetriever *-- VectorSearchOperations
    GraphRetriever *-- ContextExpansionOperations
    GraphRetriever *-- AdaptiveSearchOperations
    AdaptiveSearchOperations --> VectorSearchOperations
    AdaptiveSearchOperations --> ContextExpansionOperations
```

#### BasicSearchOperations (`basic.py`)

テキストベースの検索。Cypher パラメータ化クエリを使用。

| メソッド | Cypher パターン | 説明 |
|---------|---------------|------|
| `find_dependents(text)` | `MATCH (dep)-[d:DEPENDS_ON]->(target) WHERE target.text CONTAINS $text` | 依存オブジェクトの検索 |
| `search_objects(term)` | `MATCH (o:Object) WHERE o.text CONTAINS $term OR o.description CONTAINS $term` | テキスト検索 |
| `get_group_members(name)` | `MATCH (o:Object)-[m:MEMBER_OF]->(g:Group) WHERE g.name CONTAINS $name` | グループメンバー取得 |

#### VectorSearchOperations (`vector.py`)

| メソッド | パラメータ | 説明 |
|---------|----------|------|
| `vector_search(query_text, top_k=20, threshold=0.5)` | クエリテキスト | 埋め込みベクトルによる類似検索 |

**処理フロー:**
1. クエリキャッシュ確認
2. `EmbeddingClient.embed(query_text)` でベクトル生成
3. `GraphDBRepository.vector_search(embedding, top_k, threshold)` で Neo4j 検索
4. `PathTracer` に結果を記録
5. キャッシュに格納

#### ContextExpansionOperations (`context.py`)

| メソッド | 説明 |
|---------|------|
| `expand_context(object_ids, include_groups, include_dependencies, dependency_hops)` | パラメータ化されたグラフ展開 |
| `comprehensive_expand(object_ids, max_results, max_siblings=10)` | 全関係を取得する包括展開 |

**comprehensive_expand が取得する関係:**
- Outbound `DEPENDS_ON`
- Inbound `DEPENDS_ON`
- `MEMBER_OF` グループ
- 同グループ sibling（max_siblings 上限）
- `ON_SLIDE` スライド

#### AdaptiveSearchOperations (`adaptive.py`)

4ステップのパイプライン:
1. ベクトル検索 (top_k=5)
2. オブジェクトID抽出（重複排除・順序保持）
3. 包括的グラフ展開
4. 結果統合

### 5.2 AnswerGenerator (`answer_generator.py`)

検索結果を自然言語の回答にフォーマットする。

**結果タイプ判別:**

| 結果形式 | 判別キー | フォーマット |
|---------|---------|-----------|
| ベクトル検索結果 | `{node, score}` | 類似度スコア付きリスト |
| 依存関係結果 | `{dependent, target, d}` | "X depends on Y" チェーン |
| オブジェクト結果 | `{o, g, m}` | グループ所属付きリスト |
| その他 | — | 汎用フォーマット |

**LLM フォールバック:**
- LLM 利用可能時: `LLMClient.invoke_answer()` で自然言語回答を合成
- LLM 失敗時: `_generate_simple()` で結果タイプに応じた決定論的フォーマット

**`format_response()` の出力:**
- 回答テキスト
- 検索経路（オプション）
- 実行時間とヒット件数

### 5.3 PathTracer (`path_tracer.py`)

検索パイプラインの実行を追跡し、デバッグと透明性を提供する。

```python
@dataclass
class TraversalStep:
    node_id: str
    node_label: str
    node_text: str | None
    edge_label: str | None
    edge_properties: dict | None
    depth: int

@dataclass
class SearchPath:
    steps: list[TraversalStep]
    cypher_query: str | None
    execution_time_ms: float
    result_count: int

    def format_path() -> str  # 人間可読なパス表示
```

**PathTracer のライフサイクル:**
1. `start_trace(cypher_query)` — トレース開始
2. `add_node()` / `add_relationship()` — ステップ追加
3. `end_trace(result_count)` — トレース完了、`SearchPath` を返却

### 5.4 QueryTemplateSelector (`query_templates.py`)

ユーザクエリの意図を解析し、適切な Cypher テンプレートを選択する。

**意図検出キーワード（日本語 + 英語）:**

| 意図カテゴリ | キーワード例 |
|-----------|-----------|
| 依存関係 | 依存, depends, upstream, downstream, impact |
| グループ | グループ, group, member, sibling |
| スライド | スライド, slide, page, presentation |
| チェーン | チェーン, chain, multi-hop, traverse |
| 逆引き | から, from, 誰が, who, reverse |

**テンプレート:**
- `DEPENDENCIES_OUTBOUND` — 出力方向の依存関係
- `DEPENDENCIES_INBOUND` — 入力方向の依存関係
- `DEPENDENCY_CHAIN_2HOP` — 2ホップ依存チェーン
- `DEPENDENCY_CHAIN_3HOP` — 3ホップ依存チェーン
- `GROUP_CONTEXT` — グループコンテキスト
- `SLIDE_CONTEXT` — スライドコンテキスト
- `CROSS_RELATIONSHIP_EXPANSION` — デフォルトの複合展開

---

## 6. キャッシュ設計

```mermaid
graph LR
    subgraph "L1: Embedding Cache"
        EC["EmbeddingClient<br/>LRU 1,000件<br/>TTL: なし"]
    end
    subgraph "L2: Query Cache"
        QC["QueryCacheMixin<br/>LRU 200件<br/>TTL: 300秒"]
    end
    subgraph "L3: LLM Cache"
        LC["LLMCache<br/>LRU 500件<br/>TTL: 3,600秒"]
    end

    QUERY["クエリ"] --> QC
    QC --> EC
    EC --> EMB["Embedding Server"]
    QC --> NEO4J["Neo4j"]
    RESULT["結果"] --> LC
    LC --> LLM["LLM Service"]
```

| 層 | クラス | 実装 | サイズ | TTL | キー |
|----|------|------|-------|-----|------|
| L1 | `EmbeddingClient` | LRU (`OrderedDict`) | 1,000 | なし | `text + is_query` |
| L2 | `QueryCacheMixin` | LRU + TTL (`OrderedDict`) | 200 | 300秒 | `MD5(method + query + top_k + threshold)` |
| L3 | `LLMCache` | LRU + TTL (`OrderedDict`) | 500 | 3,600秒 | `MD5(messages + model + temperature + max_tokens)` |

**キャッシュ動作:**
- **L2 / L3:** エントリ取得時に TTL をチェック。期限切れの場合はキャッシュミスとして扱い、新たに取得した結果で上書き
- **LRU 方針:** アクセス時にエントリを末尾に移動。容量超過時は先頭（最古）を削除

---

## 7. 設定管理

Pydantic Settings を使用し、環境変数からの設定を管理する。

### 7.1 設定クラス構造

```python
Settings
├── Neo4jSettings    (env_prefix="NEO4J_")
├── LLMSettings      (env_prefix="LLM_")
└── EmbeddingSettings (env_prefix="EMBEDDING_")
```

### 7.2 環境変数マッピング

| 環境変数 | 設定クラス | フィールド | デフォルト |
|---------|----------|----------|----------|
| `NEO4J_URI` | Neo4jSettings | `uri` | `bolt://localhost:7687` |
| `NEO4J_USER` | Neo4jSettings | `user` | `neo4j` |
| `NEO4J_PASSWORD` | Neo4jSettings | `password` | `password` |
| `LLM_SERVICE` | LLMSettings | `service` | `lmstudio` |
| `LLM_API_BASE` | LLMSettings | `api_base` | `http://localhost:1234/v1` |
| `LLM_API_KEY` | LLMSettings | `api_key` | （空文字） |
| `LLM_MODEL` | LLMSettings | `model` | `local-model` |
| `EMBEDDING_MODEL` | EmbeddingSettings | `model_name` | `cl-nagoya/ruri-v3-310m` |
| `EMBEDDING_DIMENSION` | EmbeddingSettings | `dimension` | `768` |

### 7.3 設定読み込みフロー

```
get_settings()
  └── load_dotenv_if_exists()  # CWD/.env を読み込み
      └── Settings(
            neo4j=Neo4jSettings(),
            llm=LLMSettings(),
            embedding=EmbeddingSettings(),
          )
```

---

## 8. エラー処理方針

### 8.1 エラー分類と対応

| カテゴリ | トリガー | 対応 | 復帰 |
|---------|---------|------|------|
| 設定エラー | 不正なモード指定 | エラー表示 + Exit(1) | 不可 |
| 接続エラー | Neo4j 未接続 | エラー表示 + Exit(1) | 不可 |
| サービスエラー | 埋め込みサーバー未起動 | 警告表示 | REPL 継続 |
| 検索エラー | 検索中の例外 | "Search failed: ..." 表示 | REPL 継続 |
| LLM エラー (Vector) | LLM 呼び出し失敗 | 簡易フォーマットへフォールバック | REPL 継続 |
| LLM エラー (Adaptive) | LLM 呼び出し失敗 | エラーメッセージ表示 | REPL 継続 |

### 8.2 グレースフルデグラデーション

- LLM が利用不可の場合: `AnswerGenerator._generate_simple()` が結果タイプに応じた決定論的フォーマットを生成
- 埋め込みサーバーが未起動の場合: REPL は起動するが、検索は失敗する

---

## 9. 拡張ポイント

### 9.1 新しい検索モードの追加

1. `orchestration/retriever/` に新しいオペレーションクラスを作成
2. `GraphRetriever` にモード専用メソッドを追加
3. `usecase.py` の `_validate_repl_mode()` にモード名を追加
4. `_run_repl_search()` に分岐を追加
5. `_generate_repl_answer()` に回答生成パスを追加
6. 結果データ形式を定義
7. ドキュメント更新

### 9.2 新しいノードタイプの追加

1. `models/nodes/` に新しいモデルクラスを定義
2. `models/nodes/__init__.py` で re-export
3. `models/__init__.py` で re-export
4. `models/nodes/data.py` の `GraphData` にフィールド追加
5. `repository/graph_ingestion/parser.py` にパースロジック追加
6. `repository/graph_ingestion/loader.py` にロードロジック追加
7. `repository/graph_database/nodes.py` に操作追加

### 9.3 新しいエッジタイプの追加

1. `models/edges.py` に新しいエッジクラスを定義
2. `models/edges.py` の `EdgeData` にフィールド追加
3. `repository/graph_ingestion/parser.py` にパースロジック追加
4. `repository/graph_database/edges.py` に操作追加
