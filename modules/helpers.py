"""
helpers.py — utility functions used across all modules
"""

import re
import datetime
from pathlib import Path
from modules.config import TARGETS_DIR, CASES_DIR


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def wikilink(name: str) -> str:
    return f"[[{name}]]"


def target_dir(target_name: str) -> Path:
    return TARGETS_DIR / slug(target_name)


def case_dir(case_name: str) -> Path:
    return CASES_DIR / slug(case_name)


def ensure_dirs():
    TARGETS_DIR.mkdir(parents=True, exist_ok=True)
    CASES_DIR.mkdir(parents=True, exist_ok=True)


def header(title: str, meta: dict) -> str:
    tags = " ".join(f"#{t}" for t in meta.get("tags", []))
    return f"""---
created: {meta.get('created', now())}
updated: {now()}
type: {meta.get('type', 'person')}
tags: osint {tags}
---

# {title}

"""
