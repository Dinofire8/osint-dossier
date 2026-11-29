"""
markdown.py — builds all Obsidian markdown files for a target
"""

from modules.helpers import slug, now, wikilink, header, target_dir
from modules.config import INDEX_FILE
from modules.meta import list_targets, load_meta


def build_index_md(target_name: str, meta: dict) -> str:
    s = slug(target_name)
    lines = [
        header(target_name, meta),
        f"> OSINT Dossier — {meta.get('type', 'person').title()}",
        f"> Created: {meta.get('created', now())}",
        "",
        "## Linked Notes",
        "",
        f"- [[{s}/emails|Emails]]",
        f"- [[{s}/domains|Domains]]",
        f"- [[{s}/social|Social Media]]",
        f"- [[{s}/aliases|Aliases & Usernames]]",
        f"- [[{s}/addresses|Known Addresses]]",
        f"- [[{s}/physical|Physical Description & Vehicles]]",
        f"- [[{s}/timeline|Timeline]]",
        f"- [[{s}/breaches|Breaches]]",
        f"- [[{s}/notes|Notes]]",
        f"- [[{s}/relationships|Relationships]]",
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

    lines += ["", "## Relationships", ""]
    rels = meta.get("relationships", [])
    if rels:
        for r in rels:
            p = r.get("person", {})
            name = p.get("name", r.get("target", "Unknown"))
            lines.append(f"- **{name}** — _{r.get('type', '?')}_")
    else:
        lines.append("_No relationships mapped yet._")

    lines += ["", "---", f"_Last updated: {now()}_"]
    return "\n".join(lines)


def build_emails_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Emails", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Email Addresses",
        "",
        "| Email | Source | Verified | Notes |",
        "|-------|--------|----------|-------|",
    ]
    for e in meta.get("emails", []):
        verified = "yes" if e.get("verified") else "unconfirmed"
        lines.append(
            f"| `{e['email']}` | {e.get('source', '?')} | {verified} | {e.get('notes', '')} |"
        )
    lines += [
        "",
        "## Related",
        f"- {wikilink(target_name)}",
        f"- [[{slug(target_name)}/breaches|Breaches]]",
    ]
    return "\n".join(lines)


def build_domains_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Domains", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Domains & Subdomains",
        "",
        "| Domain | Type | Source | Notes |",
        "|--------|------|--------|-------|",
    ]
    for d in meta.get("domains", []):
        lines.append(
            f"| `{d['domain']}` | {d.get('type', 'domain')} | {d.get('source', '?')} | {d.get('notes', '')} |"
        )
    lines += [
        "",
        "## Related",
        f"- {wikilink(target_name)}",
        f"- [[{slug(target_name)}/emails|Emails]]",
    ]
    return "\n".join(lines)


def build_social_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Social Media", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Social Media Profiles",
        "",
        "| Platform | Username | URL | Notes |",
        "|----------|----------|-----|-------|",
    ]
    for s in meta.get("social", []):
        url = s.get("url", "")
        url_md = f"[link]({url})" if url else ""
        lines.append(
            f"| {s['platform']} | `{s.get('username', '')}` | {url_md} | {s.get('notes', '')} |"
        )
    lines += [
        "",
        "## Related",
        f"- {wikilink(target_name)}",
    ]
    return "\n".join(lines)


def build_breaches_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Breaches", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Data Breaches",
        "",
        "| Breach | Date | Data Types | Source |",
        "|--------|------|------------|--------|",
    ]
    for b in meta.get("breaches", []):
        lines.append(
            f"| **{b['name']}** | {b.get('date', '?')} | {b.get('data_types', '?')} | {b.get('source', 'manual')} |"
        )
    lines += [
        "",
        "## Related",
        f"- {wikilink(target_name)}",
        f"- [[{slug(target_name)}/emails|Emails]]",
        "",
        "> Breach data sourced from HIBP, Dehashed, and public breach notifications.",
    ]
    return "\n".join(lines)


def build_notes_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Notes", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Investigation Notes",
        "",
    ]
    for n in meta.get("notes", []):
        lines.append(f"### {n['date']}")
        lines.append(f"{n['content']}")
        lines.append("")
    lines += ["---", f"_Last updated: {now()}_"]
    return "\n".join(lines)


