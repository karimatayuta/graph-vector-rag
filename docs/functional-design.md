# Neo4j Graph RAG 機能設計書

## 1. システム概要

### 1.1 目的

Neo4j Graph RAG は、PowerPoint スライドの構造化データ（XMLライクな直タグ形式）を Neo4j グラフデータベースに投入し、自然言語による検索・質問応答を実現する CLI ツールである。

### 1.2 対象ユーザー

- スライド資料の構造を分析・検索したいユーザー
- グラフ構造を活用した RAG（Retrieval-Augmented Generation）を利用したいユーザー

### 1.3 技術スタック

| カテゴリ | 技術 | バージョン | 用途 |
|---------|------|----------|------|
| 言語 | Python | 3.13+ | 実行環境 |
| グラフDB | Neo4j | 5.0+ | データ格納・検索 |
| CLI | Typer | 0.9+ | コマンドライン |
| UI | Rich | 13.0+ | ターミナル表示 |
| データモデル | Pydantic | 2.0+ | バリデーション |
| 設定管理 | Pydantic Settings | 2.0+ | 環境変数管理 |
| LLM | LiteLLM | 1.0+ | LLMバックエンド統合 |
| 埋め込みモデル | Sentence Transformers | 2.0+ | ベクトル生成 |
| 埋め込みサーバー | FastAPI + Uvicorn | 0.115+ | HTTP API |
| HTTP クライアント | httpx | 0.27+ | 埋め込みサーバー通信 |

---

## 2. 機能一覧

| # | 機能カテゴリ | 機能名 | 説明 |
|---|------------|--------|------|
| F-01 | データ投入 | ファイルロード | 直タグ形式ファイルを解析し Neo4j にノード・エッジを投入 |
| F-02 | データ投入 | DB 全消去 | Neo4j データベースの全データを削除 |
| F-03 | 管理 | ステータス確認 | DB 接続状態・ノード数・埋め込み状況を表示 |
| F-04 | 埋め込み | 埋め込み生成 | 全 Object ノードに対してベクトルを生成 |
| F-05 | インデックス | ベクトルインデックス管理 | HNSW ベクトルインデックスの作成・削除 |
| F-06 | 検索 | Vector Mode 検索 | 意味的類似性に基づくベクトル検索 |
| F-07 | 検索 | Adaptive Mode 検索 | ベクトル検索 + グラフ展開 + LLM フィルタリング |
| F-08 | 対話 | REPL モード | 対話型の検索インターフェース |
| F-09 | 回答生成 | 自然言語回答 | 検索結果から LLM による回答を生成 |
| F-10 | サーバー | 埋め込みサーバー | ruri-v3-310m モデルによるベクトル生成 API |

---

## 3. CLI コマンド仕様

### 3.1 `load` — ファイルロード

```
neo4j-graph-rag load <file_path> [--clear] [--embed]
```

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|-----------|---|------|----------|------|
| `file_path` | Path | Yes | — | 入力ファイルパス（.md） |
| `--clear, -c` | bool | No | false | ロード前に DB を全消去 |
| `--embed, -e` | bool | No | false | ロード後に埋め込みを生成 |

**処理内容:**
1. Neo4j 接続を確認
2. `--clear` 指定時: 既存データを全削除
3. ファイルを解析（直タグ形式パーサー）
4. ノードとエッジを Neo4j に投入（MERGE による Upsert）
5. `--embed` 指定時: 全 Object ノードの埋め込みを生成

**出力:** 投入されたノード数・エッジ数のサマリー

**エラー時:** エラーメッセージを表示し Exit(1)

### 3.2 `clear` — DB 全消去

```
neo4j-graph-rag clear
```

| パラメータ | 型 | 必須 | 説明 |
|-----------|---|------|------|
| なし | — | — | — |

**処理内容:**
1. 確認プロンプトを表示（"Are you sure you want to clear all data?"）
2. 承認された場合: `MATCH (n) DETACH DELETE n` を実行

**出力:** "Database cleared successfully."

### 3.3 `status` — ステータス確認

```
neo4j-graph-rag status
```

**処理内容:**
1. 設定情報を表示（Neo4j URI, LLM サービス, モデル, API キー状態）
2. Neo4j 接続を検証
3. ラベルごとのノード数を取得・表示
4. 埋め込み済み Object 数 / 全 Object 数を表示

