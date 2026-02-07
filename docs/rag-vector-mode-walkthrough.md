# 通常RAGモード（vectorモード）クエリ処理フロー完全解説

> シニアエンジニアがジュニアエンジニアに語る形式で、
> ユーザーが「あるべき姿は？」と入力してから回答が表示されるまでの全処理を追いかける。

---

## 第1幕：入り口 — CLIのREPLループ

**ファイル: `src/neo4j_graph_rag/cli.py` → `src/neo4j_graph_rag/orchestration/usecase.py`**

まずユーザーがターミナルでREPLを起動する。

```bash
uv run python -m neo4j_graph_rag.cli repl
```

これで `execute_repl()` 関数が呼ばれる。デフォルトの引数はこうだ：

```python
def execute_repl(
    *,
    mode: str = "vector",   # ← これが「通常モード」
    verbose: bool = False,
    debug: bool = False,
    console: Console,
    ...
) -> None:
```

`mode="vector"` が通常モード。もう一つ `"adaptive"` というモードがあるけど、今日は vector に集中しよう。

### 起動時の初期化シーケンス

REPL が起動すると、まず3つの接続確認が走る：

1. **Neo4j への接続確認**

```python
conn = Neo4jConnection(settings.neo4j)
conn.verify_connectivity()
# → "Connected to: bolt://localhost:7687"
```

2. **Embedding済みオブジェクトの件数チェック**

```python
repo = GraphDBRepository(conn)
embed_count = repo.count_objects_with_embedding()
# 0件なら警告: "Warning: No embeddings found."
```

3. **Embeddingサーバーへの疎通確認**

```python
embed_client = EmbeddingClient()
embed_client.check_server_available()
# → "Embedding server: connected"
```

全て通ったら、検索に必要なオブジェクト群が組み立てられる：

```python
llm_client = LLMClient(settings.llm)
retriever = GraphRetriever(
    conn,
    enable_vector_search=True,  # vectorモードなのでTrue
    llm_client=llm_client,
)
answer_generator = AnswerGenerator(llm_client)
```

ここで `GraphRetriever.__init__()` の中身を見てみよう（`orchestration/retriever/retriever.py`）。`enable_vector_search=True` なので：

```python
from ...repository.embedding.client import EmbeddingClient

self._embedder = EmbeddingClient()  # シングルトン
self._vector_search = VectorSearchOperations(self._repo, self._tracer, self._embedder)
```

`EmbeddingClient` はシングルトンパターンだから、先ほど疎通確認で作ったインスタンスと同一のオブジェクトが返る。無駄なリソース消費はない。

### 入力の受付

準備が終わると、緑色のプロンプト `>` が表示される。ユーザーが入力する：

```
> あるべき姿は？
```

`execute_repl()` のメインループで、この入力を受け取る：

```python
while True:
    user_input = Prompt.ask("[bold green]>[/bold green]").strip()
```

入力が `/` で始まっていればコマンド（`/load`, `/embed`, `/status` など）として処理されるけど、「あるべき姿は？」は普通のテキスト。だから **検索クエリ** として扱われる。

mode が `"vector"` なので、このブランチに入る：

```python
if mode == "vector":
    results, search_path = retriever.vector_search(user_input)
```

---

## 第2幕：ベクトル検索の旅 — Retriever層

**ファイル: `src/neo4j_graph_rag/orchestration/retriever/vector.py`**

`GraphRetriever.vector_search()` は内部で `VectorSearchOperations.vector_search()` に委譲する。ここからが本番だ。

### ステップ1：キャッシュの確認

まず同じクエリが過去に実行されていないかチェックする。

```python
cache_key = hash_query_params({
    "method": "vector_search",
    "query": "あるべき姿は？",
    "top_k": 20,
    "threshold": 0.5,
})
cached_results = get_from_cache(cache_key)
```

キャッシュはLRU方式で、最大200件・TTL 5分。同じ質問を連打しても毎回Neo4jに問い合わせたりしない。
初回はキャッシュミスだから、次のステップへ進む。

### ステップ2：テキストを数値ベクトルに変換する

「あるべき姿は？」という日本語テキストを、コンピュータが比較できる **768次元の数値ベクトル** に変換する。

