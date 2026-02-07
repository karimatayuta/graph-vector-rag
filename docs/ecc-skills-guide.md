# ECC Skills 徹底解説マニュアル

## 1. ECCスキルとは？

ECC（Everything Claude Code）スキルは、Claude Codeセッションでの開発品質と生産性を向上させるためのベストプラクティス集です。元々はNode.jsプロジェクト向けに開発されましたが、本プロジェクトではPython向けにアダプテーションされています。

### 1.1 インストール済みスキル一覧

| スキル名 | 説明 | 主な用途 |
|---------|------|----------|
| `ecc-python-patterns` | Pythonicなコードを書くためのパターン集 | コードレビュー、リファクタリング |
| `ecc-python-testing` | pytestによるテスト戦略 | TDD、テスト設計、カバレッジ向上 |
| `ecc-verification-loop` | PR前の包括的検証フロー | 品質チェック、CI/CD前確認 |
| `ecc-security-review` | セキュリティベストプラクティス | セキュリティ監査、脆弱性チェック |
| `ecc-eval-harness` | Eval-Driven Development (EDD) | 機能評価、回帰テスト |
| `ecc-iterative-retrieval` | サブエージェントのコンテキスト問題解決 | 効率的な情報検索 |
| `ecc-continuous-learning-v2` | インストinctベースの学習システム | パターンの学習と蓄積 |
| `ecc-strategic-compact` | 戦略的コンテキストコンパクション | 長いセッションの管理 |

### 1.2 Pythonプロジェクト向けのアダプテーション

ECCスキルは以下の点でPython向けに調整されています：

- **パッケージマネージャー**: `npm/pnpm/yarn` → `uv`
- **検証コマンド**: Python標準ツール（pytest、ruff、mypy等）に最適化
- **セキュリティツール**: Pythonエコシステムのツール（pip_audit、bandit等）を使用

### 1.3 スキルの使い方（基本）

スキルはClaude Codeのセッション内で自動的に呼び出されますが、以下のように明示的に呼び出すこともできます：

```bash
# Claude CodeのCLIでスキルを呼び出す例
/Skill ecc-python-testing    # テスト戦略に関するアドバイスを取得
/Skill ecc-verification-loop # 検証チェックリストを表示
```

---

## 2. スキル詳細解説

### 2.1 ecc-python-patterns

**概要**: Pythonicなコードを書くためのパターン集です。可読性が高く、保守性の良いコードを書くためのベストプラクティスを提供します。

#### 主なパターン一覧

| パターン | 説明 | 使用例 |
|---------|------|--------|
| **EAFP** | 「許しを請うのが簡単」 | 例外処理で条件チェックを代替 |
| **Context Manager** | `with`文でリソース管理 | ファイル、DB接続 |
| **List Comprehension** | リスト内包表記 | データ変換 |
| **Generator** | 遅延評価 | 大量データ処理 |
| **Dataclass** | データコンテナ | モデル定義 |
| **Type Hints** | 型アノテーション | 関数シグネチャ |

#### neo4j-graph-ragでの実例

**Pydanticモデルの定義**（良い例）:

```python
# ファイル: src/neo4j_graph_rag/models/edges.py

from pydantic import BaseModel, Field
from typing import Optional

class DependsOnEdge(BaseEdge):
    """Object -> Object: 意味的な依存関係（下流 -> 上流）."""

    label: str = Field(
        default="DEPENDS_ON", frozen=True
    )
    via: Optional[str] = Field(
        None, description="Connector object ID, or 'direct' for direct contact"
    )
    relation_type: Optional[RelationType | str] = Field(
        None, alias="type", description="Type of dependency relation"
    )
```

**ポイント**:
- `Field`を使用してデフォルト値と説明を1行で記述
- 型ヒントで`Optional`を明示
- `str | None`（Python 3.10+）のユニオン型を使用

#### 使用タイミング

- 新しいクラスや関数を書くとき
- コードレビューで改善点を探すとき
- リファクタリングを行うとき

---

### 2.2 ecc-python-testing

**概要**: pytestによるテスト戦略です。Test-Driven Development（TDD）のサイクルと、実践的なpytestパターンを提供します。

#### TDDサイクル（Red-Green-Refactor）

```mermaid
graph LR
    A[RED<br/>失敗するテストを書く] --> B[GREEN<br/>最小限のコードでテストを通す]
    B --> C[REFACTOR<br/>コードを整理する]
    C --> A
```

| フェーズ | 説明 | タイミング |
|---------|------|----------|
| **RED** | まだ実装していない機能のテストを書き、失敗させる | 実装開始前 |
| **GREEN** | 最小限のコードでテストを通す | 実装中 |
| **REFACTOR** | コードを整理し、品質を向上させる | テスト通過後 |

