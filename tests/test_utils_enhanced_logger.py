"""Tests for logging utility helpers."""

from __future__ import annotations

from io import StringIO

from rich.console import Console

from src.utils.logger import EnhancedSearchLogger, setup_logger


def test_vector_results_handles_non_string_text_without_crash() -> None:
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False)
    logger = EnhancedSearchLogger(console, verbose=True)

    logger.vector_results(
        [
            {"node": {"id": "obj-1", "text": None}, "score": 0.9},
            {"node": {"id": "obj-2", "text": 12345}, "score": 0.8},
        ]
    )

    output = buffer.getvalue()
    assert "obj-1" in output
    assert "obj-2" in output


def test_setup_logger_reuses_existing_handler_without_duplication() -> None:
    name = "src.test.logger"

    logger1 = setup_logger(name=name, enable_console=True)
    handler_count_before = len(logger1.handlers)

    logger2 = setup_logger(name=name, enable_console=True)
    handler_count_after = len(logger2.handlers)

    assert logger1 is logger2
    assert handler_count_before == handler_count_after
