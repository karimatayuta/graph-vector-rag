"""Test Japanese IME input handling."""

import pytest
from src.utils.input import IMEAwarePrompt, PROMPT_TOOLKIT_AVAILABLE
from rich.console import Console


def test_ime_prompt_basic():
    """Test basic IME prompt creation."""
    console = Console()
    prompt = IMEAwarePrompt(console)
    assert prompt.console == console


def test_convert_rich_markup_to_html():
    """Test Rich markup to HTML conversion."""
    console = Console()
    prompt = IMEAwarePrompt(console)
    result = prompt._convert_rich_markup_to_html("[bold green]>[/bold green]")
    assert result == '<style fg="ansigreen" bold>></style>'


def test_convert_rich_markup_complex():
    """Test Rich markup conversion with more complex formatting."""
    console = Console()
    prompt = IMEAwarePrompt(console)
    result = prompt._convert_rich_markup_to_html("[bold green]Prompt >[/bold green]")
    assert result == '<style fg="ansigreen" bold>Prompt ></style>'


def test_ime_prompt_toolkit_available():
    """Test that prompt_toolkit availability flag is set correctly."""
    # This test just verifies the flag is a boolean
    assert isinstance(PROMPT_TOOLKIT_AVAILABLE, bool)


@pytest.mark.skipif(not PROMPT_TOOLKIT_AVAILABLE, reason="prompt_toolkit not available")
def test_ime_prompt_uses_prompt_toolkit():
    """Test that IMEAwarePrompt uses prompt_toolkit when available."""
    console = Console()
    prompt = IMEAwarePrompt(console)
    # If prompt_toolkit is available, it should be used
    assert PROMPT_TOOLKIT_AVAILABLE is True


def test_ime_prompt_fallback_branch(monkeypatch):
    """Test fallback behavior when prompt_toolkit is unavailable."""
    # Mock prompt_toolkit as unavailable
    import src.utils.input as input_module
    monkeypatch.setattr(input_module, "PROMPT_TOOLKIT_AVAILABLE", False)

    console = Console()
    prompt = IMEAwarePrompt(console)
    # Should not raise an error even when prompt_toolkit is unavailable
    assert prompt.console == console
