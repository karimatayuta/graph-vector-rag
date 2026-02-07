# Neo4j Graph RAG システムフロー図

## 1. システム全体構成図

```mermaid
graph TB
    subgraph CLI["CLI Layer"]
        CLI_APP["cli.py<br/>Typer Application"]
        REPL["REPL Loop"]
    end

    subgraph Orchestration["Orchestration Layer"]
        UC["usecase.py<br/>Application Use Cases"]
        RET["GraphRetriever<br/>Facade"]
        AG["AnswerGenerator"]
        PT["PathTracer"]
        QT["QueryTemplateSelector"]

        subgraph Retriever["Retriever Components"]
            BASIC["BasicSearchOps"]
            VECTOR["VectorSearchOps"]
            CTX["ContextExpansionOps"]
            ADAPT["AdaptiveSearchOps"]
            CACHE_Q["QueryCacheMixin"]
        end
    end

    subgraph Repository["Repository Layer"]
        subgraph GraphDB["graph_database"]
            CONN["Neo4jConnection"]
            REPO["GraphDBRepository"]
        end

        subgraph Ingestion["graph_ingestion"]
            PARSER["Parser"]
            LOADER["GraphLoader"]
        end

        subgraph Embedding["embedding"]
            EMB_CLI["EmbeddingClient"]
        end

        subgraph LLM["llm"]
            LLM_CLI["LLMClient"]
            LLM_BACK["LiteLLMBackend"]
            LLM_CACHE["LLMCache"]
        end
    end

    subgraph External["External Services"]
        NEO4J[("Neo4j<br/>Graph Database")]
        EMB_SRV["Embedding Server<br/>FastAPI + ruri-v3-310m"]
        LLM_SRV["LLM Service<br/>LMStudio / OpenRouter / OpenAI"]
    end

    CLI_APP --> UC
    REPL --> UC
    UC --> RET
    UC --> AG
    UC --> LOADER
    RET --> BASIC
    RET --> VECTOR
    RET --> CTX
    RET --> ADAPT
    RET --> CACHE_Q
    AG --> LLM_CLI
    VECTOR --> EMB_CLI
    ADAPT --> VECTOR
    ADAPT --> CTX

    BASIC --> REPO
    VECTOR --> REPO
    CTX --> REPO
    LOADER --> REPO
    LOADER --> PARSER
    LOADER --> EMB_CLI

    REPO --> CONN
    CONN --> NEO4J
    EMB_CLI --> EMB_SRV
    LLM_CLI --> LLM_BACK
    LLM_BACK --> LLM_SRV
    LLM_CLI --> LLM_CACHE
```

## 2. データ投入フロー

`load` コマンド実行時の処理フローを示す。

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.py
    participant UC as usecase.py
    participant Loader as GraphLoader
    participant Parser as Parser
    participant Repo as GraphDBRepository
    participant Neo4j as Neo4j DB
    participant Emb as EmbeddingClient
    participant EmbSrv as Embedding Server

    User->>CLI: load file.md [--clear] [--embed]
    CLI->>UC: execute_load(file_path, clear, embed)
    UC->>Neo4j: verify_connectivity()
    UC->>Loader: load_file(file_path, clear_first, with_embeddings)

    alt clear_first=true
        Loader->>Neo4j: MATCH (n) DETACH DELETE n
    end

    Loader->>Parser: parse_file(file_path)
    Parser-->>Loader: ParsedData (nodes + edges)

    Loader->>Repo: ensure_constraints()
    Repo->>Neo4j: CREATE CONSTRAINT ...

    loop ノードタイプごと
        Loader->>Repo: upsert_nodes(slides)
        Loader->>Repo: upsert_nodes(groups)
        Loader->>Repo: upsert_nodes(objects)
        Loader->>Repo: upsert_nodes(facts, definitions, actions, ...)
        Repo->>Neo4j: MERGE (n {id: $id}) SET n += $props
    end

    loop エッジタイプごと
        Loader->>Repo: create_edges(has_group, member_of, depends_on, ...)
        Repo->>Neo4j: MATCH (a), (b) MERGE (a)-[r:TYPE]->(b)
    end

    alt with_embeddings=true
        Loader->>Repo: get_objects_without_embedding()
        loop 未埋め込みオブジェクトごと
            Loader->>Emb: embed_document(object.text)
            Emb->>EmbSrv: POST /embed {text, is_query=false}
            EmbSrv-->>Emb: {embedding, dimension}
            Loader->>Repo: update_node(id, {embedding: vector})
            Repo->>Neo4j: SET n.embedding = $vector
        end
    end

    Loader->>Repo: ensure_fulltext_indexes()
    Loader-->>UC: 完了
    UC-->>CLI: 結果表示（ノード数・エッジ数）
    CLI-->>User: Progress + Summary
