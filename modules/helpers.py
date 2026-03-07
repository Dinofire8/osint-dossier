"""
helpers.py — utility functions used across all modules
"""

import re
import datetime
from pathlib import Path
from modules.config import TARGETS_DIR


def slug(name: str) -> str:
    """Convert a name to a filesystem-safe slug."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def now() -> str:
    """Return current timestamp as a formatted string."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def wikilink(name: str) -> str:
    """Wrap a name in Obsidian wikilink syntax."""
    return f"[[{name}]]"


def target_dir(target_name: str) -> Path:
    """Return the directory path for a given target."""
    return TARGETS_DIR / slug(target_name)


def ensure_dirs():
    """Ensure the base targets directory exists."""
    TARGETS_DIR.mkdir(parents=True, exist_ok=True)


def header(title: str, meta: dict) -> str:
    """Generate a standard Obsidian frontmatter header block."""
    tags = " ".join(f"#{t}" for t in meta.get("tags", []))
    return f"""---
created: {meta.get('created', now())}
updated: {now()}
type: {meta.get('type', 'person')}
tags: osint {tags}
---

# {title}

"""