**出力例:**
```
Neo4j URI: bolt://localhost:7687
Neo4j User: neo4j
LLM Service: openrouter
LLM Model: anthropic/claude-3.5-sonnet
Connection: OK

Node counts:
  Slide: 3
  Group: 15
  Object: 45

Embeddings: 45/45 objects
```

### 3.4 `embed` — 埋め込み生成

```
neo4j-graph-rag embed
```

**処理内容:**
1. Neo4j 接続を確認
2. 埋め込みサーバーに接続
3. 埋め込み未生成の全 Object ノードに対してベクトルを生成
4. 各 Object ノードの `embedding` プロパティを更新

**前提条件:** 埋め込みサーバーが起動済みであること

### 3.5 `index` — ベクトルインデックス管理

```
neo4j-graph-rag index --create
neo4j-graph-rag index --drop
```

| パラメータ | 型 | 必須 | 説明 |
|-----------|---|------|------|
| `--create, -c` | bool | No | ベクトルインデックスを作成 |
| `--drop, -d` | bool | No | ベクトルインデックスを削除 |

**インデックス仕様:**
- インデックス名: `object_embedding`
- 対象ノード: `Object`
- 対象プロパティ: `embedding`
- アルゴリズム: HNSW
- 次元数: 768
- 類似度関数: cosine

**注意:** `--create` も `--drop` も指定しない場合はエラー

### 3.6 `repl` — 対話型 REPL モード

```
neo4j-graph-rag repl [--mode MODE] [--verbose] [--debug]
```

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|-----------|---|------|----------|------|
| `--mode, -m` | str | No | vector | 検索モード: `vector` / `adaptive` |
| `--verbose` | bool | No | false | 詳細な処理ステップを表示 |
| `--debug` | bool | No | false | stderr へのデバッグログを有効化 |

**デフォルト動作:** サブコマンド未指定の場合も REPL モードが起動する（`neo4j-graph-rag --mode vector` と同等）

---

## 4. REPL コマンド仕様

REPL 起動後に使用可能なスラッシュコマンドの一覧。

| コマンド | 引数 | 説明 |
|---------|------|------|
| `/load <file>` | ファイルパス（必須） | データファイルを Neo4j にロード |
| `/embed` | なし | 埋め込み生成 + ベクトルインデックス作成 |
| `/index` | なし | ベクトルインデックスを作成 |
| `/status` | なし | DB 接続状態・ノード数を表示 |
| `/clear` | なし | DB 全消去（確認あり） |
| `/help` | なし | コマンド一覧を表示 |
| `/exit`, `/quit`, `/q` | なし | REPL を終了 |

スラッシュコマンド以外の入力は、自然言語の検索クエリとして処理される。

---

## 5. 検索モード仕様

### 5.1 Vector Mode

**概要:** 純粋な意味的類似性に基づくベクトル検索を行う。

| 項目 | 値 |
|------|-----|
| CLI 指定 | `--mode vector` |
| LLM | 必須（回答生成に使用） |
| 埋め込みサーバー | 必須 |
| デフォルトパラメータ | `top_k=20`, `similarity_threshold=0.5` |
| グラフ走査 | なし（ベクトル検索のみ） |
| 速度 | 高速（~150ms） |

**処理手順:**
1. ユーザクエリを埋め込みベクトルに変換
2. Neo4j の HNSW ベクトルインデックスで類似検索
3. 類似度スコアが閾値以上の上位 K 件を取得
4. LLM で自然言語の回答を生成（失敗時は類似度スコア付きリスト表示にフォールバック）

**出力データ形式:**
```python
[
    {"node": {... Object properties ...}, "score": 0.85},
    {"node": {... Object properties ...}, "score": 0.72},
    ...
]
```

### 5.2 Adaptive Mode

**概要:** ベクトル検索を起点に包括的なグラフ展開を行い、LLM がフィルタリング・回答を生成する。

| 項目 | 値 |
|------|-----|
| CLI 指定 | `--mode adaptive` |
| LLM | 必須（フィルタリング + 回答生成） |
| 埋め込みサーバー | 必須 |
| ベクトル検索パラメータ | `top_k=5` |
| グラフ展開 | 包括的（DEPENDS_ON, MEMBER_OF, ON_SLIDE, siblings） |
| 速度 | 中速（~500ms+） |