```python
query_embedding = self._embedder.embed("あるべき姿は？")
```

`embed()` は内部で `invoke(text, is_query=True)` を呼ぶ。

**ファイル: `src/neo4j_graph_rag/repository/embedding/client.py`**

```python
def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
    cache_key = self._hash_text(text, is_query)
    cached = self._get_from_cache(cache_key)
    if cached is not None:
        return cached  # Embeddingキャッシュヒット！

    embedding = self._backend.invoke(text, is_query=is_query)
    self._store_in_cache(cache_key, embedding)
    return embedding
```

ここにも **Embeddingレベルのキャッシュ** がある（最大1000件、LRU方式）。テキストと `is_query` フラグの組み合わせでMD5ハッシュをキーにしている。

初回はキャッシュミスなので、`HTTPEmbeddingBackend.invoke()` が呼ばれる：

```python
def invoke(self, text: str, *, is_query: bool = False) -> list[float]:
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            f"{self._server_url}/embed",           # http://127.0.0.1:8100/embed
            json={"text": text, "is_query": True},
        )
        response.raise_for_status()
        return response.json()["embedding"]
```

HTTPで `http://127.0.0.1:8100/embed` にPOSTリクエストが飛ぶ。

### ステップ3：Embeddingサーバー側の処理

**ファイル: `src/neo4j_graph_rag/embedding_server.py`**

FastAPIサーバーがリクエストを受け取る。ここが面白いところだ：

```python
@app.post("/embed", response_model=EmbedResponse)
async def embed(request: EmbedRequest):
    prefix = "クエリ: " if request.is_query else "文章: "
    embedding = _model.encode(
        f"{prefix}{request.text}",
        normalize_embeddings=True,
    )
    return EmbedResponse(embedding=embedding.tolist(), dimension=DIMENSION)
```

注目してほしいのは **プレフィックスの付加** だ。`is_query=True` なので：

```
"クエリ: あるべき姿は？"
```

このプレフィックスは `cl-nagoya/ruri-v3-310m` モデルの仕様。このモデルは「検索クエリ」と「ドキュメント」を区別して扱うことで、検索精度を高める設計になってる。データ取り込み時には `"文章: ..."` というプレフィックスで埋め込まれるから、クエリ側も対応するプレフィックスをつける必要がある。

`normalize_embeddings=True` は、ベクトルの長さを1に正規化する。これによりコサイン類似度の計算が内積の計算に簡略化される。

結果として **768個の浮動小数点数の配列** が返る。これが「あるべき姿は？」の意味的な数値表現だ。

---

### ステップ4：Neo4jでベクトル類似度検索

Embeddingが手に入ったら、いよいよNeo4jグラフデータベースに問い合わせる。

**ファイル: `src/neo4j_graph_rag/repository/graph_database/vectors.py`**

```python
def vector_search(self, query_embedding, top_k=5, similarity_threshold=0.0):
    query = """
    CALL db.index.vector.queryNodes('object_embedding', $top_k, $embedding)
    YIELD node, score
    WHERE score >= $threshold
    RETURN node, score
    ORDER BY score DESC
    """
    return self._conn.execute_query(query, {
        "embedding": query_embedding,
        "top_k": top_k,                # 20
        "threshold": similarity_threshold,  # 0.5
    })
```

このCypherクエリを分解しよう：

1. **`db.index.vector.queryNodes('object_embedding', ...)`**
   - `'object_embedding'` はNeo4jに作成済みのベクトルインデックスの名前
   - このインデックスは **HNSW（Hierarchical Navigable Small World）** アルゴリズムで構築されてる
   - 全ノードと総当たり比較するんじゃなくて、グラフ構造を使って効率的に近傍を探索する

2. **`$top_k = 20`**: 最大20件を取得

3. **`WHERE score >= $threshold`**: 類似度スコアが0.5未満の結果は捨てる。「全然関係ない」ノードがノイズとして返されるのを防ぐ

4. **`ORDER BY score DESC`**: スコアが高い順にソート

