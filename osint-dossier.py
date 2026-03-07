#!/usr/bin/env python3
"""
osint-dossier — OSINT target profiler with Obsidian graph view output

Usage:
    python osint-dossier.py

Project structure:
    modules/
        config.py     — constants and configuration
        helpers.py    — utility functions
        meta.py       — target metadata read/write
        markdown.py   — Obsidian markdown file builders
        tools.py      — external tool runners (theHarvester, mosint)
        findings.py   — add_* functions for recording findings
        menus.py      — TUI menus and display
"""

import sys
import shutil

try:
    from rich.console import Console
    import questionary
except ImportError:
    print("Missing dependencies. Run:")
    print("  pip install rich questionary --break-system-packages")
    sys.exit(1)

from modules.helpers import ensure_dirs
from modules.config import BASE_DIR
from modules.menus import banner, menu_main

console = Console()

EXTERNAL_TOOLS = {
    "mosint":        "go install github.com/alpkeskin/mosint/v3/cmd/mosint@latest",
    "theHarvester":  "pipx install theHarvester",
    "sherlock":      "pipx install sherlock-project  (optional)",
    "h8mail":        "pipx install h8mail  (optional)",
}


def check_tools():
    console.print("\n[bold cyan]Tool Check[/bold cyan]\n")
    all_ok = True
    for tool, install in EXTERNAL_TOOLS.items():
        found = shutil.which(tool) is not None
        status = "[green]found[/green]" if found else "[red]not found[/red]"
        console.print(f"  {tool:<20} {status}")
        if not found:
            console.print(f"  [dim]  install: {install}[/dim]")
            if "optional" not in install:
                all_ok = False
    console.print()
    if all_ok:
        console.print("[green]All required tools are installed.[/green]\n")
    else:
        console.print("[yellow]Some required tools are missing. See INSTALL.md[/yellow]\n")


def main():
    if "--check" in sys.argv:
        check_tools()
        return

    ensure_dirs()
    banner()
    check_tools()
    console.print(f"[dim]Vault: {BASE_DIR}[/dim]")
    console.print(f"[dim]Open {BASE_DIR} as an Obsidian vault to use graph view[/dim]\n")
    menu_main()


if __name__ == "__main__":
    main()
