"""
config.py — constants and configuration
"""

from pathlib import Path

BASE_DIR = Path.home() / "osint-dossier"
TARGETS_DIR = BASE_DIR / "targets"
INDEX_FILE = BASE_DIR / "INDEX.md"

RELATIONSHIP_TYPES = [
    "colleague",
    "associate",
    "family",
    "friend",
    "employer",
    "employee",
    "alias",
    "linked-to",
]

SOCIAL_PLATFORMS = [
    "LinkedIn",
    "GitHub",
    "Twitter/X",
    "Instagram",
    "Facebook",
    "Reddit",
    "HackerNews",
    "Keybase",
    "Telegram",
    "Discord",
    "YouTube",
    "TikTok",
    "Other",
]