Neo4jの中には、事前にインジェストされた **Object ノード** が格納されてる。Objectっていうのはプレゼンテーションスライドの中の「テキストボックス」「図形」「矢印」「アイコン」といった視覚要素のこと。それぞれが `embedding` プロパティ（768次元ベクトル）を持っていて、`/embed` コマンドで事前計算されてる。

たとえば、こんな結果が返ってくる：

```
record[0]: { node: {id: "obj_001", text: "あるべき姿の定義", role: "目標定義", ...}, score: 0.87 }
record[1]: { node: {id: "obj_002", text: "将来のビジョンと目標設定", ...},              score: 0.82 }
record[2]: { node: {id: "obj_003", text: "現状課題の整理", role: "問題提起", ...},       score: 0.61 }
```

`score: 0.87` は「意味的にかなり近い」、`score: 0.61` は「やや関連あり」くらいのイメージだ。

---

### ステップ5：検索パスの記録

結果が返ってきたら、`PathTracer` が各ノードを記録する。

**ファイル: `src/neo4j_graph_rag/orchestration/path_tracer.py`**

```python
self._tracer.start_trace(f"Vector Search: 'あるべき姿は？' (top_k=20, threshold=0.5)")

for record in results:
    node = record.get("node", {})
    score = record.get("score", 0.0)
    node_id = node.get("id", "")
    if node_id:
        self._tracer.add_node(
            node_id=node_id,
            node_label="Object",
            node_text=f"{node.get('text', '')} (score: {score:.3f})",
            depth=0,
        )
```

`PathTracer` は `SearchPath` データクラスに `TraversalStep` を蓄積していく。`depth=0` は「最初の検索で直接見つけた」という意味だ。adaptiveモードだとグラフを辿って `depth=1, 2...` と深くなるけど、vectorモードでは全て `depth=0`。

最後に `end_trace()` で経過時間と結果件数を記録して `SearchPath` を返す：

```python
return results, self._tracer.end_trace(len(results))
```

また、この結果はキャッシュにも保存される。次に同じ質問が来たら、Neo4jに問い合わせずに即座に返せる。

---

## 第3幕：回答の生成 — AnswerGenerator

**ファイル: `src/neo4j_graph_rag/orchestration/answer_generator.py`**

`execute_repl()` に制御が戻る。vectorモードでは adaptive の特別処理には入らず、素直に `AnswerGenerator.generate()` が呼ばれる：

```python
answer = answer_generator.generate(
    "あるべき姿は？",   # 元のクエリ
    results,            # ベクトル検索結果
    search_path,        # 検索パス
)
```

### LLMを使うか、使わないか

`generate()` の中身を見よう：

```python
def generate(self, question, results, search_path):
    if not results:
        return "検索結果が見つかりませんでした。"

    if self._llm is not None:
        return self._generate_with_llm(question, results, search_path)
    else:
        return self._generate_simple(question, results, search_path)
```

ここで重要なのは、`AnswerGenerator` は `LLMClient` を受け取っているということ。`self._llm is not None` なので、**`_generate_with_llm()` が呼ばれる**。

```python
def _generate_with_llm(self, question, results, search_path):
    try:
        return self._llm.invoke_answer(
            question=question,
            query_results=results,
            search_path=search_path.format_path(),
        )
    except Exception as e:
        # LLMエラー時はシンプル生成にフォールバック
        console.print(f"[yellow]LLM error: {e}[/yellow]")
        return self._generate_simple(question, results, search_path)
```

LLMが利用可能なら自然言語で回答を生成し、LLM接続に失敗した場合は `_generate_simple()` にフォールバックする。

### フォールバック先：_generate_simple() の動き

LLM不使用時（またはLLMエラー時）の処理も知っておこう。vector検索結果には `"node"` と `"score"` フィールドがあるから、ベクトル検索結果として認識される：

```python
if results and "node" in results[0] and "score" in results[0]:
    lines.append(f"{len(results)}件の類似オブジェクトが見つかりました:")
    lines.append("")

    for i, record in enumerate(results, 1):
        node = record.get("node", {})
        score = record.get("score", 0.0)
        node_text = node.get("text", node.get("id", "不明"))
        node_id = node.get("id", "")
        role = node.get("role", "")

        line = f"{i}. {node_text}"
        if node_id:
            line += f" ({node_id})"
        line += f" [類似度: {score:.2f}]"
        if role:
            line += f" - {role}"
        lines.append(line)
```

