# Neo4j Graph RAG

PowerPoint スライドの構造化データを Neo4j グラフデータベースに投入し、自然言語で探索・質問応答する CLI ツールです。

## 特徴

- **グラフベース RAG** — スライド内のオブジェクト間の依存関係・グループ構造をグラフとして活用
- **2つの検索モード** — 高速なベクトル検索 (Vector) と、グラフ展開 + LLM フィルタリングによる Adaptive 検索
- **豊富なデータモデル** — Slide, Group, Object に加え、Fact, Definition, Action, Comparison, Insight を格納
- **対話型 REPL** — スラッシュコマンドと自然言語クエリによるインタラクティブ検索
- **マルチ LLM 対応** — LM Studio（ローカル）、OpenRouter、OpenAI を切替可能
- **日本語埋め込み** — ruri-v3-310m モデルによる高品質な日本語ベクトル検索

## アーキテクチャ

```mermaid
graph TB
    subgraph CLI
        APP["Typer CLI / REPL"]
    end

    subgraph Orchestration
        UC["Use Cases"]
        RET["GraphRetriever"]
        AG["AnswerGenerator"]
    end

    subgraph Repository
        GDB["GraphDBRepository"]
        ING["Parser + Loader"]
        EMB["EmbeddingClient"]
        LLM["LLMClient"]
    end

    subgraph External
        NEO4J[("Neo4j")]
        EMB_SRV["Embedding Server"]
        LLM_SRV["LLM Service"]
    end

    APP --> UC
    UC --> RET
    UC --> AG
    UC --> ING
    RET --> GDB
    RET --> EMB
    AG --> LLM
    ING --> GDB
    ING --> EMB
    GDB --> NEO4J
    EMB --> EMB_SRV
    LLM --> LLM_SRV
```

詳細は [システムフロー図](docs/system-flow.md) を参照してください。

## 前提条件

- Python 3.13+
- Docker / Docker Compose（Neo4j 起動用）
- uv（パッケージマネージャ）

## セットアップ

### 1. 依存関係のインストール

```bash
uv sync

# 開発用ツールも含める場合
uv sync --extra dev
```

### 2. Neo4j の起動

```bash
docker-compose up -d
```

- Neo4j Browser: http://localhost:7474
- User: `neo4j` / Password: `password`

### 3. 環境変数の設定

```bash
cp .env.example .env
```

`.env` を編集して LLM の接続先を設定します:

```bash
# LLM 設定 (必須): lmstudio | openrouter | openai
LLM_API_BASE=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-v1-your-key-here
LLM_MODEL=anthropic/claude-3.5-sonnet

# Neo4j 接続 (デフォルト値で docker-compose に対応)
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# 埋め込みモデル (デフォルト値のまま使用可)
EMBEDDING_MODEL=cl-nagoya/ruri-v3-310m
EMBEDDING_DIMENSION=768
EMBEDDING_SERVER_URL=http://127.0.0.1:8100

# 実行時パラメータ (任意)
LLM_DEFAULT_TEMPERATURE=0.7
LLM_DEFAULT_MAX_TOKENS=2048
LLM_CACHE_SIZE=500
LLM_CACHE_TTL_SECONDS=3600
RETRIEVER_QUERY_CACHE_SIZE=200
RETRIEVER_QUERY_CACHE_TTL=300
```

`LLM_API_BASE` はプレフィックス記法にも対応しています: `openrouter+https://openrouter.ai/api/v1`
その他の調整可能な設定は `.env.example`（`LLM_*` / `EMBEDDING_*` / `RETRIEVER_*`）に一覧化しています。

### 4. 埋め込みサーバーの起動

```bash
uv run python -m neo4j_graph_rag.embedding_server --port 8100
```

初回起動時にモデルをダウンロードするため、数分かかることがあります。一度起動すれば、CLI 実行のたびにモデルをロードする時間を省けます。

### 5. データの投入

```bash
# データファイルを Neo4j にロード
uv run python -m neo4j_graph_rag load data/sample/sample-20260206-ver6.md

# ベクトルインデックスを作成
uv run python -m neo4j_graph_rag index --create

# 埋め込みを生成
uv run python -m neo4j_graph_rag embed
```

## 使い方

### REPL の起動

```bash
# Vector Mode (デフォルト)
uv run python -m neo4j_graph_rag --mode vector

# Adaptive Mode
uv run python -m neo4j_graph_rag --mode adaptive

# 詳細ログ付き
uv run python -m neo4j_graph_rag --mode adaptive --verbose
```

REPL 内では自然言語で質問を入力するか、スラッシュコマンドを使用します:

```
> 調達チェックリストとは？
> 別紙1に関連するオブジェクトは？
> /status
> /help
> /exit
```

