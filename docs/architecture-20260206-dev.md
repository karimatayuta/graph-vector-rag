# Neo4j Graph RAG モード詳細設計 (2026-02-06)

## 1. 対象範囲

本ドキュメントは、現行CLI実装における検索モード `vector` / `adaptive` の実行設計を定義する。
対象コードは主に以下。

- `src/neo4j_graph_rag/cli.py`
- `src/neo4j_graph_rag/orchestration/usecase.py`
- `src/neo4j_graph_rag/orchestration/retriever.py`
- `src/neo4j_graph_rag/orchestration/answer_generator.py`
- `src/neo4j_graph_rag/repository/llm/client.py`
- `src/neo4j_graph_rag/repository/graph_database/client.py`

## 2. モード一覧

| Mode | CLI | LLM要件 | 中核メソッド |
|------|-----|---------|--------------|
| `vector` | `--mode vector` | 必須（常時利用） | `GraphRetriever.vector_search()` |
| `adaptive` | `--mode adaptive` | 必須（常時利用） | `GraphRetriever.adaptive_search()` |

## 3. 共通初期化フロー

`execute_repl()` で共通して以下を実施する。

1. `mode` 妥当性検証（`vector` / `adaptive` 以外は終了）
2. Neo4j接続確認 (`Neo4jConnection.verify_connectivity()`)
3. 埋め込み存在数確認 (`GraphDBRepository.count_objects_with_embedding()`)
4. 埋め込みサーバー接続確認 (`EmbeddingClient.check_server_available()`)
5. `LLMClient` / `GraphRetriever` / `AnswerGenerator` / `GraphLoader` を生成

注記: 両モードともベクトル検索前提のため、埋め込みサーバーが必要。

## 4. Vector Mode 詳細

### 4.1 実行条件

- モード: `vector`
- LLM: 必須（常時利用）
- 必須依存:
  - Embedding server (HTTP)
  - Neo4j vector index `object_embedding`

### 4.2 検索シーケンス

1. ユーザー入力を受け取り `GraphRetriever.vector_search(query_text)` を呼ぶ。
2. `vector_search()` 内で以下を実施:
   - ベクトル検索有効状態を検証
   - クエリキャッシュ参照（キー: query/top_k/threshold）
   - キャッシュミス時、`EmbeddingClient.embed(query_text)` でクエリ埋め込み生成
   - `GraphDBRepository.vector_search()` で Neo4j に問い合わせ
3. Neo4j側は `db.index.vector.queryNodes('object_embedding', $top_k, $embedding)` を実行し、`score >= threshold` を返す。
4. `PathTracer` に結果ノードとスコアを積む。
5. 回答生成:
   - `LLMClient.invoke_answer()` を実行
   - 失敗時は `AnswerGenerator._generate_simple()` へフォールバック
6. `AnswerGenerator.format_response()` で検索経路・検索時間付きで表示。

### 4.3 既定パラメータ

- `top_k=20`
- `similarity_threshold=0.5`

### 4.4 出力データ契約

`results` は以下形式の配列:

```python
[
  {
    "node": { ... Object properties ... },
    "score": 0.0
  }
]
```

## 5. Adaptive Mode 詳細

### 5.1 実行条件

- モード: `adaptive`
- LLM: 必須

### 5.2 検索シーケンス

`GraphRetriever.adaptive_search(query_text, vector_top_k=5)` は以下を実施する。

1. ベクトル検索（Step 1）
   - `vector_search(top_k=5)` を実行
2. オブジェクトID抽出（Step 2）
   - `vector_results[*].node.id` を収集
3. 包括展開（Step 3）
   - `comprehensive_expand(object_ids)` を実行
   - 取得対象:
     - outbound `DEPENDS_ON`
     - inbound `DEPENDS_ON`
     - `MEMBER_OF` グループ
     - 同グループ sibling（既定最大10）
     - `ON_SLIDE` 文脈
4. 結果統合（Step 4）
   - 単一dictに `vector_results` と `comprehensive_context` を格納
5. 回答生成
   - `LLMClient.invoke_adaptive_answer(question, vector_results, comprehensive_context)`
6. 返却表示
   - `AnswerGenerator.format_response()` で経路・時間を表示

### 5.3 既定パラメータ

- `vector_top_k=5`
- `comprehensive_expand(max_results=None, max_siblings=10)`

### 5.4 出力データ契約

`adaptive_search()` の `results` は「combined 1件」を格納する配列:

```python
[
  {
    "query": "...",
    "vector_results": [...],
    "comprehensive_context": [...],
    "mode": "adaptive"
  }
]
```

## 6. エラー処理方針

- `mode` 不正: 即時終了
- Neo4j未接続: 即時終了
- 埋め込みサーバー未起動: エラーメッセージを表示して検索不可
- 検索中例外: `Search failed: ...` を表示しREPL継続
- LLM呼び出し失敗（vector）:
  - `AnswerGenerator` が簡易回答へフォールバック

## 7. キャッシュ設計

- `GraphRetriever` クエリキャッシュ:
  - size: 200
  - ttl: 300秒
- `EmbeddingClient` キャッシュ:
  - size: 1000
- `LLMClient` レスポンスキャッシュ:
  - size: 500
  - ttl: 3600秒

## 8. モード拡張時の実装ポイント

新モード追加時は少なくとも以下を揃える。

1. `execute_repl()` の `mode` バリデーションと分岐を追加
2. `GraphRetriever` にモード専用メソッドを追加
3. 結果データ契約（`results` 形式）を明確化
4. `AnswerGenerator` / `LLMClient` の応答パスを定義
5. `README.md` と本ドキュメントを同時更新
