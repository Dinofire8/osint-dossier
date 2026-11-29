"""
markdown.py — builds all Obsidian markdown files for a target
"""

from modules.helpers import slug, now, wikilink, header, target_dir
from modules.config import INDEX_FILE
from modules.meta import list_targets, load_meta


def build_index_md(target_name: str, meta: dict) -> str:
    lines = [
        header(target_name, meta),
        f"> OSINT Dossier — {meta.get('type', 'person').title()}",
        f"> Created: {meta.get('created', now())}",
        "",
        "## Summary",
        "",
        meta.get("summary", "_No summary yet. Add one via the tool._"),
        "",
        "## Key Facts",
        "",
    ]

    facts = meta.get("facts", {})
    if facts:
        for k, v in facts.items():
            lines.append(f"- **{k}**: {v}")
    else:
        lines.append("_No facts recorded yet._")

    # ── Emails ────────────────────────────────────────────────────────────────
    lines += [
        "", "## Emails", "",
        "| Email | Source | Verified | Notes |",
        "|-------|--------|----------|-------|",
    ]
    emails = meta.get("emails", [])
    if emails:
        for e in emails:
            verified = "yes" if e.get("verified") else "unconfirmed"
            lines.append(
                f"| `{e['email']}` | {e.get('source', '?')} | {verified} | {e.get('notes', '')} |"
            )
    else:
        lines.append("_No emails recorded yet._")

    # ── Domains ───────────────────────────────────────────────────────────────
    lines += [
        "", "## Domains & Infrastructure", "",
        "| Domain | Type | Source | Notes |",
        "|--------|------|--------|-------|",
    ]
    domains = meta.get("domains", [])
    if domains:
        for d in domains:
            lines.append(
                f"| `{d['domain']}` | {d.get('type', 'domain')} | {d.get('source', '?')} | {d.get('notes', '')} |"
            )
    else:
        lines.append("_No domains recorded yet._")

    # ── Social Media ──────────────────────────────────────────────────────────
    lines += [
        "", "## Social Media", "",
        "| Platform | Username | URL | Notes |",
        "|----------|----------|-----|-------|",
    ]
    social = meta.get("social", [])
    if social:
        for s in social:
            url = s.get("url", "")
            url_md = f"[link]({url})" if url else ""
            lines.append(
                f"| {s['platform']} | `{s.get('username', '')}` | {url_md} | {s.get('notes', '')} |"
            )
    else:
        lines.append("_No social profiles recorded yet._")

    # ── Aliases ───────────────────────────────────────────────────────────────
    lines += [
        "", "## Aliases & Usernames", "",
        "| Alias | Context | Platform | Confidence | Source |",
        "|-------|---------|----------|------------|--------|",
    ]
    aliases = meta.get("aliases", [])
    if aliases:
        for a in aliases:
            # a link inside backticks renders as literal text, so only code-format bare aliases
            alias_str = f"[{a['alias']}]({a['url']})" if a.get("url") else f"`{a['alias']}`"
            lines.append(
                f"| {alias_str} | {a.get('context','?')} | {a.get('platform','')} | {a.get('confidence','?')} | {a.get('source','?')} |"
            )
    else:
        lines.append("_No aliases recorded yet._")

    # ── Known Addresses ───────────────────────────────────────────────────────
    lines += ["", "## Known Addresses", ""]
    addrs = meta.get("addresses", [])
    if addrs:
        for a in addrs:
            lines += [
                f"### {a.get('type','?').title()} — {a['address']}",
                f"- **Period:** {a.get('date_from','?')} → {a.get('date_to','?')}",
                f"- **Confidence:** {a.get('confidence','?')}",
                f"- **Source:** {a.get('source','?')}",
            ]
            if a.get("notes"):
                lines.append(f"- **Notes:** {a['notes']}")
            lines.append("")
    else:
        lines.append("_No addresses recorded yet._")

    # ── Physical Description ──────────────────────────────────────────────────
    lines += ["", "## Physical Description", ""]
    p = meta.get("physical", {})
    if p:
        field_labels = [
            ("height", "Height"), ("build", "Build"), ("hair", "Hair"),
            ("eyes", "Eyes"), ("marks", "Distinguishing Marks"),
            ("last_seen_wearing", "Last Seen Wearing"),
            ("source", "Source"), ("notes", "Notes"),
        ]
        for key, label in field_labels:
            if p.get(key):
                lines.append(f"- **{label}:** {p[key]}")
        lines += ["", f"_Updated: {p.get('updated', '?')}_"]
    else:
        lines.append("_No physical description recorded yet._")

    # ── Vehicles ──────────────────────────────────────────────────────────────
    lines += ["", "## Vehicles", ""]
    vehicles = meta.get("vehicles", [])
    if vehicles:
        for v in vehicles:
            plate = v.get("plate", "?")
            desc = " ".join(filter(None, [v.get("year"), v.get("colour"), v.get("make"), v.get("model")]))
            lines += [
                f"### {plate} — {desc}",
                f"- **Type:** {v.get('type','?')}",
                f"- **Registered to:** {v.get('registered_to') or 'Unknown'}",
                f"- **Confidence:** {v.get('confidence','?')}",
                f"- **Source:** {v.get('source','?')}",
            ]
            if v.get("notes"):
                lines.append(f"- **Notes:** {v['notes']}")
            lines.append("")
    else:
        lines.append("_No vehicles recorded yet._")

    # ── Data Breaches ─────────────────────────────────────────────────────────
    lines += [
        "", "## Data Breaches", "",
        "| Breach | Date | Data Types | Source |",
        "|--------|------|------------|--------|",
    ]
    breaches = meta.get("breaches", [])
    if breaches:
        for b in breaches:
            lines.append(
                f"| **{b['name']}** | {b.get('date', '?')} | {b.get('data_types', '?')} | {b.get('source', 'manual')} |"
            )
    else:
        lines.append("_No breaches recorded yet._")

    # ── Timeline ──────────────────────────────────────────────────────────────
    lines += ["", "## Timeline", ""]
    events = sorted(meta.get("timeline", []), key=lambda e: e.get("date", ""))
    if events:
        for e in events:
            lines += [f"### {e['date']} — {e['title']}", ""]
            if e.get("detail"):
                lines.append(f"{e['detail']}")
                lines.append("")
            lines.append(f"_Source: {e.get('source','?')} — Logged: {e.get('added','?')}_")
            lines.append("")
    else:
        lines.append("_No events logged yet._")

    # ── Relationships ─────────────────────────────────────────────────────────
    lines += [
        "", "## Relationships", "",
        "> Tip: Open the canvas file or Graph View to visualise connections.", "",
    ]
    rels = meta.get("relationships", [])
    if not rels:
        lines.append("_No relationships mapped yet._")
    else:
        for r in rels:
            rp = r.get("person", {})
            name = rp.get("name", r.get("target", "Unknown"))
            rel_type = r.get("type", "?")
            lines += [f"### {name} — _{rel_type}_", ""]

            rfacts = rp.get("facts", {})
            if rfacts:
                for k, v in rfacts.items():
                    lines.append(f"- **{k}**: {v}")
                lines.append("")

            remails = rp.get("emails", [])
            if remails:
                lines.append("**Emails:**")
                for e in remails:
                    lines.append(f"- `{e['email']}`")
                lines.append("")

            rsocial = rp.get("social", [])
            if rsocial:
                lines.append("**Social:**")
                for s in rsocial:
                    url_part = f" — [{s['url']}]({s['url']})" if s.get("url") else ""
                    lines.append(f"- {s['platform']}: @{s.get('username', '')}{url_part}")
                lines.append("")

            if rp.get("notes"):
                lines.append(f"**Notes:** {rp['notes']}")
                lines.append("")

            lines.append(f"_Added: {r.get('added', '?')}_")
            lines.append("")
            lines.append("---")
            lines.append("")

    # ── Notes ─────────────────────────────────────────────────────────────────
    lines += ["", "## Notes", ""]
    notes = meta.get("notes", [])
    if notes:
        for n in notes:
            lines.append(f"### {n['date']}")
            lines.append(f"{n['content']}")
            lines.append("")
    else:
        lines.append("_No notes recorded yet._")

    lines += ["", "---", f"_Last updated: {now()}_"]
    return "\n".join(lines)


