#!/usr/bin/env python3
"""
repair_relationships.py
One-shot script to refresh all relationship person snapshots.
Run once to fix any stale entries created before the bidirectional fix.

Usage:
    python repair_relationships.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from modules.findings import sync_all_relationships
from rich.console import Console

console = Console()

console.print("\n[cyan]Syncing relationship snapshots...[/cyan]\n")
updated = sync_all_relationships()

if updated:
    console.print(f"  [green]✓[/green] Updated {updated} target(s)\n")
else:
    console.print("  [dim]All snapshots already up to date.[/dim]\n")