#### pytest主要パターン

| パターン | 説明 | コード例 |
|---------|------|----------|
| **fixture** | テスト用の共有データを提供 | `@pytest.fixture` |
| **parametrize** | 複数の入力でテストを実行 | `@pytest.mark.parametrize` |
| **raises** | 例外発生をテスト | `with pytest.raises(ValueError)` |
| **mock** | 外部依存を置き換え | `@patch("module.function")` |
| **tmp_path** | 一時ファイル/ディレクトリ | `def test_xxx(tmp_path):` |

#### neo4j-graph-ragのテスト構造例

**フィクスチャの定義**（`tests/conftest.py`）:

```python
@pytest.fixture
def sample_data_path() -> Path:
    """サンプルデータファイルのパスを返す."""
    return Path(__file__).parent.parent / ".plan" / "sample.md"

@pytest.fixture
def sample_xml_content() -> str:
    """テスト用のサンプル XML コンテンツを返す."""
    return """
<slide>
  <slide_id>s01</slide_id>
  <title>Test Slide</title>
</slide>
"""
```

**モデルテストの例**（`tests/test_models.py`）:

```python
class TestSlideModel:
    """Slide モデルのテスト."""

    def test_最小スライドを作成できる(self):
        """最小限のフィールドでスライドを作成できることを確認する."""
        slide = Slide(id="s01")
        assert slide.id == "s01"
        assert slide.title is None

    def test_完全スライドを作成できる(self):
        """すべてのフィールドでスライドを作成できることを確認する."""
        slide = Slide(
            id="s01",
            title="Test Slide",
            page_number=1,
            slide_type="フロー",
        )
        assert slide.title == "Test Slide"
```

#### カバレッジ要件

| 項目 | 目標値 | 説明 |
|------|--------|------|
| **全体カバレッジ** | 80%+ | プロジェクト全体 |
| **クリティカルパス** | 100% | 重要なロジック |
| **測定コマンド** | `pytest --cov` | カバレッジレポート生成 |

---

### 2.3 ecc-verification-loop

**概要**: PR作成前の包括的検証フローです。6つのフェーズでコードの品質を体系的に確認します。

#### 6つの検証フェーズ

```mermaid
graph TB
    A[Phase 1: Build/Syntax] --> B[Phase 2: Type Check]
    B --> C[Phase 3: Lint Check]
    C --> D[Phase 4: Test Suite]
    D --> E[Phase 5: Security Scan]
    E --> F[Phase 6: Diff Review]
```

| フェーズ | 目的 | 実行コマンド | 失敗時の対処 |
|---------|------|-------------|-------------|
| **1. Build/Syntax** | Python構文チェック | `uv run python -m compileall src tests` | 即座に修正 |
| **2. Type Check** | 型エラー検出 | `uv run mypy src` または `uv run pyright .` | 重要なエラーを修正 |
| **3. Lint Check** | コードスタイル検査 | `uv run ruff check src tests` | 提案に従って修正 |
| **4. Test Suite** | テスト実行 | `uv run pytest --cov` | 失敗テストを修正 |
| **5. Security Scan** | 脆弱性スキャン | `uv run python -m pip_audit` | 脆弱性を更新 |
| **6. Diff Review** | 変更内容レビュー | `git diff --stat` | 意図しない変更を確認 |

#### 実行コマンド（本プロジェクト向け）

```bash
# Phase 1: Build/Syntax
uv run python -m compileall src tests 2>&1 | tail -20

# Phase 2: Type Check（mypyを使用する場合）
uv run mypy src 2>&1 | head -30

# Phase 3: Lint Check
uv run ruff check src tests 2>&1 | head -30

# Phase 4: Test Suite with Coverage
uv run pytest --cov=src/neo4j_graph_rag --cov-report=term-missing 2>&1 | tail -50

# Phase 5: Security Scan
uv run python -m pip_audit

# Phase 6: Diff Review
git diff --stat
git diff --name-only
```

#### レポート形式

検証完了後、以下のようなレポートを作成します：

```
VERIFICATION REPORT
==================

Build/Syntax: [PASS/FAIL]
Types:        [PASS/FAIL] (X errors)
Lint:         [PASS/FAIL] (X issues)
Tests:        [PASS/FAIL] (X/Y passed, Z% coverage)
Security:     [PASS/FAIL] (X issues)
Diff:         [X files changed]

Overall:      [READY/NOT READY] for PR

Issues to Fix:
1. ...
2. ...
```

---

