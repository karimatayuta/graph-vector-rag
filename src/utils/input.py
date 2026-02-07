"""Japanese IME-aware input utilities for REPL."""

from rich.console import Console

try:
    from prompt_toolkit import PromptSession
    from prompt_toolkit.formatted_text import HTML
    PROMPT_TOOLKIT_AVAILABLE = True
except ImportError:
    PROMPT_TOOLKIT_AVAILABLE = False


class IMEAwarePrompt:
    """IME-aware prompt handler supporting Japanese/CJK input."""

    def __init__(self, console: Console) -> None:
        self.console = console

    def ask(self, prompt_text: str) -> str:
        """Prompt for user input with proper IME support."""
        if PROMPT_TOOLKIT_AVAILABLE:
            return self._ask_with_prompt_toolkit(prompt_text)
        return self._ask_fallback(prompt_text)

    def _ask_with_prompt_toolkit(self, prompt_text: str) -> str:
        """Use prompt_toolkit for proper IME support."""
        session = PromptSession()
        html_prompt = self._convert_rich_markup_to_html(prompt_text)
        return session.prompt(HTML(html_prompt))

    def _convert_rich_markup_to_html(self, prompt_text: str) -> str:
        """Convert Rich markup to prompt_toolkit HTML format."""
        html = prompt_text
        # prompt_toolkit uses <bold fg="color"> format
        html = html.replace("[bold green]", '<bold fg="ansigreen">')
        html = html.replace("[/bold green]", "</bold>")
        return html

    def _ask_fallback(self, prompt_text: str) -> str:
        """Fallback to Rich Prompt (limited Japanese support)."""
        from rich.prompt import Prompt
        return Prompt.ask(prompt_text)