```

## 3. Vector Mode 検索フロー

```mermaid
sequenceDiagram
    actor User
    participant REPL as REPL Loop
    participant Ret as GraphRetriever
    participant Cache as QueryCacheMixin
    participant Vec as VectorSearchOps
    participant Emb as EmbeddingClient
    participant EmbSrv as Embedding Server
    participant Repo as GraphDBRepository
    participant Neo4j as Neo4j DB
    participant PT as PathTracer
    participant AG as AnswerGenerator
    participant LLM as LLMClient

    User->>REPL: 質問テキスト入力
    REPL->>Ret: vector_search(query_text)
    Ret->>Vec: vector_search(query_text, top_k=20, threshold=0.5)

    Vec->>Cache: _get_from_query_cache(key)
    alt キャッシュヒット
        Cache-->>Vec: cached results
    else キャッシュミス
        Vec->>Emb: embed(query_text)
        Emb->>EmbSrv: POST /embed {text, is_query=true}
        Note over EmbSrv: "クエリ: " プレフィックス付加
        EmbSrv-->>Emb: {embedding: float[768]}
        Vec->>Repo: vector_search(embedding, top_k, threshold)
        Repo->>Neo4j: db.index.vector.queryNodes('object_embedding', $top_k, $embedding)
        Neo4j-->>Repo: [{node, score}, ...]
        Repo-->>Vec: results
        Vec->>Cache: _store_in_query_cache(key, results)
    end

    Vec->>PT: add_node() × N件
    Vec-->>Ret: (results, search_path)

    REPL->>AG: generate(question, results, search_path)
    AG->>LLM: invoke_answer(question, results, path)
    alt LLM成功
        LLM-->>AG: 生成された回答
    else LLM失敗
        AG->>AG: _generate_simple(results)
        Note over AG: フォールバック:<br/>類似度スコア付きリスト表示
    end

    AG->>AG: format_response(answer, path)
    AG-->>REPL: フォーマット済み回答
    REPL-->>User: 回答 + 検索経路 + 実行時間
```

## 4. Adaptive Mode 検索フロー

```mermaid
sequenceDiagram
    actor User
    participant REPL as REPL Loop
    participant Ret as GraphRetriever
    participant Adapt as AdaptiveSearchOps
    participant Vec as VectorSearchOps
    participant Ctx as ContextExpansionOps
    participant Repo as GraphDBRepository
    participant Neo4j as Neo4j DB
    participant PT as PathTracer
    participant LLM as LLMClient

    User->>REPL: 質問テキスト入力
    REPL->>Ret: adaptive_search(query_text)
    Ret->>Adapt: adaptive_search(query_text, vector_top_k=5)

    Note over Adapt: Step 1: ベクトル検索
    Adapt->>Vec: vector_search(query_text, top_k=5)
    Vec-->>Adapt: vector_results [{node, score}, ...]

    Note over Adapt: Step 2: オブジェクトID抽出
    Adapt->>Adapt: extract object_ids (重複排除・順序保持)

    Note over Adapt: Step 3: 包括的グラフ展開
    Adapt->>Ctx: comprehensive_expand(object_ids)
    Ctx->>Repo: 包括展開クエリ実行
    Repo->>Neo4j: MATCH (obj) WHERE obj.id IN $ids<br/>OPTIONAL MATCH outbound DEPENDS_ON<br/>OPTIONAL MATCH inbound DEPENDS_ON<br/>OPTIONAL MATCH MEMBER_OF groups<br/>OPTIONAL MATCH siblings<br/>OPTIONAL MATCH ON_SLIDE
    Neo4j-->>Repo: comprehensive context records
    Repo-->>Ctx: context data
    Ctx-->>Adapt: comprehensive_context

    Note over Adapt: Step 4: 結果統合
    Adapt->>Adapt: {query, vector_results, comprehensive_context, mode: "adaptive"}
    Adapt->>PT: add nodes & relationships
    Adapt-->>Ret: (results, search_path)

    REPL->>LLM: invoke_adaptive_answer(question, vector_results, comprehensive_context)
    Note over LLM: LLMが質問意図を解釈し<br/>関連情報をフィルタリング<br/>直接的な回答を生成
    LLM-->>REPL: 生成された回答

    REPL-->>User: 回答 + 検索経路 + 実行時間
