# Agent Skills

Claude Codeの機能を拡張するモジュール。SKILL.mdファイルを含むフォルダで構成される。

## Skills CLI (`npx skills`)

スキルの検索・インストール・管理を行うCLIツール。

```bash
# スキルを検索
npx skills find [query]

# スキルをインストール
npx skills add <owner/repo@skill>

# グローバルインストール（確認なし）
npx skills add <owner/repo@skill> -g -y

# 更新確認・実行
npx skills check
npx skills update
```

## おすすめスキル: skill-creator

Anthropic公式のスキル作成ツール。対話形式でAgent Skillを作成してくれる。

```bash
npx skills add anthropics/skills@skill-creator -g -y
```

- https://skills.sh/anthropics/skills/skill-creator

## インストール先

| パス | 用途 |
|------|------|
| `~/.claude/skills/` | 個人用（グローバル） |
| `.claude/skills/` | プロジェクト用 |

## スキルの作成方法

```bash
# 雛形を作成
npx skills init my-skill
```

SKILL.mdファイルにYAML frontmatterと指示を記述する。

```markdown
---
name: my-skill
description: スキルの説明
invocation: user  # user | agent | auto
---

# My Skill

ここにClaudeへの指示を記述する。
```

## 参考リンク

- https://skills.sh/ - スキルの検索・閲覧
- https://code.claude.com/docs/en/skills - Claude Code公式ドキュメント
- https://github.com/anthropics/skills - Anthropic公式スキルリポジトリ
