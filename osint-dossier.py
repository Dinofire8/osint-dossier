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


def main():
    ensure_dirs()
    banner()
    console.print(f"[dim]Vault: {BASE_DIR}[/dim]")
    console.print(f"[dim]Open {BASE_DIR} as an Obsidian vault to use graph view[/dim]\n")
    menu_main()


if __name__ == "__main__":
    main()
