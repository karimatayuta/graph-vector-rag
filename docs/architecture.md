# Neo4j Graph RAG アーキテクチャ

## 概要

Neo4j Graph RAG は、Neo4j グラフデータベースに格納された PowerPoint スライド構造に対して、自然言語での検索と回答生成を行うシステムです。

### システム構成

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI (cli.py)                            │
│  ユーザー入力を受け付け、適切なモードで検索を実行               │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     GraphRetriever                              │
│  2種類の検索モードを実装                                        │
│  - vector_search()                                              │
│  - adaptive_search()                                            │
└─────────────────────────────────────────────────────────────────┘
          │                    │                    │
          ▼                    ▼                    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ EmbeddingClient│   │ Neo4jConnection│  │  LLMClient   │
│ (ベクトル検索) │   │ (Cypher実行)  │   │ (回答生成)   │
└──────────────┘    └──────────────┘    └──────────────┘
```

### グラフスキーマ

```
(Object) -[:DEPENDS_ON {type}]-> (Object)
    │
    ├── type: annotation   (注釈)
    ├── type: elaboration  (詳細説明)
    ├── type: description  (説明文)
    ├── type: hierarchy    (階層関係)
    └── type: stage_transition (フロー遷移)

(Object) -[:MEMBER_OF]-> (Group)
(Object) -[:ON_SLIDE]-> (Slide)
(Slide) -[:HAS_GROUP]-> (Group)
```

---

## 検索モード一覧

| モード | 説明 | LLM必須 | 推奨用途 |
|--------|------|:-------:|----------|
| **vector** | 意味的類似検索 | No | シンプルなキーワード検索 |
| **adaptive** | 包括展開 + LLMフィルタ | **Yes** | 汎用（自動適応） |

---

## 各モードの詳細

### 1. Vector Mode (デフォルト)

**コマンド:** `--mode vector`

**処理フロー:**
```
ユーザークエリ
    │
    ▼
[1] Embedding生成 (RURI V3 310M)
    │
    ▼
[2] ベクトルインデックス検索
    │
    ▼
[3] Top-K 結果を類似度順に返却
```

**特徴:**
- 最もシンプルで高速
- 意味的な類似性に基づく検索
- グラフ構造は考慮しない

**使用例:**
```bash
uv run python -m neo4j_graph_rag --mode vector
> 調達チェックリストとは？
```

---

### 2. Adaptive Mode

**コマンド:** `--mode adaptive` (自動的に `--llm` 有効化)

**処理フロー:**
```
ユーザークエリ
    │
    ▼
[1] ベクトル検索 (Top-5)
    │
    ▼
[2] 包括的グラフ展開 (comprehensive_expand)
    │   → すべての OUTBOUND DEPENDS_ON
    │   → すべての INBOUND DEPENDS_ON
    │   → グループメンバーシップ
    │   → 兄弟オブジェクト
    │   → スライドコンテキスト
    │   ※ フィルタリングなし
    │
    ▼
[3] LLM フィルタリング & 回答生成
    │   → 質問の意図を解釈
    │   → 関連する情報のみを抽出
    │   → 直接的な回答を生成
```

**包括的展開クエリ:**
```cypher
MATCH (obj:Object)
WHERE obj.id IN $object_ids
OPTIONAL MATCH (obj)-[r_out:DEPENDS_ON]->(out_target:Object)
OPTIONAL MATCH (in_source:Object)-[r_in:DEPENDS_ON]->(obj)
OPTIONAL MATCH (obj)-[:MEMBER_OF]->(grp:Group)
OPTIONAL MATCH (sibling:Object)-[:MEMBER_OF]->(grp)
OPTIONAL MATCH (obj)-[:ON_SLIDE]->(slide:Slide)
RETURN ...
```

**特徴:**
- **Few-shot例の手動調整が不要**
- すべてのデータを取得し、LLM が質問に応じてフィルタ
- 新しいクエリパターンにも自動対応
- ベクトル検索並みの使いやすさ

**使用例:**
```bash
uv run python -m neo4j_graph_rag --mode adaptive
> 調達チェックリストの注釈は？
> ガイドライン本紙の子要素は？
> 別紙1に関連するオブジェクトは？
```

---

## モードの選び方

```
質問の種類を判断
    │
    ├── シンプルなキーワード検索
    │   → vector (高速)
    │
    └── 関係性も含めた検索
        → adaptive (自動適応)
```

### 推奨モード

| ユースケース | 推奨モード |
|-------------|-----------|
| 素早く関連オブジェクトを見つけたい | `vector` |
| 注釈や説明文を見つけたい | `adaptive` |
| とりあえず動かしたい | `adaptive` |

---

## 実装ファイル

| ファイル | 役割 |
|---------|------|
| `cli.py` | CLI インターフェース、モード振り分け |
| `orchestration/retriever.py` | 各検索モードの実装 |
| `orchestration/answer_generator.py` | 回答生成・フォーマット |
| `llm/client.py` | LLM 呼び出し、プロンプト定義 |
| `embedding/client.py` | 埋め込みベクトル生成 |
| `db/connection.py` | Neo4j 接続管理 |
| `db/repository.py` | ベクトルインデックス操作 |