def build_relationships_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Relationships", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Network",
        "",
        "> Tip: Open the canvas file or Graph View to visualise connections.",
        "",
    ]

    rels = meta.get("relationships", [])
    if not rels:
        lines.append("_No relationships mapped yet._")
    else:
        for r in rels:
            p = r.get("person", {})
            name = p.get("name", r.get("target", "Unknown"))
            rel_type = r.get("type", "?")

            lines += [f"### {name} — _{rel_type}_", ""]

            facts = p.get("facts", {})
            if facts:
                for k, v in facts.items():
                    lines.append(f"- **{k}**: {v}")
                lines.append("")

            emails = p.get("emails", [])
            if emails:
                lines.append("**Emails:**")
                for e in emails:
                    lines.append(f"- `{e['email']}`")
                lines.append("")

            social = p.get("social", [])
            if social:
                lines.append("**Social:**")
                for s in social:
                    url_part = f" — [{s['url']}]({s['url']})" if s.get("url") else ""
                    lines.append(f"- {s['platform']}: @{s.get('username', '')}{url_part}")
                lines.append("")

            if p.get("notes"):
                lines.append(f"**Notes:** {p['notes']}")
                lines.append("")

            lines.append(f"_Added: {r.get('added', '?')}_")
            lines.append("")
            lines.append("---")
            lines.append("")

    return "\n".join(lines)


def build_aliases_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Aliases & Usernames", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Known Aliases",
        "",
        "| Alias | Context | Platform | Confidence | Source |",
        "|-------|---------|----------|------------|--------|",
    ]
    for a in meta.get("aliases", []):
        # a link inside backticks renders as literal text, so only code-format bare aliases
        alias_str = f"[{a['alias']}]({a['url']})" if a.get("url") else f"`{a['alias']}`"
        lines.append(
            f"| {alias_str} | {a.get('context','?')} | {a.get('platform','')} | {a.get('confidence','?')} | {a.get('source','?')} |"
        )
    if not meta.get("aliases"):
        lines.append("_No aliases recorded yet._")
    lines += ["", f"- {wikilink(target_name)}"]
    return "\n".join(lines)


def build_addresses_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Known Addresses", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Address History",
        "",
    ]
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
    lines += ["", f"- {wikilink(target_name)}"]
    return "\n".join(lines)


def build_physical_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Physical Description", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Physical Description",
        "",
    ]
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

    vehicles = meta.get("vehicles", [])
    lines += ["", "## Vehicles", ""]
    if vehicles:
        for v in vehicles:
            plate = v.get("plate", "?")
            desc  = " ".join(filter(None, [v.get("year"), v.get("colour"), v.get("make"), v.get("model")]))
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

    lines += ["", f"- {wikilink(target_name)}"]
    return "\n".join(lines)


def build_timeline_md(target_name: str, meta: dict) -> str:
    lines = [
        header(f"{target_name} — Timeline", meta),
        f"**Target:** {wikilink(target_name)}",
        "",
        "## Event Timeline",
        "",
    ]
    events = sorted(meta.get("timeline", []), key=lambda e: e.get("date", ""))
    if events:
        for e in events:
            lines += [
                f"### {e['date']} — {e['title']}",
                "",
            ]
            if e.get("detail"):
                lines.append(f"{e['detail']}")
                lines.append("")
            lines.append(f"_Source: {e.get('source','?')} — Logged: {e.get('added','?')}_")
            lines.append("")
    else:
        lines.append("_No events logged yet._")
    lines += ["", f"- {wikilink(target_name)}"]
    return "\n".join(lines)


def write_all_files(target_name: str, meta: dict):
    """Write all markdown files and metadata for a target."""
    d = target_dir(target_name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "raw").mkdir(exist_ok=True)

    # Titles use the human name; the folder is always the slug, whichever
    # of the two the caller passed in
    display = meta.get("name") or target_name
    files = {
        "index.md":         build_index_md(display, meta),
        "emails.md":        build_emails_md(display, meta),
        "domains.md":       build_domains_md(display, meta),
        "social.md":        build_social_md(display, meta),
        "breaches.md":      build_breaches_md(display, meta),
        "notes.md":         build_notes_md(display, meta),
        "relationships.md": build_relationships_md(display, meta),
        "aliases.md":       build_aliases_md(display, meta),
        "addresses.md":     build_addresses_md(display, meta),
        "physical.md":      build_physical_md(display, meta),
        "timeline.md":      build_timeline_md(display, meta),
    }

    for filename, content in files.items():
        (d / filename).write_text(content)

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