def write_all_files(target_name: str, meta: dict):
    """Write the consolidated markdown file and metadata for a target."""
    d = target_dir(target_name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "raw").mkdir(exist_ok=True)

    # Title uses the human name; the folder is always the slug, whichever
    # of the two the caller passed in
    (d / "index.md").write_text(build_index_md(meta.get("name") or target_name, meta))

    from modules.meta import save_meta
    from modules.canvas_gen import generate_target_canvas, generate_global_canvas
    save_meta(target_name, meta)
    generate_target_canvas(target_name, meta)
    generate_global_canvas()
    rebuild_global_index()


def rebuild_global_index():
    """Rebuild the master INDEX.md across all targets."""
    targets = list_targets()
    lines = [
        "# OSINT Dossier — Master Index",
        "",
        f"> Last updated: {now()}",
        "",
        "## Targets",
        "",
        "| Target | Type | Created | Notes |",
        "|--------|------|---------|-------|",
    ]
    for t in targets:
        meta = load_meta(t)
        ttype = meta.get("type", "person")
        created = meta.get("created", "?")
        summary = meta.get("summary", "")[:60]
        lines.append(f"| {wikilink(t + '/index')} | {ttype} | {created} | {summary} |")

    lines += ["", "## All Entities", ""]

    all_emails = set()
    all_domains = set()
    for t in targets:
        meta = load_meta(t)
        for e in meta.get("emails", []):
            all_emails.add(e["email"])
        for d in meta.get("domains", []):
            all_domains.add(d["domain"])

    if all_emails:
        lines.append("### All Emails")
        for e in sorted(all_emails):
            lines.append(f"- `{e}`")
        lines.append("")

    if all_domains:
        lines.append("### All Domains")
        for d in sorted(all_domains):
            lines.append(f"- `{d}`")
        lines.append("")

    INDEX_FILE.write_text("\n".join(lines))
