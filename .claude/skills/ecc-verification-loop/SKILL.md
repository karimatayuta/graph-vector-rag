---
name: ecc-verification-loop
description: Comprehensive verification workflow for Python projects before PRs, covering type checks, linting, tests, security scans, and diff review.
---

# Verification Loop Skill

A comprehensive verification system for Python-first Claude Code sessions.

## Project Defaults

For this repository, prefer:

- `uv run python -m compileall src tests`
- `uv run ruff check src tests`
- `uv run pytest`
- `uv run python -m pip_audit`

## When to Use

Invoke this skill:
- After completing a feature or significant code change
- Before creating a PR
- When you want to ensure quality gates pass
- After refactoring

## Verification Phases

### Phase 1: Build / Syntax Verification
```bash
# Python syntax/import sanity
uv run python -m compileall src tests 2>&1 | tail -20
```

If this phase fails, STOP and fix before continuing.

### Phase 2: Type Check
```bash
# If pyright is configured
uv run pyright . 2>&1 | head -30

# If mypy is configured
uv run mypy src 2>&1 | head -30
```

Report all type errors. Fix critical ones before continuing.

### Phase 3: Lint Check
```bash
uv run ruff check src tests 2>&1 | head -30
```

### Phase 4: Test Suite
```bash
# Full suite
uv run pytest 2>&1 | tail -50

# With coverage
uv run pytest --cov=src/neo4j_graph_rag --cov-report=term-missing 2>&1 | tail -50
```

Report:
- Total tests: X
- Passed: X
- Failed: X
- Coverage: X%

### Phase 5: Security Scan
```bash
# Check for obvious hardcoded secrets
rg -n "sk-[A-Za-z0-9_-]{20,}|api[_-]?key|secret[_-]?key|password\\s*=" src tests .env.example 2>/dev/null | head -20

# Dependency vulnerability scan
uv run python -m pip_audit
```

### Phase 6: Diff Review
```bash
# Show what changed
git diff --stat
git diff --name-only
```

Review each changed file for:
- Unintended changes
- Missing error handling
- Potential edge cases

## Output Format

After running all phases, produce a verification report:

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

## Continuous Mode

For long sessions, run verification at logical checkpoints:

```markdown
- After completing each function/module
- After finishing each milestone
- Before moving to a new task

Run: /verify
```

## Integration with Hooks

This skill complements PostToolUse hooks but provides deeper verification.
Hooks catch issues immediately; this skill provides comprehensive review.
