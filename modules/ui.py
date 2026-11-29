"""
ui.py — shared prompt / navigation helpers

Navigation conventions (used everywhere):
  • Menus:        Esc, ← or Ctrl+C  = back
  • Text prompts: q or Ctrl+C       = cancel / back
  • Edit prompts: Enter keeps the current value, "-" clears it
"""

import questionary
from prompt_toolkit.key_binding import KeyBindings, merge_key_bindings
from prompt_toolkit.keys import Keys
from rich.console import Console
from rich.prompt import Prompt, Confirm

console = Console()

NAV_HINT = "[dim]esc/← back · q cancels a text prompt[/dim]"


def _back_bindings(allow_left: bool = True) -> KeyBindings:
    kb = KeyBindings()

    @kb.add(Keys.Escape, eager=True)
    def _esc(event):
        event.app.exit(result=None)

    if allow_left:
        @kb.add(Keys.Left)
        def _left(event):
            event.app.exit(result=None)

    return kb


def _with_back_keys(question, allow_left: bool = True):
    app = question.application
    app.key_bindings = merge_key_bindings([app.key_bindings, _back_bindings(allow_left)])
    return question


def select(prompt: str, choices: list, **kwargs):
    """questionary.select — returns None on Esc / ← / Ctrl+C."""
    if not choices:
        return None
    try:
        q = questionary.select(prompt, choices=choices, **kwargs)
        result = _with_back_keys(q).unsafe_ask()
    except (KeyboardInterrupt, EOFError):
        return None
    if isinstance(result, str) and result.strip() in ("Back", "←  Back"):
        return None
    return result


def checkbox(prompt: str, choices: list, **kwargs):
    """questionary.checkbox — returns None on Esc / Ctrl+C."""
    if not choices:
        return None
    try:
        # ← is not bound here: it's harmless but users expect it to do nothing in a list
        q = questionary.checkbox(prompt, choices=choices, **kwargs)
        return _with_back_keys(q, allow_left=False).unsafe_ask()
    except (KeyboardInterrupt, EOFError):
        return None


def ask(prompt: str, default: str = "") -> str:
    """Text prompt. 'q' or Ctrl+C → "" (treated as cancel by callers)."""
    try:
        val = Prompt.ask(prompt, default=default, show_default=bool(default))
    except (KeyboardInterrupt, EOFError):
        console.print()
        return ""
    val = (val or "").strip()
    return "" if val.lower() == "q" else val


def ask_keep(prompt: str, current: str = "") -> str:
    """
    Edit prompt: Enter keeps the current value, '-' clears it,
    q / Ctrl+C keeps the current value (never wipes data by accident).
    """
    current = current or ""
    try:
        val = Prompt.ask(prompt, default=current, show_default=bool(current))
    except (KeyboardInterrupt, EOFError):
        console.print()
        return current
    val = (val or "").strip()
    if val.lower() == "q":
        return current
    if val == "-":
        return ""
    return val


def confirm(prompt: str, default: bool = True) -> bool:
    try:
        return Confirm.ask(prompt, default=default)
    except (KeyboardInterrupt, EOFError):
        console.print()
        return False


def pause(msg: str = "Press Enter to continue"):
    try:
        console.input(f"  [dim]{msg}[/dim] ")
    except (KeyboardInterrupt, EOFError):
        console.print()