```

## 5. REPL 初期化フロー

```mermaid
flowchart TD
    START([REPL起動]) --> VALIDATE{モード検証<br/>vector / adaptive}
    VALIDATE -->|不正| ERROR_MODE["エラー表示<br/>Exit(1)"]
    VALIDATE -->|OK| BANNER[バナー表示]

    BANNER --> CONNECT[Neo4j接続確認<br/>verify_connectivity]
    CONNECT -->|失敗| ERROR_CONN["接続エラー表示<br/>Exit(1)"]
    CONNECT -->|成功| CHECK_EMB[埋め込み数確認<br/>count_objects_with_embedding]

    CHECK_EMB -->|0件| WARN_EMB["Warning: No embeddings found"]
    CHECK_EMB -->|1件以上| CHECK_SRV[埋め込みサーバー確認]
    WARN_EMB --> CHECK_SRV

    CHECK_SRV[Embedding Server<br/>check_server_available] -->|OK| SRV_OK["connected"]
    CHECK_SRV -->|失敗| SRV_ERR["Error: server not running"]

    SRV_OK --> INIT[ランタイム初期化]
    SRV_ERR --> INIT

    INIT --> INIT_LLM["LLMClient(settings.llm)"]
    INIT_LLM --> INIT_RET["GraphRetriever(conn, enable_vector_search)"]
    INIT_RET --> INIT_AG["AnswerGenerator(llm_client)"]
    INIT_AG --> INIT_LOADER["GraphLoader(conn, console)"]

    INIT_LOADER --> PROMPT[プロンプト表示<br/>Type /help for commands]
    PROMPT --> LOOP{ユーザー入力待ち}

    LOOP -->|/command| CMD[コマンド処理]
    LOOP -->|質問テキスト| SEARCH[検索実行]
    LOOP -->|/exit| EXIT([終了])
    LOOP -->|Ctrl+C| CONTINUE["Use /exit to quit"]
    LOOP -->|EOF| EXIT

    CMD --> LOOP
    SEARCH --> LOOP
    CONTINUE --> LOOP
```

## 6. グラフデータモデル

```mermaid
erDiagram
    Presentation ||--o{ Slide : CONTAINS_SLIDE
    Slide ||--o{ Group : HAS_GROUP
    Slide ||--o{ Object : ON_SLIDE
    Group ||--o{ Object : MEMBER_OF
    Group ||--o{ Group : CHILD_GROUP_OF
    Group ||--o{ Group : GROUP_DEPENDS_ON

    Object ||--o{ Object : DEPENDS_ON
    Object ||--o{ Object : PARENT_OF
    Object ||--o{ Object : CONNECTS

    Object ||--o{ Fact : MENTIONS
    Object ||--o{ Definition : MENTIONS
    Object ||--o{ Action : MENTIONS
    Object ||--o{ Comparison : MENTIONS
    Object ||--o{ Insight : MENTIONS
    Object ||--o{ Fact : EVIDENCE_FOR
    Object ||--o{ Insight : EVIDENCE_FOR
    Action ||--o{ Action : DEPENDS_ON_ACTION

    Slide {
        string id PK
        string title
        int page_number
        enum slide_type
        enum slide_role
        string subject
        enum layout
        enum information_flow
        string summary
    }

    Group {
        string id PK
        string name
        enum group_type
        enum grouping_basis
        enum internal_layout
        enum position
        enum confidence
        string summary
    }

    Object {
        string id PK
        enum type
        boolean is_connector
        string text
        string description
        list_float embedding
        enum confidence
        string shape_type
    }

    Fact {
        string id PK
        enum fact_type
        string name
        string value
        string unit
        string time_scope
    }

    Definition {
        string id PK
        string term
        string definition_text
        string context
    }

    Action {
        string id PK
        string task
        string owner
        string due_date
        enum status
        enum priority
    }

    Comparison {
        string id PK
        string subject_a
        string subject_b
        string comparison_axis
        string summary
    }

    Insight {
        string id PK
        string observation
        string implication
        enum source_type
    }
```

## 7. キャッシュ階層図

```mermaid
graph TB
    subgraph L1["L1: Embedding Cache"]
        EMB_CACHE["EmbeddingClient LRU Cache<br/>サイズ: 1,000エントリ<br/>TTL: なし（永続）<br/>キー: text + is_query"]
    end

    subgraph L2["L2: Query Result Cache"]
        Q_CACHE["QueryCacheMixin LRU Cache<br/>サイズ: 200エントリ<br/>TTL: 300秒 (5分)<br/>キー: method + query + top_k + threshold"]
    end

    subgraph L3["L3: LLM Response Cache"]
        LLM_CACHE["LLMCache LRU Cache<br/>サイズ: 500エントリ<br/>TTL: 3,600秒 (1時間)<br/>キー: messages + model + temperature + max_tokens"]
    end

    USER["ユーザクエリ"] --> Q_CACHE
    Q_CACHE -->|ミス| EMB_CACHE
    EMB_CACHE -->|ミス| EMB_SRV["Embedding Server"]
    EMB_SRV --> EMB_CACHE
    EMB_CACHE --> NEO4J["Neo4j Vector Search"]
    NEO4J --> Q_CACHE

    Q_CACHE --> LLM_CACHE
    LLM_CACHE -->|ミス| LLM_SRV["LLM Service"]
    LLM_SRV --> LLM_CACHE
    LLM_CACHE --> ANSWER["回答生成"]

    style L1 fill:#e1f5fe
    style L2 fill:#fff3e0
    style L3 fill:#f3e5f5
```