### 2.4 ecc-security-review

**概要**: セキュリティベストプラクティスのチェックリストです。OWASP Top 10をベースに、Pythonプロジェクト向けのガイダンスを提供します。

#### セキュリティチェックリスト

| # | 項目 | ✅ 良い例 | ❌ 悪い例 |
|---|------|----------|----------|
| **1** | **シークレット管理** | `os.getenv("API_KEY")` | `API_KEY = "sk-xxxx"` |
| **2** | **入力検証** | Pydanticスキーマ | 生のユーザー入力 |
| **3** | **SQLインジェクション** | パラメータ化クエリ | 文字列結合 |
| **4** | **認証・認可** | httpOnlyクッキー | localStorage |
| **5** | **XSS対策** | DOMPurify | 未エスケープHTML |
| **6** | **CSRF対策** | CSRFトークン | トークンなし |
| **7** | **レート制限** | エンドポイント制限 | 制限なし |
| **8** | **エラーメッセージ** | 一般的なメッセージ | スタックトレース露出 |

#### Python固有のツール

| ツール | 用途 | 実行コマンド |
|--------|------|-------------|
| **pip_audit** | 依存関係の脆弱性スキャン | `uv run python -m pip_audit` |
| **bandit** | Pythonコードのセキュリティスキャン | `uv run bandit -r src` |
| **safety** | 依存関係のセキュリティチェック | `uv run safety check` |

#### 実践的な例

**✅ シークレット管理の良い例**:

```python
import os

api_key = os.getenv("NEO4J_API_KEY")
db_url = os.getenv("NEO4J_URI", "bolt://localhost:7687")

if not api_key:
    raise RuntimeError("NEO4J_API_KEY not configured")
```

**❌ 悪い例（ハードコードされたシークレット）**:

```python
# 絶対にやってはいけない
API_KEY = "sk-proj-xxxxx"  # Git履歴に残る！
DB_PASSWORD = "password123"
```

**✅ 入力検証の良い例（Pydantic）**:

```python
from pydantic import BaseModel, Field, EmailStr

class UserInput(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=0, le=150)
```

---

### 2.5 ecc-eval-harness

**概要**: Eval-Driven Development（EDD）を実践するための評価フレームワークです。「evals」はAI開発における「ユニットテスト」のようなものです。

#### Eval-Driven Development (EDD) の哲学

| 原則 | 説明 |
|------|------|
| **評価を先に定義** | 実装前に成功基準を決める |
| **継続的に評価** | 開発中に頻繁にevalsを実行 |
| **回帰を追跡** | 変更による破壊的変更を検出 |
| **信頼性測定** | pass@kメトリクスで安定性を測る |

#### Evalタイプ

| タイプ | 説明 | 例 |
|--------|------|---|
| **Capability Eval** | Claudeが新しいことをできるか評価 | 「ユーザーを作成できる」 |
| **Regression Eval** | 既存機能が壊れていないか評価 | 「既存のログインが動作する」 |

#### pass@k メトリクス

「k回の試行で少なくとも1回成功する確率」:

| メトリクス | 説明 | 目標値 |
|-----------|------|--------|
| **pass@1** | 1回目で成功する確率 | できるだけ高い |
| **pass@3** | 3回以内に成功する確率 | 90%以上 |
| **pass^3** | 3回連続で成功する確率 | 100%（クリティカル） |

#### 評価ワークフロー

```mermaid
graph LR
    A[1. Define<br/>Eval定義] --> B[2. Implement<br/>実装]
    B --> C[3. Evaluate<br/>評価実行]
    C --> D[4. Report<br/>レポート作成]
    D --> A
```

---

### 2.6 ecc-iterative-retrieval

**概要**: サブエージェントのコンテキスト問題を解決するための4フェーズループです。サブエージェントが必要な情報を効率的に取得できるようにします。

#### 問題: サブエージェントのコンテキスト不足

サブエージェントは起動時に以下を知りません：
- どのファイルに関連コードがあるか
- コードベースのパターンや用語
- 適切な検索キーワード

#### 解決策: 4フェーズループ

```mermaid
graph TB
    A[DISPATCH<br/>広範な検索] --> B[EVALUATE<br/>関連性を評価]
    B --> C[REFINE<br/>検索条件を修正]
    C --> D[LOOP<br/>最大3サイクル]
    D --> A
```

| フェーズ | 説明 | スコアリング |
|---------|------|-------------|
| **DISPATCH** | 広範なキーワードで候補ファイルを収集 | - |
| **EVALUATE** | 各ファイルの関連性を0-1で評価 | High: 0.8-1.0, Medium: 0.5-0.7, Low: 0.2-0.4 |
| **REFINE** | 評価に基づいて検索条件を修正 | - |
| **LOOP** | 最大3サイクル繰り返す | 十分なコンテキストで終了 |

