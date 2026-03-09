"""
cases.py — case/operation management
A case groups multiple targets under one investigation.
"""

import json
from pathlib import Path
from modules.config import CASES_DIR, BASE_DIR
from modules.helpers import slug, now, case_dir, header, wikilink


# ── Meta helpers ────────────────────────────────────────────────────────────

def list_cases() -> list[str]:
    if not CASES_DIR.exists():
        return []
    return [
        d.name for d in sorted(CASES_DIR.iterdir())
        if d.is_dir() and not d.name.startswith(".")
    ]


def list_case_names() -> list[str]:
    cases = list_cases()
    names = []
    for c in cases:
        meta = load_case_meta(c)
        names.append(meta.get("name", c))
    return names


def case_name_to_slug_map() -> dict:
    return {load_case_meta(c).get("name", c): c for c in list_cases()}


def load_case_meta(case_slug: str) -> dict:
    meta_file = CASES_DIR / case_slug / ".meta.json"
    if meta_file.exists():
        try:
            return json.loads(meta_file.read_text())
        except json.JSONDecodeError:
            pass
    return {}


def save_case_meta(case_slug: str, meta: dict):
    d = case_dir(meta.get("name", case_slug))
    d.mkdir(parents=True, exist_ok=True)
    (d / ".meta.json").write_text(json.dumps(meta, indent=2))


# ── Markdown builders ────────────────────────────────────────────────────────

def build_case_index_md(case_meta: dict) -> str:
    name = case_meta.get("name", "Unknown Case")
    lines = [
        header(f"Case: {name}", {**case_meta, "type": "case"}),
        f"> **Status:** {case_meta.get('status', 'active').upper()}",
        f"> **Created:** {case_meta.get('created', '?')}",
        f"> **Tags:** {', '.join(case_meta.get('tags', []))}",
        "",
        "## Summary",
        "",
        case_meta.get("summary", "_No summary yet._"),
        "",
        "## Targets",
        "",
    ]

    for t in case_meta.get("targets", []):
        lines.append(f"- {wikilink(f'targets/{slug(t)}/index')} — {t}")

    lines += [
        "",
        "## Timeline",
        "",
    ]

    events = sorted(case_meta.get("timeline", []), key=lambda e: e.get("date", ""))
    if events:
        for e in events:
            lines.append(f"### {e['date']} — {e['title']}")
            lines.append(f"{e.get('detail', '')}")
            if e.get("target"):
                lines.append(f"_Target: {wikilink(e['target'])}_")
            lines.append("")
    else:
        lines.append("_No events logged yet._")

    lines += [
        "",
        "## Notes",
        "",
        case_meta.get("notes", "_No notes._"),
        "",
        "---",
        f"_Last updated: {now()}_",
    ]
    return "\n".join(lines)


def write_case_files(case_name: str, case_meta: dict):
    d = case_dir(case_name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.md").write_text(build_case_index_md(case_meta))
    save_case_meta(case_name, case_meta)
    rebuild_cases_index()


def rebuild_cases_index():
    cases = list_cases()
    lines = [
        "# Cases & Operations",
        "",
        f"> Last updated: {now()}",
        "",
        "| Case | Status | Targets | Created |",
        "|------|--------|---------|---------|",
    ]
    for c in cases:
        meta = load_case_meta(c)
        name = meta.get("name", c)
        status = meta.get("status", "?")
        n_targets = len(meta.get("targets", []))
        created = meta.get("created", "?")
        lines.append(f"| {wikilink(f'cases/{c}/index')} | {status} | {n_targets} | {created} |")

    out = BASE_DIR / "CASES.md"
    out.write_text("\n".join(lines))