**処理手順:**
1. ユーザクエリでベクトル検索（top_k=5）
2. 検索結果からオブジェクト ID を抽出（重複排除・順序保持）
3. 包括的グラフ展開:
   - Outbound `DEPENDS_ON` 関係
   - Inbound `DEPENDS_ON` 関係
   - `MEMBER_OF` グループ
   - 同グループの兄弟オブジェクト（最大10件）
   - `ON_SLIDE` スライドコンテキスト
4. LLM が質問意図に基づいて関連情報をフィルタリング・回答生成

**出力データ形式:**
```python
[
    {
        "query": "ユーザクエリ",
        "vector_results": [...],
        "comprehensive_context": [...],
        "mode": "adaptive"
    }
]
```

### 5.3 モード選択ガイド

| ユースケース | 推奨モード | 理由 |
|-------------|-----------|------|
| 素早く関連オブジェクトを見つけたい | `vector` | 高速・シンプル |
| 依存関係や注釈を含めて調べたい | `adaptive` | グラフ構造を活用 |
| 初めて使う・とりあえず試したい | `adaptive` | 自動適応で使いやすい |
| 大量データでの高速検索 | `vector` | DB 負荷が低い |

---

## 6. データ投入仕様

### 6.1 入力フォーマット（直タグ形式）

XMLライクな直タグ形式でデータを記述する。`<node>/<edge>` 形式は非対応。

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
  description: プロジェクトの目的を説明するテキスト
</object>

<depends_on>
  from_id: s01-obj-002
  to_id: s01-obj-001
  type: 注釈・補足
  via: direct
</depends_on>

<fact>
  id: s01-fact-001
  fact_type: KPI
  name: 売上目標
  value: 1000万円
  source_object_id: s01-obj-003
</fact>

<definition>
  id: s01-def-001
  term: RAG
  definition_text: Retrieval-Augmented Generation の略
</definition>

<action>
  id: s01-act-001
  task: レビュー実施
  owner: 田中
  status: NOT_STARTED
  priority: HIGH
</action>

<comparison>
  id: s01-cmp-001
  subject_a: 案A
  subject_b: 案B
  comparison_axis: コスト
</comparison>

<insight>
  id: s01-ins-001
  observation: コストが前年比20%増加
  implication: 予算見直しが必要
  source_type: GRAPH
</insight>
```

### 6.2 対応ノードタイプ

| # | ノードタイプ | 説明 | 必須フィールド |
|---|------------|------|-------------|
| 1 | `Slide` | スライド | `id` |
| 2 | `Group` | オブジェクトのグルーピング | `id` |
| 3 | `Object` | テキストボックス、図形等 | `id` |
| 4 | `Fact` | 数値・日付・KPI 等の事実 | `id` |
| 5 | `Definition` | 用語定義 | `id` |
| 6 | `Action` | タスク・TODO | `id` |
| 7 | `Comparison` | A vs B の比較 | `id` |
| 8 | `Insight` | 観察と示唆 | `id` |

### 6.3 対応エッジタイプ

| # | エッジタイプ | 方向 | 説明 | 主要プロパティ |
|---|-----------|------|------|-------------|
| 1 | `HAS_GROUP` | Slide → Group | スライドがグループを含む | — |
| 2 | `MEMBER_OF` | Object → Group | オブジェクトがグループに所属 | `role_in_group` |
| 3 | `ON_SLIDE` | Object → Slide | オブジェクトがスライド上に存在 | — |
| 4 | `PARENT_OF` | Object → Object | 視覚的な包含関係 | — |
| 5 | `DEPENDS_ON` | Object → Object | 意味的依存（下流→上流） | `relation_type`, `via`, `description`, `confidence` |
| 6 | `CONNECTS` | Connector → Object | コネクタの接続先 | `endpoint`, `connector_type` |
| 7 | `GROUP_DEPENDS_ON` | Group → Group | グループレベル依存 | `backed_by`, `relation_type` |
| 8 | `CONTAINS_SLIDE` | Presentation → Slide | スライドの格納 | `slide_order` |
| 9 | `CHILD_GROUP_OF` | Group → Group | グループのネスト | — |
| 10 | `MENTIONS` | Object → Entity | エンティティへの言及 | `mention_type` |
| 11 | `EVIDENCE_FOR` | Object → Fact/Insight | エビデンス提供 | `quotable_text` |
| 12 | `DEPENDS_ON_ACTION` | Action → Action | アクション間の依存 | `dependency_type` |

---

## 7. 埋め込みサーバー仕様

### 7.1 概要

- **実装:** FastAPI アプリケーション (`embedding_server.py`)
- **モデル:** `cl-nagoya/ruri-v3-310m`（768次元）
- **デフォルトポート:** 8100
- **ホスト:** 127.0.0.1

### 7.2 起動方法

```bash
uv run python -m neo4j_graph_rag.embedding_server [--port 8100] [--host 127.0.0.1]
```

### 7.3 API エンドポイント

#### `GET /health` — ヘルスチェック

**レスポンス:**
```json
{
    "status": "healthy",
    "model": "cl-nagoya/ruri-v3-310m",
    "dimension": 768
}
```

#### `POST /embed` — 単一テキスト埋め込み

**リクエスト:**
```json
{
    "text": "検索クエリまたはドキュメントテキスト",
    "is_query": false
}
```

**レスポンス:**
```json
{
    "embedding": [0.123, -0.456, ...],
    "dimension": 768
}
```

**プレフィックス規則:**
- `is_query=true` → `"クエリ: "` を付加
- `is_query=false` → `"文章: "` を付加

#### `POST /embed/batch` — バッチ埋め込み

**リクエスト:**
```json
{
    "texts": ["テキスト1", "テキスト2", "テキスト3"],
    "is_query": false
}
```

**レスポンス:**
```json
{
    "embeddings": [[0.123, ...], [0.456, ...], [0.789, ...]],
    "dimension": 768,
    "count": 3
}
```

---

## 8. LLM バックエンド仕様

### 8.1 対応サービス

| サービス | 設定値 | API Base (デフォルト) | 用途 |
|---------|-------|---------------------|------|
| LM Studio | `lmstudio` | `http://localhost:1234/v1` | ローカル LLM |
| OpenRouter | `openrouter` | `https://openrouter.ai/api/v1` | クラウド LLM（推奨） |
| OpenAI | `openai` | `https://api.openai.com/v1` | OpenAI 直接 |