フォールバック時の出力例：

```
3件の類似オブジェクトが見つかりました:

1. あるべき姿の定義 (obj_001) [類似度: 0.87] - 目標定義
2. 将来のビジョンと目標設定 (obj_002) [類似度: 0.82]
3. 現状課題の整理 (obj_003) [類似度: 0.61] - 問題提起
```

---

## 第4幕：レスポンスの整形と表示

`generate()` から回答テキストが返ってきたら、最終的な表示用に整形する：

```python
response = answer_generator.format_response(
    answer,
    search_path,
    show_path=True,     # 検索パスを表示
    show_query=False,   # Cypherクエリは非表示
)
console.print()
console.print(response)
console.print()
```

### format_response() の構造

```python
def format_response(self, answer, search_path, show_path=True, show_query=False):
    lines = [answer]

    if show_path and search_path.steps:
        lines.append("")
        lines.append("[検索経路]")
        lines.append(search_path.format_path())

    if show_query and search_path.cypher_query:
        lines.append("")
        lines.append(f"[実行クエリ] {search_path.cypher_query[:200]}...")

    if search_path.execution_time_ms > 0:
        lines.append("")
        lines.append(f"(検索時間: {search_path.execution_time_ms:.1f}ms, 結果: {search_path.result_count}件)")

    return "\n".join(lines)
```

### 最終出力の全体像

ユーザーが目にするのはこんな画面だ：

```
> あるべき姿は？
Searching...

（LLM生成の自然言語回答、またはフォールバック時のリスト形式）

[検索経路]
obj_001 (あるべき姿の定義 (score: 0.870))
  <- obj_002 (将来のビジョンと目標設定 (score: 0.820))
  <- obj_003 (現状課題の整理 (score: 0.610))

(検索時間: 145.3ms, 結果: 3件)

>
```

Rich ライブラリで色付け・整形されてコンソールに表示される。そしてまた `>` プロンプトに戻って、次の質問を待つ。

---

## 全体のデータフロー図

```
ユーザー入力: "あるべき姿は？"
    │
    ▼
┌──────────────────────────────────────────────────────────┐
│  execute_repl()                                          │
│  src/neo4j_graph_rag/orchestration/usecase.py:133        │
│  mode="vector"                                           │
│                                                          │
│  → retriever.vector_search("あるべき姿は？") を呼ぶ       │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────┐
│  VectorSearchOperations.vector_search()                  │
│  orchestration/retriever/vector.py:37                    │
│                                                          │
│  ① クエリキャッシュ確認（LRU, 200件, TTL 5分）            │
│     → ミス                                               │
│                                                          │
│  ② EmbeddingClient.embed("あるべき姿は？")               │
│     ├─ Embeddingキャッシュ確認（LRU, 1000件）             │
│     │   → ミス                                           │
│     ├─ HTTPEmbeddingBackend.invoke()                     │
│     │   → POST http://127.0.0.1:8100/embed              │
│     │   → json: {"text": "あるべき姿は？", "is_query": true} │
│     │                                                    │
│     │   ┌──────────────────────────────────────────┐     │
│     │   │  Embedding Server (FastAPI)              │     │
│     │   │  embedding_server.py:150                 │     │
│     │   │                                          │     │
│     │   │  prefix = "クエリ: "                      │     │
│     │   │  入力: "クエリ: あるべき姿は？"            │     │
│     │   │  モデル: cl-nagoya/ruri-v3-310m           │     │
│     │   │  出力: [0.023, -0.187, ..., 0.042]       │     │
│     │   │        （768次元, L2正規化済み）            │     │
│     │   └──────────────────────────────────────────┘     │
│     │                                                    │
│     └─ Embeddingキャッシュに保存                          │
│        → 768次元ベクトル取得完了                           │
│                                                          │
│  ③ GraphDBRepository.vector_search()                     │
│     → Neo4jへCypherクエリ実行                             │
│                                                          │
│     CALL db.index.vector.queryNodes(                     │
│       'object_embedding', 20, $embedding                 │
│     )                                                    │
│     YIELD node, score                                    │
│     WHERE score >= 0.5                                   │
│     ORDER BY score DESC                                  │
│                                                          │
│     → HNSWインデックスでコサイン類似度検索                 │
│     → [{node: {...}, score: 0.87}, ...] を取得           │
│                                                          │
│  ④ クエリキャッシュに結果を保存                            │
│                                                          │
│  ⑤ PathTracer で各ノードを記録（depth=0）                 │
│     → (results, SearchPath) を返す                       │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────┐
│  AnswerGenerator.generate()                              │
│  orchestration/answer_generator.py:19                    │
│                                                          │
│  LLMClient が存在する？                                   │
│  ├─ Yes → _generate_with_llm()                           │
│  │        → llm_client.invoke_answer() でLLM回答生成     │
│  │        → エラー時は _generate_simple() にフォールバック │
│  └─ No  → _generate_simple()                             │
│           → 類似度スコア付きリストを整形                    │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────┐
│  AnswerGenerator.format_response()                       │
│  orchestration/answer_generator.py:172                   │
│                                                          │
│  → 回答本体                                              │
│  → [検索経路] （PathTracer の記録から）                    │
│  → (検索時間: Xms, 結果: Y件)                             │
│                                                          │
│  → Rich でコンソール表示                                  │
└──────────────────────────────────────────────────────────┘
```

