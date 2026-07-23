"""
config.py — constants and configuration
"""

from pathlib import Path

BASE_DIR    = Path(__file__).resolve().parent.parent
TARGETS_DIR = BASE_DIR / "targets"
CASES_DIR   = BASE_DIR / "cases"
INDEX_FILE  = BASE_DIR / "INDEX.md"

RELATIONSHIP_TYPES = [
    "family",
    "colleague",
    "associate",
    "friend",
    "employer",
    "employee",
    "business-partner",
    "linked-to",
    "suspected-alias",
    "legal-representative",
    "unknown",
]

SOCIAL_PLATFORMS = [
    "LinkedIn", "GitHub", "Twitter/X", "Instagram", "Facebook",
    "Reddit", "HackerNews", "Keybase", "Telegram", "Discord",
    "YouTube", "TikTok", "Snapchat", "Pinterest", "OnlyFans",
    "Patreon", "Twitch", "Signal", "WhatsApp", "Other",
]

ALIAS_CONTEXTS = [
    "username", "gamertag", "forum handle", "dark web",
    "pseudonym", "legal name change", "nickname",
    "maiden name", "criminal alias", "other",
]

ADDRESS_TYPES = [
    "home", "work", "associate", "previous",
    "registered", "PO box", "other",
]

CONFIDENCE_LEVELS = [
    "confirmed", "probable", "suspected", "unconfirmed",
]

CASE_STATUSES = [
    "active", "cold", "closed", "pending",
]

VEHICLE_TYPES = [
    "car", "van", "truck", "motorcycle", "boat", "other",
]

BUILD_TYPES   = ["slim", "average", "athletic", "heavy", "muscular"]
HAIR_COLOURS  = ["black", "brown", "blonde", "red", "grey", "white", "bald", "other"]
EYE_COLOURS   = ["brown", "blue", "green", "grey", "hazel", "other"]
