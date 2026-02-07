---
name: test
description: Run pytest tests, analyze failures, and suggest fixes
invocation: user
---

# Test Runner

Run and analyze tests for the neo4j-graph-rag Python project.

## Environment

- Package manager: `uv` (always use `uv run` prefix)
- Test framework: pytest with pytest-asyncio
- Python: 3.13+
- Source layout: `src/neo4j_graph_rag/`
- Test directory: `tests/`

## Running Tests

```bash
# Default (all tests except slow/external)
uv run pytest

# Specific file
uv run pytest tests/test_models.py

# Specific test class or method
uv run pytest tests/test_models.py::TestSlideModel
uv run pytest "tests/test_models.py::TestSlideModel::test_最小スライドを作成できる"

# With verbose output
uv run pytest -v

# Including slow tests (require model download)
uv run pytest -m slow

# Including external tests (require running services)
uv run pytest -m external

# All tests
uv run pytest -m ""
```

## Test Markers

- `@pytest.mark.slow` - Tests requiring model downloads or heavy computation
- `@pytest.mark.external` - Tests calling external services (LLM APIs, embedding server)

## Service Dependencies

| Test file | Requires |
|-----------|----------|
| `test_embedding.py` (slow) | Embedding model download or server at localhost:8100 |
| `test_repository_graphdb_crud.py` | Neo4j via `docker compose up -d` |
| `test_repository_embedding_backend.py` | Embedding server at localhost:8100 |
| `test_llm_connectivity.py` | LLM API configured in `.env` |
| `test_llm_client_invoke_api.py` | LLM API configured in `.env` |
| `test_llm_backend.py` | LLM API configured in `.env` |
| `test_models.py` | None (pure unit tests) |
| `test_ingestion.py` | None (pure unit tests) |

## Instructions

1. Parse the user's request to determine scope:
   - No arguments: run all tests (`uv run pytest`)
   - File name given: run that specific file
   - "models", "ingestion", "embedding", etc.: map to the matching test file
   - "slow", "external": use `-m` flag
   - "verbose" or "-v": add `-v` flag

2. Run the tests using `uv run pytest` with appropriate flags.

3. If tests fail:
   - Read the failing test code to understand what it asserts
   - Read the source code being tested
   - Identify the root cause (logic bug, missing dependency, service not running)
   - For service-dependent failures, inform the user which service needs starting
   - For code failures, suggest a specific fix

4. If all tests pass, report the summary (passed, skipped, time).

5. NEVER modify test files to make tests pass unless the user explicitly asks. Fix the source code instead.

## Common Issues

- **ImportError**: Run `uv sync --extra dev` to install dev dependencies
- **Connection refused on port 7687**: Neo4j not running. Run `docker compose up -d`
- **Connection refused on port 8100**: Embedding server not running
- **LLM API errors**: Check `.env` file has valid `LLM_API_KEY` and `LLM_API_BASE`