---

## キャッシュの多層構造

このシステムには3段階のキャッシュがあることに気づいただろうか：

| 層 | 場所 | サイズ | TTL | 何をキャッシュ？ |
|:---|:-----|:-------|:----|:-----------------|
| **L1** | EmbeddingClient | 1,000件 | なし（LRU） | テキスト→embeddingベクトル |
| **L2** | GraphRetriever | 200件 | 5分 | クエリ→Neo4j検索結果 |
| **L3** | LLMClient | 500件 | 1時間 | プロンプト→LLM応答 |

同じ質問が来たとき：
- **2回目**: L2ヒット → Embedding生成もNeo4j問い合わせもスキップ
- **L2のTTL切れ後**: L1ヒット → Embedding生成はスキップ、Neo4jだけ再実行
- **全キャッシュミス**: フルパイプライン実行

---

## vectorモード vs adaptiveモード（比較）

| 観点 | vector（通常） | adaptive |
|:-----|:--------------|:---------|
| **検索戦略** | ベクトル類似度のみ | ベクトル → 全関係展開 → LLMフィルタ |
| **LLMの役割** | 回答整形（オプション） | コンテキストフィルタ＋回答生成（必須） |
| **グラフ走査** | なし（直接類似マッチのみ） | DEPENDS_ON, MEMBER_OF, 兄弟, スライド |
| **回答の形** | オブジェクトリスト or LLM文章 | 常にLLM生成の自然言語 |
| **速度** | 高速（〜150ms） | 遅め（500ms〜） |
| **デフォルト** | **Yes** | No（`--mode adaptive` で指定） |

---

## 登場するファイル一覧

| ファイル | 役割 |
|:---------|:-----|
| `src/neo4j_graph_rag/cli.py` | CLIコマンド定義、REPL起動 |
| `src/neo4j_graph_rag/orchestration/usecase.py` | ユースケース層（execute_repl等） |
| `src/neo4j_graph_rag/orchestration/retriever/retriever.py` | GraphRetriever本体 |
| `src/neo4j_graph_rag/orchestration/retriever/vector.py` | ベクトル検索操作 |
| `src/neo4j_graph_rag/orchestration/answer_generator.py` | 回答生成（LLM/シンプル） |
| `src/neo4j_graph_rag/orchestration/path_tracer.py` | 検索パス記録 |
| `src/neo4j_graph_rag/repository/embedding/client.py` | Embeddingクライアント（キャッシュ付き） |
| `src/neo4j_graph_rag/embedding_server.py` | FastAPI Embeddingサーバー |
| `src/neo4j_graph_rag/repository/graph_database/vectors.py` | Neo4jベクトル検索クエリ |
| `src/neo4j_graph_rag/repository/graph_database/repository.py` | GraphDBリポジトリ（CRUD） |
| `src/neo4j_graph_rag/config.py` | 設定管理（Neo4j/LLM/Embedding） |
