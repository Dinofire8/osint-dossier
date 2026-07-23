#!/usr/bin/env python3
"""osint-dossier — OSINT target profiler with Obsidian graph view output"""

import sys
import shutil

try:
    from rich.console import Console
    from rich.panel import Panel
    import questionary
except ImportError:
    print("Missing dependencies. Run:")
    print("  pip install -r requirements.txt --break-system-packages")
    sys.exit(1)

from modules.helpers import ensure_dirs
from modules.config import BASE_DIR
from modules.menus import banner, menu_main

console = Console()

EXTERNAL_TOOLS = {
    "mosint":       ("go install github.com/alpkeskin/mosint/v3/cmd/mosint@latest", False),
    "sherlock":     ("pip install sherlock-project --break-system-packages", False),
    "h8mail":       ("pip install h8mail --break-system-packages", False),
    "holhe":        ("pip install holehe --break-system-packages", False),
    "onionsearch":  ("pip install onionsearch --break-system-packages", False),
    "phoneintel":   ("pip install phoneintel", False),
    "theHarvester": ("uv run theHarvester (from ~/tools/theHarvester)", True),
}


def check_tools(verbose: bool = False):
    from pathlib import Path
    missing_required = []
    lines = []

    for tool, (install, optional) in EXTERNAL_TOOLS.items():
        if tool == "theHarvester":
            found = (
                shutil.which("theHarvester") is not None
                or (Path.home() / "tools" / "theHarvester").exists()
                or (Path.home() / "theHarvester").exists()
            )
        elif tool == "phoneintel":
            found = (
                shutil.which("phoneintel") is not None
                or (Path.home() / "Tools" / "phoneIntel" / ".venv" / "bin" / "phoneintel").exists()
            )
        else:
            found = shutil.which(tool) is not None

        tag = "[dim](optional)[/dim]" if optional else ""
        if found:
            lines.append(f"  [green]✓[/green] [dim]{tool}[/dim] {tag}")
        else:
            lines.append(f"  [red]✗[/red] [dim]{tool}[/dim] {tag}")
            if not optional:
                missing_required.append((tool, install))

    if verbose or missing_required:
        console.print()
        for l in lines:
            console.print(l)
        console.print()
        for tool, install in missing_required:
            console.print(f"  [yellow]Install {tool}:[/yellow] [dim]{install}[/dim]")
        if missing_required:
            console.print()
    elif verbose:
        console.print("  [green]All tools found[/green]\n")


def main():
    if "--check" in sys.argv:
        check_tools(verbose=True)
        return

    ensure_dirs()
    banner()
    check_tools(verbose=False)  # silent unless something missing
    menu_main()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Stay ethical. Stay legal.\n")