#### 実践例

**タスク: 「認証トークンの有効期限バグを修正」**

```
Cycle 1:
  DISPATCH: "token", "auth", "expiry" で src/** を検索
  EVALUATE: auth.ts (0.9), tokens.ts (0.8), user.ts (0.3)
  REFINE: "refresh", "jwt" を追加; user.ts を除外

Cycle 2:
  DISPATCH: 修正された用語で検索
  EVALUATE: session-manager.ts (0.95), jwt-utils.ts (0.85)
  REFINE: 十分なコンテキスト（2つの高関連ファイル）

Result: auth.ts, tokens.ts, session-manager.ts, jwt-utils.ts
```

---

### 2.7 ecc-continuous-learning-v2

**概要**: インストinct（直感）ベースの学習システムです。Claude Codeセッションでのパターンを観察し、再利用可能な知識として蓄積します。

#### インストinctモデル

インストinctとは、小さな学習された行動単位です：

```yaml
---
id: prefer-functional-style
trigger: "新しい関数を書くとき"
confidence: 0.7
domain: "code-style"
---

# 関数型スタイルを優先する

## Action
適切な場合はクラスよりも関数型パターンを使用する

## Evidence
- 関数型パターンの優先が5回観察された
- 2025-01-15にクラスベースアプローチを関数型に修正
```

**プロパティ**:
- **Atomic（不可分）**: 1つのトリガー、1つのアクション
- **Confidence-weighted**: 0.3 = 仮説、0.9 = ほぼ確実
- **Domain-tagged**: code-style、testing、git、debugging等
- **Evidence-backed**: 作成の観測を記録

#### 学習システムの仕組み

```mermaid
graph TB
    A[Session Activity] -->|Hooks capture| B[observations.jsonl]
    B -->|Observer agent reads| C[PATTERN DETECTION]
    C --> D[User corrections → instinct]
    C --> E[Error resolutions → instinct]
    C --> F[Repeated workflows → instinct]
    D --> G[instincts/personal/]
    E --> G
    F --> G
    G -->|/evolve clusters| H[evolved/]
```

#### 信頼性スコア

| スコア | 意味 | 挙動 |
|--------|------|------|
| **0.3** | 仮説レベル | 提示されるが強制されない |
| **0.5** | 中程度 | 関連時に適用 |
| **0.7** | 強い | 自動承認されて適用 |
| **0.9** | ほぼ確実 | コア動作として扱う |

#### Hooksによる100%信頼性

Skillsは確率的（約50-80%発火）ですが、Hooksは決定的（100%発火）です：

| メカニズム | 発火率 | 用途 |
|-----------|--------|------|
| **Skills** | 50-80% | 一般的なガイダンス |
| **Hooks** | 100% | 全てのツール呼び出しを観察 |

---

### 2.8 ecc-strategic-compact

**概要**: 戦略的なタイミングでコンテキストコンパクションを行うスキルです。自動コンパクションの問題を回避し、適切なタイミングでセッションを整理します。

#### 自動コンパクションの問題点

| 問題点 | 説明 |
|--------|------|
| **不適切なタイミング** | タスクの途中でコンパクトが発生 |
| **重要なコンテキストの喪失** | 複数のステップにまたがる操作が中断される |
| **論理的な境界を無視** | タスクの完了前や段階の途中で圧縮 |

#### 戦略的コンパクションのタイミング

| タイミング | 説明 |
|-----------|------|
| **探索後、実行前** | 研究コンテキストを圧縮し、実装計画を保持 |
| **マイルストーン完了後** | 次のフェーズのための新規開始 |
| **主要なコンテキストシフト前** | 異なるタスクの前に探索コンテキストをクリア |

#### Hook設定方法

`~/.claude/settings.json`に以下を追加：

```json
{
  "hooks": {
    "PreToolUse": [{
      "matcher": "tool == \"Edit\" || tool == \"Write\"",
      "hooks": [{
        "type": "command",
        "command": "~/.claude/skills/ecc-strategic-compact/suggest-compact.sh"
      }]
    }]
  }
}
```

#### 動作の仕組み

1. **ツール呼び出しを追跡** - セッション内のツール呼び出し数をカウント
2. **閾値検出** - デフォルト: 50回呼び出しで提案
3. **定期的なリマインダー** - 閾値後、25回ごとにリマインド

---

## 3. 統合ワークフロー

ECCスキルを組み合わせた効率的な開発フローを紹介します。

