---
name: changelog
description: Generate a structured changelog from git history
invocation: user
---

# Changelog Generator

Generate a structured changelog from git history.

## Scope Detection

Based on the user's request, determine the range:

1. **Since last tag** (default): `git log $(git describe --tags --abbrev=0 2>/dev/null || echo "")..HEAD`
2. **Between tags**: `git log v0.1.0..v0.2.0`
3. **Since a date**: `git log --since="2026-01-01"`
4. **Last N commits**: `git log -N`
5. **Between branches**: `git log main..develop`
6. **All history**: `git log` (if no tags exist)

## Process

### Step 1: Collect Commits

```bash
git log <range> --format="%H|%s|%an|%ai" --no-merges
git log <range> --stat --no-merges
```

### Step 2: Categorize

Parse commit messages using conventional commit prefixes:

| Prefix | Category |
|--------|----------|
| `feat:` | Features |
| `fix:` | Bug Fixes |
| `refactor:` | Refactoring |
| `docs:` | Documentation |
| `test:` | Tests |
| `chore:` | Maintenance |
| `perf:` | Performance |
| (no prefix) | Other |

If commits do not follow conventional format, analyze the diff to determine the category.

### Step 3: Generate Output

```markdown
# Changelog

## [Unreleased] - YYYY-MM-DD

### Features
- Description of feature ([commit-short-hash])

### Bug Fixes
- Description of fix ([commit-short-hash])

### Refactoring
- Description of refactor ([commit-short-hash])

### Documentation
- Description of doc change ([commit-short-hash])

### Tests
- Description of test addition ([commit-short-hash])
```

## Options

- **`--verbose`**: Include file-level detail for each entry
- **`--japanese`** or **`--ja`**: Output descriptions in Japanese

## Project Context

Reference project-specific concepts when describing changes:
- Graph schema: Object, Slide, Group nodes and relationships
- Search modes: vector, adaptive
- Components: CLI, retriever, answer generator, embedding client, LLM client
- Repository pattern: graphdb, embedding, llm, graph_ingestion submodules

## Rules

- Always include commit short hashes for traceability
- Group related commits when they form a single logical change
- Omit merge commits
- Default output is English; use `--japanese` for Japanese
