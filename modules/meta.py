"""
meta.py — load, save, and list target metadata
"""

import json
from modules.config import TARGETS_DIR
from modules.helpers import target_dir, slug


EXCLUDED_DIRS = {".obsidian"}


def list_targets() -> list[str]:
    """Return all target slugs from the targets directory."""
    if not TARGETS_DIR.exists():
        return []
    return [
        d.name for d in sorted(TARGETS_DIR.iterdir())
        if d.is_dir() and d.name not in EXCLUDED_DIRS
    ]


def list_target_names() -> list[str]:
    """Return human-readable names for all targets."""
    return [load_meta(t).get("name", t) for t in list_targets()]


def load_meta(target_name: str) -> dict:
    """Load metadata JSON for a given target slug."""
    meta_file = target_dir(target_name) / ".meta.json"
    if meta_file.exists():
        try:
            return json.loads(meta_file.read_text())
        except json.JSONDecodeError as e:
            print(f"[warning] Could not parse meta for {target_name}: {e}")
            return {}
    return {}


def save_meta(target_name: str, meta: dict):
    """Save metadata JSON for a given target slug."""
    meta_file = target_dir(target_name) / ".meta.json"
    meta_file.write_text(json.dumps(meta, indent=2))


def name_to_slug_map() -> dict[str, str]:
    """Return a mapping of human-readable name -> slug for all targets."""
    return {load_meta(t).get("name", t): t for t in list_targets()}
