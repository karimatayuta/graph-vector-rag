# ECC Skills (Python Adapted)

This directory includes selected skills adapted from:

- `https://github.com/affaan-m/everything-claude-code`

The imported skills were renamed with an `ecc-` prefix to avoid collisions with local/project skills.

## Installed Skills

- `ecc-python-patterns`
- `ecc-python-testing`
- `ecc-iterative-retrieval`
- `ecc-security-review`
- `ecc-verification-loop`
- `ecc-eval-harness`
- `ecc-continuous-learning-v2`
- `ecc-strategic-compact`

## Python Adaptation Notes

- Replaced Node.js package-manager commands (`npm`, `pnpm`, `yarn`, `bun`) with Python/`uv` equivalents.
- Standardized verification/test commands around:
  - `uv run pytest`
  - `uv run ruff check`
  - `uv run python -m pip_audit`
- Updated security and verification guidance to be Python-first.
- Updated manual hook path examples to point to `ecc-*` directory names.

## Explicitly Excluded

- Django skill set (`django-patterns`, `django-security`, `django-tdd`, `django-verification`)
- TypeScript-specific `tdd-workflow`

## Hook Scope in This Repository

Hooks are intentionally **not wired** in `.claude/settings.json` as part of this change.
`ecc-continuous-learning-v2` and `ecc-strategic-compact` are installed and ready, but remain inactive until hook entries are added.
