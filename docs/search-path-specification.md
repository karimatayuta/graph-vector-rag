# 探索経路（SearchPath）仕様書

## 概要

`SearchPath`は、グラフ検索における探索経路を記録・追跡するための仕組みです。検索プロセスの透明性を高め、デバッグや結果の解釈を容易にすることを目的としています。

## データ構造

### SearchPath

検索経路の全体を表すデータクラスです。

```python
@dataclass
class SearchPath:
    steps: list[TraversalStep]  # 探索ステップのリスト
    cypher_query: str           # 実行されたCypherクエリ
    execution_time_ms: float    # 実行時間（ミリ秒）
    result_count: int           # 結果件数
```

### TraversalStep

グラフ走査における1ステップを表すデータクラスです。

| フィールド | 型 | 説明 |
|-----------|------|------|
| `node_id` | `str` | ノードの一意ID |
| `node_label` | `str` | ノードの種類（例: `'Object'`, `'Group'`） |
| `node_text` | `Optional[str]` | ノードのテキスト内容 |
| `edge_label` | `Optional[str]` | リレーションシップの種類（例: `'DEPENDS_ON'`） |
| `edge_properties` | `dict[str, Any]` | リレーションシップのプロパティ |
| `depth` | `int` | 探索の深さ（0=起点、1=直接依存、2+=間接依存） |

### 深さ（depth）の意味

| 深さ | 説明 |
|------|------|
| `0` | ターゲットノード（検索の起点） |
| `1` | 直接的な依存関係（1ホップ） |
| `2` | 2ホップ先の依存関係 |
| `3+` | 3ホップ以上の依存関係 |

## 検索モードによる違い

### vector_search（ベクトルモード）

ベクトル類似度検索のみを実行するモードです。

**特徴:**
- 類似度スコア付きでノードを記録
- 深さは常に0（ターゲットノードのみ）
- リレーションシップは辿らない

**記録されるステップ例:**
```
Step 1: slide-123 (Object) - "タイトル" (score: 0.95)
Step 2: slide-456 (Object) - "目次" (score: 0.87)
Step 3: slide-789 (Object) - "詳細" (score: 0.82)
```

### adaptive_search（アダプティブモード）

ベクトル検索とグラフ構造の展開を組み合わせたモードです。

**特徴:**
- ベクトル検索結果＋包括的グラフ展開の完全な探索経路を記録
- **双方向のDEPENDS_ONリレーション**を記録
- 依存関係の方向性を区別

**記録されるステップ例:**
```
Step 1: slide-123 (Object) - "タイトル"
Step 2: slide-456 (Object) - "目次"
        ← DEPENDS_ON(direction=outbound, type=references)
Step 3: slide-789 (Object) - "詳細"
        ← DEPENDS_ON(direction=inbound, type=uses)
```

## 依存関係の探索方法

### comprehensive_expand

包括的グラフ展開では、起点ノードから双方向の依存関係を探索します。

### 探索の流れ

1. **起点ノード（depth=0）**: ベクトル検索で見つかった類似ノード
2. **送出依存（outbound）**: 起点が依存しているターゲットノード
3. **受入依存（inbound）**: 起点に依存しているソースノード

### 依存関係のグラフ表現

```
        ┌─────┐
        │  A  │  (受入依存: AがBに依存)
        └──┬──┘
           │ DEPENDS_ON
           ↓
        ┌─────┐
        │  B  │  (起点: ベクトル検索で見つかったノード)
        └──┬──┘
           │ DEPENDS_ON
           ↓
        ┌─────┐
        │  C  │  (送出依存: BがCに依存)
        └─────┘
```

### Cypherクエリの例

```cypher
MATCH (obj:Object)
WHERE obj.id IN $object_ids

// 送出依存: obj -> target
OPTIONAL MATCH (obj)-[r_out:DEPENDS_ON]->(out_target:Object)

// 受入依存: source -> obj
OPTIONAL MATCH (in_source:Object)-[r_in:DEPENDS_ON]->(obj)

RETURN obj.id AS object_id,
       collect(DISTINCT {
           direction: 'outbound',
           type: r_out.type,
           target_id: out_target.id,
           target_text: out_target.text
       }) AS outbound_deps,
       collect(DISTINCT {
           direction: 'inbound',
           type: r_in.type,
           source_id: in_source.id,
           source_text: in_source.text
       }) AS inbound_deps
```

## PathTracerの使用方法

### 基本的な流れ

```python
from ..orchestration.path_tracer import PathTracer, TraversalStep

tracer = PathTracer()

# 1. 探索の開始
tracer.start_trace("MATCH (n:Object) RETURN n")

# 2. ノードを追加
tracer.add_node(
    node_id="slide-123",
    node_label="Object",
    node_text="タイトル",
    depth=0
)

# 3. リレーションシップを追加
tracer.add_relationship(
    from_id="slide-123",
    to_id="slide-456",
    rel_type="DEPENDS_ON",
    rel_properties={"direction": "outbound", "type": "references"},
    depth=1
)

# 4. 探索の完了
search_path = tracer.end_trace(result_count=5)
```

### 結果のフォーマット

`SearchPath.format_path()` メソッドで整形された文字列を取得できます。

```python
formatted_path = search_path.format_path()
# 出力例:
# slide-123 (タイトル)
#   <- DEPENDS_ON(references) <- slide-456 (目次)
#     <- DEPENDS_ON(uses, hops=2) <- slide-789 (詳細)
```

## 関連ファイル

- `src/neo4j_graph_rag/orchestration/path_tracer.py` - PathTracerとSearchPathの実装
- `src/neo4j_graph_rag/orchestration/retriever/` - 各検索操作でのPathTracer使用
- `src/neo4j_graph_rag/orchestration/usecase.py` - デバッグ出力でのSearchPath表示

## 更新履歴

- 2025-02-07: 初版作成