### CLI コマンド

| コマンド | 説明 |
|---------|------|
| `load <file> [--clear] [--embed]` | ファイルから Neo4j にデータ投入 |
| `clear` | DB 全消去（確認あり） |
| `status` | 接続状態・ノード数・埋め込み状況を表示 |
| `embed` | 全 Object ノードの埋め込みを生成 |
| `index --create / --drop` | ベクトルインデックスの作成・削除 |
| `repl [--mode MODE] [--verbose] [--debug]` | 対話型 REPL の起動 |

### REPL コマンド

| コマンド | 説明 |
|---------|------|
| `/load <file>` | データファイルをロード |
| `/embed` | 埋め込み生成 + インデックス作成 |
| `/index` | ベクトルインデックスを作成 |
| `/status` | 接続状態を表示 |
| `/clear` | DB 全消去 |
| `/help` | ヘルプ表示 |
| `/exit`, `/quit` | REPL を終了 |

## 検索モード

| | Vector Mode | Adaptive Mode |
|---|------------|---------------|
| **CLI 指定** | `--mode vector` | `--mode adaptive` |
| **検索方式** | ベクトル類似検索のみ | ベクトル検索 + グラフ展開 + LLM フィルタ |
| **LLM** | 回答生成に使用 | フィルタリング + 回答生成に使用 |
| **グラフ走査** | なし | DEPENDS_ON, MEMBER_OF, ON_SLIDE, siblings |
| **速度** | 高速 (~150ms) | 中速 (~500ms+) |
| **推奨用途** | 素早くキーワード検索 | 関係性を含む包括的検索 |

## 入力データ形式

直タグ形式（XMLライク）でデータを記述します:

```xml
<slide>
  id: s01
  title: プロジェクト概要
  page_number: 1
  slide_type: BODY
</slide>

<group>
  id: s01-grp-001
  name: メインコンテンツ
  group_type: CONTENT_AREA
  slide_id: s01
  member_object_ids: s01-obj-001, s01-obj-002
</group>

<object>
  id: s01-obj-001
  type: TEXTBOX
  text: プロジェクトの目的
</object>

<depends_on>
  from_id: s01-obj-002
  to_id: s01-obj-001
  type: 注釈・補足
</depends_on>

<fact>
  id: s01-fact-001
  fact_type: KPI
  name: 売上目標
  value: 1000万円
</fact>
```

対応タグ: `<slide>`, `<group>`, `<object>`, `<depends_on>`, `<fact>`, `<definition>`, `<action>`, `<comparison>`, `<insight>`, `<connects>`, `<mentions>`, `<contains_slide>`, `<child_group_of>`

## グラフスキーマ

### ノードタイプ

| ノード | 説明 |
|-------|------|
| **Slide** | スライド（タイトル、種別、レイアウト等） |
| **Group** | オブジェクトのグルーピング（種別、レイアウト等） |
| **Object** | テキストボックス、図形、コネクタ等（テキスト、埋め込みベクトル等） |
| **Fact** | 数値・日付・KPI 等の事実情報 |
| **Definition** | 用語定義 |
| **Action** | タスク・アクションアイテム |
| **Comparison** | A vs B の比較 |
| **Insight** | 観察と示唆 |

### 主要な関係性

```
(Slide) -[:HAS_GROUP]-> (Group)
(Object) -[:MEMBER_OF]-> (Group)
(Object) -[:ON_SLIDE]-> (Slide)
(Object) -[:DEPENDS_ON {type, via}]-> (Object)
(Object) -[:MENTIONS]-> (Fact | Definition | Action | ...)
(Group) -[:GROUP_DEPENDS_ON]-> (Group)
(Group) -[:CHILD_GROUP_OF]-> (Group)
```

## 開発

### テスト

```bash
uv run pytest
```

### コードスタイル

- Pydantic モデルのフィールド定義は [CLAUDE.md](CLAUDE.md) のフォーマット規則に従うこと
- 遅延インポート: `torch`, `sentence_transformers`, `litellm` は必要時のみインポート

## ドキュメント

| ドキュメント | 内容 |
|-----------|------|
| [機能設計書](docs/functional-design.md) | 機能一覧、CLI/REPL 仕様、検索モード仕様、データ投入仕様 |
| [詳細設計書](docs/detailed-design.md) | アーキテクチャ、データモデル、Repository/Orchestration 層の詳細 |
| [システムフロー図](docs/system-flow.md) | Mermaid 形式のシステム構成図・処理フロー図 |
| [Vector Mode ウォークスルー](docs/rag-vector-mode-walkthrough.md) | Vector Mode の詳細な処理フロー解説 |

## ライセンス

MIT