### 8.2 設定（環境変数）

| 環境変数 | 説明 | デフォルト値 |
|---------|------|-----------|
| `LLM_SERVICE` | LLM サービス種別 | `lmstudio` |
| `LLM_API_BASE` | API エンドポイント URL | `http://localhost:1234/v1` |
| `LLM_API_KEY` | API キー | （空文字） |
| `LLM_MODEL` | 使用するモデル名 | `local-model` |

**API Base プレフィックス記法:**
`LLM_API_BASE` にサービス名を埋め込むことも可能:
```
LLM_API_BASE=openrouter+https://openrouter.ai/api/v1
```

### 8.3 LLM の利用箇所

| 機能 | メソッド | 説明 |
|------|---------|------|
| Vector Mode 回答生成 | `invoke_answer()` | 検索結果から回答を合成 |
| Adaptive Mode 回答生成 | `invoke_adaptive_answer()` | 包括コンテキストをフィルタリングし回答 |

---

## 9. 非機能要件

### 9.1 キャッシュ

3層キャッシュにより応答速度を最適化する。

| 層 | 対象 | サイズ | TTL | キー |
|----|------|-------|-----|------|
| L1 | 埋め込みベクトル | 1,000 | なし | text + is_query |
| L2 | 検索結果 | 200 | 300秒 | method + query + top_k + threshold |
| L3 | LLM レスポンス | 500 | 3,600秒 | messages + model + temperature + max_tokens |

### 9.2 エラー処理方針

| 状況 | 動作 |
|------|------|
| モード不正 | エラーメッセージを表示し Exit(1) |
| Neo4j 未接続 | エラーメッセージを表示し Exit(1) |
| 埋め込みサーバー未起動 | 警告表示（REPL は継続、検索は失敗） |
| 検索中の例外 | "Search failed: ..." を表示し REPL 継続 |
| LLM 呼び出し失敗（Vector Mode） | 簡易フォーマットにフォールバック |
| LLM 呼び出し失敗（Adaptive Mode） | エラーメッセージを表示 |

### 9.3 遅延インポート

パフォーマンス最適化のため、以下の重いライブラリは必要時のみインポートする:
- `sentence_transformers`
- `torch`
- `litellm`

### 9.4 拡張性

新しい検索モードを追加する場合のチェックリスト:
1. `execute_repl()` のモードバリデーションに追加
2. `GraphRetriever` にモード専用メソッドを追加
3. 結果データ形式を定義
4. `AnswerGenerator` / `LLMClient` の応答パスを定義
5. ドキュメント（本書・README）を更新