### 3.1 新規機能開発フロー

```mermaid
graph TB
    A[機能定義] -->|ecc-eval-harness| B[Eval定義]
    B --> C[実装開始]
    C -->|ecc-python-patterns| D[コード実装]
    D -->|ecc-python-testing| E[TDDサイクル]
    E --> F{継続?}
    F -->|Yes| D
    F -->|No| G[検証フェーズ]
    G -->|ecc-verification-loop| H[6段階検証]
    H -->|ecc-security-review| I[セキュリティチェック]
    I --> J[PR作成]
```

| ステップ | 使用スキル | アクション |
|---------|-----------|----------|
| **1. 機能定義** | `ecc-eval-harness` | Capability Evalsを定義 |
| **2. 実装** | `ecc-python-patterns` | Pythonicなコードを記述 |
| **3. テスト** | `ecc-python-testing` | TDDサイクルで実装 |
| **4. 検証** | `ecc-verification-loop` | 6段階検証を実行 |
| **5. セキュリティ** | `ecc-security-review` | セキュリティチェック |
| **6. 学習** | `ecc-continuous-learning-v2` | パターンを記録 |

### 3.2 バグ修正フロー

```mermaid
graph LR
    A[バグ報告] -->|ecc-iterative-retrieval| B[関連コード探索]
    B --> C[修正コード実装]
    C -->|ecc-python-testing| D[回帰テスト]
    D -->|ecc-verification-loop| E[検証]
    E --> F[修正完了]
```

### 3.3 PR作成前チェックリスト

| # | チェック項目 | スキル | ステータス |
|---|-------------|--------|----------|
| 1 | ビルド/構文エラーなし | `verification-loop` | ☐ |
| 2 | 型エラーなし | `verification-loop` | ☐ |
| 3 | リントエラーなし | `verification-loop` | ☐ |
| 4 | すべてのテストが通過 | `verification-loop`, `python-testing` | ☐ |
| 5 | カバレッジ80%以上 | `python-testing` | ☐ |
| 6 | 依存関係に脆弱性なし | `security-review` | ☐ |
| 7 | ハードコードされたシークレットなし | `security-review` | ☐ |
| 8 | 入力検証が適切 | `security-review` | ☐ |
| 9 | パラメータ化クエリ使用 | `security-review` | ☐ |
| 10 | Evalsが通過 | `eval-harness` | ☐ |

---

## 4. クイックリファレンス

### 4.1 よく使うコマンド一覧

| カテゴリ | コマンド | 説明 |
|---------|----------|------|
| **検証** | `uv run python -m compileall src tests` | 構文チェック |
| **型チェック** | `uv run mypy src` または `uv run pyright .` | 型検査 |
| **リント** | `uv run ruff check src tests` | コードスタイル |
| **テスト** | `uv run pytest` | テスト実行 |
| **カバレッジ** | `uv run pytest --cov=src/neo4j_graph_rag --cov-report=html` | カバレッジレポート |
| **セキュリティ** | `uv run python -m pip_audit` | 脆弱性スキャン |

### 4.2 スキル呼び出しタイミング早見表

| タイミング | 推奨スキル |
|-----------|-----------|
| 新しくコードを書くとき | `ecc-python-patterns` |
| テストを書くとき | `ecc-python-testing` |
| コードが書けたら | `ecc-verification-loop` |
| セキュリティが気になるとき | `ecc-security-review` |
| 新機能の評価をしたいとき | `ecc-eval-harness` |
| サブエージェントを使うとき | `ecc-iterative-retrieval` |
| セッションが長くなってきた | `ecc-strategic-compact` |

### 4.3 トラブルシューティング

| 問題 | 解決策 |
|------|--------|
| **テストが失敗する** | `ecc-python-testing`でTDDサイクルを再確認 |
| **型エラーが出る** | `ecc-python-patterns`で型ヒントの使い方を確認 |
| **セキュリティ警告** | `ecc-security-review`でチェックリストを確認 |
| **評価が不安定** | `ecc-eval-harness`でpass@kメトリクスを確認 |
| **コンテキストが不足** | `ecc-iterative-retrieval`で4フェーズループを実行 |

---

## 付録: 参考資料

### 元となるリポジトリ

- **Everything Claude Code**: https://github.com/affaan-m/everything-claude-code
- **Anthropic Skills**: https://github.com/anthropics/skills

### 関連ドキュメント

- [Skills CLI ドキュメント](./skills.md)
- [プロジェクトアーキテクチャ](./architecture.md)

### Python関連リソース

- [PEP 8 -- Style Guide for Python Code](https://peps.python.org/pep-0008/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
