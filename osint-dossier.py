#!/usr/bin/env python3
"""
osint-dossier — OSINT target profiler with Obsidian graph view output
"""

import os
import json
import subprocess
import datetime
import re
import sys
from pathlib import Path

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt, Confirm
    from rich.text import Text
    from rich import print as rprint
    from rich.columns import Columns
    from rich.rule import Rule
    import questionary
    RICH = True
except ImportError:
    RICH = False
    print("Run: pip install rich questionary")
    print("Then re-run this script.\n")
    sys.exit(1)

console = Console()

# ── Config ────────────────────────────────────────────────────────────────────

BASE_DIR = Path.home() / "osint-dossier"
TARGETS_DIR = BASE_DIR / "targets"
INDEX_FILE = BASE_DIR / "INDEX.md"

RELATIONSHIP_TYPES = [
    "colleague", "associate", "family", "friend",
    "employer", "employee", "alias", "linked-to"
]

SOCIAL_PLATFORMS = [
    "LinkedIn", "GitHub", "Twitter/X", "Instagram",
    "Facebook", "Reddit", "HackerNews", "Keybase",
    "Telegram", "Discord", "YouTube", "TikTok", "Other"
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

def target_dir(target_name: str) -> Path:
    return TARGETS_DIR / slug(target_name)

def ensure_dirs():
    TARGETS_DIR.mkdir(parents=True, exist_ok=True)

def load_meta(target_name: str) -> dict:
    meta_file = target_dir(target_name) / ".meta.json"
    if meta_file.exists():
        return json.loads(meta_file.read_text())
    return {}

def save_meta(target_name: str, meta: dict):
    meta_file = target_dir(target_name) / ".meta.json"
    meta_file.write_text(json.dumps(meta, indent=2))

def list_targets() -> list[str]:
    if not TARGETS_DIR.exists():
        return []
    return [d.name for d in sorted(TARGETS_DIR.iterdir()) if d.is_dir()]

def wikilink(name: str) -> str:
    return f"[[{name}]]"

def append_to_file(path: Path, content: str):
    with open(path, "a") as f:
        f.write(content + "\n")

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

# ── Markdown Builders ─────────────────────────────────────────────────────────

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
            lines.append(f"- {wikilink(r['target'])} — _{r['type']}_")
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
            f"| `{e['email']}` | {e.get('source','?')} | {verified} | {e.get('notes','')} |"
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
            f"| `{d['domain']}` | {d.get('type','domain')} | {d.get('source','?')} | {d.get('notes','')} |"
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
            f"| {s['platform']} | `{s.get('username','')}` | {url_md} | {s.get('notes','')} |"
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
            f"| **{b['name']}** | {b.get('date','?')} | {b.get('data_types','?')} | {b.get('source','manual')} |"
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
        "## Relationship Map",
        "",
        "| Person | Relationship | Notes |",
        "|--------|-------------|-------|",
    ]
    for r in meta.get("relationships", []):
        lines.append(
            f"| {wikilink(r['target'])} | _{r['type']}_ | {r.get('notes','')} |"
        )
    lines += [
        "",
        "## Back-links",
        f"- {wikilink(target_name)}",
        "",
        "> Tip: Open Obsidian Graph View to visualise these connections.",
    ]
    return "\n".join(lines)

# ── File Writer ───────────────────────────────────────────────────────────────

def write_all_files(target_name: str, meta: dict):
    d = target_dir(target_name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "raw").mkdir(exist_ok=True)

    files = {
        "index.md":         build_index_md(target_name, meta),
        "emails.md":        build_emails_md(target_name, meta),
        "domains.md":       build_domains_md(target_name, meta),
        "social.md":        build_social_md(target_name, meta),
        "breaches.md":      build_breaches_md(target_name, meta),
        "notes.md":         build_notes_md(target_name, meta),
        "relationships.md": build_relationships_md(target_name, meta),
    }

    for filename, content in files.items():
        (d / filename).write_text(content)

    save_meta(target_name, meta)
    rebuild_global_index()

def rebuild_global_index():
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
        name = meta.get("name", t)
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

# ── Tool Runners ──────────────────────────────────────────────────────────────

def run_theharvester(target_name: str, domain: str, meta: dict):
    console.print(f"\n[cyan]Running theHarvester on {domain}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    out_file = raw_dir / f"harvester-{slug(domain)}"

    cmd = ["theHarvester", "-d", domain, "-b", "all", "-f", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]\n")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        output = result.stdout

        emails_found = re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", output)
        subdomains_found = re.findall(r"(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}", output)
        subdomains_found = [s for s in subdomains_found if domain in s and s != domain]

        existing_emails = {e["email"] for e in meta.get("emails", [])}
        for e in set(emails_found):
            if e not in existing_emails:
                meta.setdefault("emails", []).append({
                    "email": e,
                    "source": "theHarvester",
                    "verified": False,
                    "notes": f"Found {now()}"
                })

        existing_domains = {d["domain"] for d in meta.get("domains", [])}
        for s in set(subdomains_found):
            if s not in existing_domains:
                meta.setdefault("domains", []).append({
                    "domain": s,
                    "type": "subdomain",
                    "source": "theHarvester",
                    "notes": f"Found {now()}"
                })

        console.print(f"[green]Found {len(set(emails_found))} emails, {len(set(subdomains_found))} subdomains[/green]")
        (raw_dir / f"harvester-{slug(domain)}.txt").write_text(output)

    except FileNotFoundError:
        console.print("[red]theHarvester not found. Is it installed and in PATH?[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]theHarvester timed out after 120s[/yellow]")

    return meta

def run_mosint(target_name: str, email: str, meta: dict):
    console.print(f"\n[cyan]Running mosint on {email}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    out_file = raw_dir / f"mosint-{slug(email)}.json"

    cmd = ["mosint", email, "-o", str(out_file), "-s"]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]\n")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        if out_file.exists():
            try:
                data = json.loads(out_file.read_text())
                for breach in data.get("breaches", []):
                    meta.setdefault("breaches", []).append({
                        "name": breach.get("Name", breach) if isinstance(breach, dict) else str(breach),
                        "date": breach.get("BreachDate", "?") if isinstance(breach, dict) else "?",
                        "data_types": ", ".join(breach.get("DataClasses", [])) if isinstance(breach, dict) else "?",
                        "source": "mosint"
                    })
                console.print("[green]mosint complete — results saved[/green]")
            except json.JSONDecodeError:
                console.print("[yellow]Could not parse mosint JSON output[/yellow]")
        else:
            console.print(result.stdout)
            console.print("[green]mosint complete[/green]")

    except FileNotFoundError:
        console.print("[red]mosint not found. Is it installed and in PATH?[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]mosint timed out[/yellow]")

    return meta

# ── UI Menus ──────────────────────────────────────────────────────────────────

def banner():
    console.print(Panel.fit(
        "[bold cyan]  ██████╗ ███████╗██╗███╗   ██╗████████╗\n"
        " ██╔═══██╗██╔════╝██║████╗  ██║╚══██╔══╝\n"
        " ██║   ██║███████╗██║██╔██╗ ██║   ██║   \n"
        " ██║   ██║╚════██║██║██║╚██╗██║   ██║   \n"
        " ╚██████╔╝███████║██║██║ ╚████║   ██║   \n"
        "  ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝   ╚═╝  \n"
        "[/bold cyan][dim]        OSINT Dossier — Obsidian Edition[/dim]\n"
        f"[dim]        Vault: {BASE_DIR}[/dim]",
        border_style="cyan"
    ))

def menu_main():
    while True:
        console.print()
        console.rule("[bold cyan]Main Menu[/bold cyan]")

        targets = list_targets()
        target_count = f"({len(targets)} targets)"

        choice = questionary.select(
            "What would you like to do?",
            choices=[
                questionary.Choice("New target", "new"),
                questionary.Choice(f"Open target  {target_count}", "open"),
                questionary.Choice("View all relationships", "relationships"),
                questionary.Choice("Run tools on target", "tools"),
                questionary.Choice("Summary dashboard", "dashboard"),
                questionary.Choice("Quit", "quit"),
            ]
        ).ask()

        if choice == "new":
            menu_new_target()
        elif choice == "open":
            menu_open_target()
        elif choice == "relationships":
            menu_relationships()
        elif choice == "tools":
            menu_run_tools()
        elif choice == "dashboard":
            menu_dashboard()
        elif choice == "quit":
            console.print("\n[cyan]Goodbye. Stay ethical.[/cyan]\n")
            break

def menu_new_target():
    console.print()
    console.rule("[bold green]New Target[/bold green]")

    name = Prompt.ask("Target full name")
    if not name:
        return

    ttype = questionary.select(
        "Target type:",
        choices=["person", "organisation", "domain", "email"]
    ).ask()

    summary = Prompt.ask("Brief summary (optional)", default="")

    meta = {
        "name": name,
        "type": ttype,
        "created": now(),
        "summary": summary,
        "facts": {},
        "emails": [],
        "domains": [],
        "social": [],
        "breaches": [],
        "notes": [],
        "relationships": [],
        "tags": [ttype, "osint"],
    }

    if ttype == "person":
        if Confirm.ask("Add known details now?", default=True):
            for field in ["Real name", "Age/DOB", "Location", "Employer", "Phone"]:
                val = Prompt.ask(f"  {field}", default="")
                if val:
                    meta["facts"][field] = val

    write_all_files(name, meta)
    console.print(f"\n[green]Target '{name}' created at {target_dir(name)}[/green]")
    console.print(f"[dim]Open in Obsidian: {target_dir(name) / 'index.md'}[/dim]")

    if Confirm.ask("\nAdd findings now?", default=True):
        menu_target_detail(name, meta)

def menu_open_target():
    targets = list_targets()
    if not targets:
        console.print("[yellow]No targets yet. Create one first.[/yellow]")
        return

    choice = questionary.select(
        "Select target:",
        choices=targets + ["Back"]
    ).ask()

    if choice == "Back":
        return

    meta = load_meta(choice)
    menu_target_detail(choice, meta)

def menu_target_detail(target_name: str, meta: dict):
    while True:
        console.print()
        console.rule(f"[bold cyan]{meta.get('name', target_name)}[/bold cyan]")

        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column(style="dim")
        table.add_column(style="cyan")
        table.add_row("Emails",        str(len(meta.get("emails", []))))
        table.add_row("Domains",       str(len(meta.get("domains", []))))
        table.add_row("Social",        str(len(meta.get("social", []))))
        table.add_row("Breaches",      str(len(meta.get("breaches", []))))
        table.add_row("Relationships", str(len(meta.get("relationships", []))))
        console.print(table)

        choice = questionary.select(
            "What would you like to add/edit?",
            choices=[
                questionary.Choice("Add email", "email"),
                questionary.Choice("Add domain/subdomain", "domain"),
                questionary.Choice("Add social media profile", "social"),
                questionary.Choice("Add breach", "breach"),
                questionary.Choice("Add relationship", "relationship"),
                questionary.Choice("Add note", "note"),
                questionary.Choice("Run theHarvester", "harvester"),
                questionary.Choice("Run mosint on email", "mosint"),
                questionary.Choice("Show all findings", "show"),
                questionary.Choice("Back", "back"),
            ]
        ).ask()

        if choice == "email":
            meta = add_email(target_name, meta)
        elif choice == "domain":
            meta = add_domain(target_name, meta)
        elif choice == "social":
            meta = add_social(target_name, meta)
        elif choice == "breach":
            meta = add_breach(target_name, meta)
        elif choice == "relationship":
            meta = add_relationship(target_name, meta)
        elif choice == "note":
            meta = add_note(target_name, meta)
        elif choice == "harvester":
            domain = Prompt.ask("Domain to scan")
            if domain:
                meta = run_theharvester(target_name, domain, meta)
                write_all_files(target_name, meta)
        elif choice == "mosint":
            emails = [e["email"] for e in meta.get("emails", [])]
            if not emails:
                email = Prompt.ask("Email to scan")
            else:
                email = questionary.select("Select email:", choices=emails).ask()
            if email:
                meta = run_mosint(target_name, email, meta)
                write_all_files(target_name, meta)
        elif choice == "show":
            show_findings(target_name, meta)
        elif choice == "back":
            break

# ── Add Finding Helpers ───────────────────────────────────────────────────────

def add_email(target_name: str, meta: dict) -> dict:
    console.print()
    email = Prompt.ask("Email address")
    if not email:
        return meta
    source = Prompt.ask("Source (e.g. Google, LinkedIn, theHarvester)", default="manual")
    verified = Confirm.ask("Verified?", default=False)
    notes = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("emails", []).append({
        "email": email,
        "source": source,
        "verified": verified,
        "notes": notes,
        "added": now()
    })
    write_all_files(target_name, meta)
    console.print("[green]Email added[/green]")
    return meta

def add_domain(target_name: str, meta: dict) -> dict:
    console.print()
    domain = Prompt.ask("Domain or subdomain")
    if not domain:
        return meta
    dtype = questionary.select("Type:", choices=["domain", "subdomain", "ip"]).ask()
    source = Prompt.ask("Source", default="manual")
    notes = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("domains", []).append({
        "domain": domain,
        "type": dtype,
        "source": source,
        "notes": notes,
        "added": now()
    })
    write_all_files(target_name, meta)
    console.print("[green]Domain added[/green]")
    return meta

def add_social(target_name: str, meta: dict) -> dict:
    console.print()
    platform = questionary.select("Platform:", choices=SOCIAL_PLATFORMS).ask()
    username = Prompt.ask("Username")
    if not username:
        return meta
    url = Prompt.ask("URL (optional)", default="")
    notes = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("social", []).append({
        "platform": platform,
        "username": username,
        "url": url,
        "notes": notes,
        "added": now()
    })
    write_all_files(target_name, meta)
    console.print("[green]Social profile added[/green]")
    return meta

def add_breach(target_name: str, meta: dict) -> dict:
    console.print()
    name = Prompt.ask("Breach name (e.g. LinkedIn 2021)")
    if not name:
        return meta
    date = Prompt.ask("Breach date (optional)", default="?")
    data_types = Prompt.ask("Data types (e.g. emails, passwords, phone)", default="?")
    source = Prompt.ask("Source (e.g. HIBP, manual)", default="manual")

    meta.setdefault("breaches", []).append({
        "name": name,
        "date": date,
        "data_types": data_types,
        "source": source,
        "added": now()
    })
    write_all_files(target_name, meta)
    console.print("[green]Breach added[/green]")
    return meta

def add_relationship(target_name: str, meta: dict) -> dict:
    console.print()

    all_targets = list_targets()
    other_targets = [t for t in all_targets if t != slug(meta.get("name", target_name))]

    if other_targets and Confirm.ask("Link to existing target?", default=True):
        linked = questionary.select("Select target:", choices=other_targets).ask()
    else:
        linked = Prompt.ask("Person/entity name")

    if not linked:
        return meta

    rel_type = questionary.select("Relationship type:", choices=RELATIONSHIP_TYPES).ask()
    notes = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("relationships", []).append({
        "target": linked,
        "type": rel_type,
        "notes": notes,
        "added": now()
    })

    if linked in all_targets:
        other_meta = load_meta(linked)
        other_meta.setdefault("relationships", []).append({
            "target": slug(meta.get("name", target_name)),
            "type": rel_type,
            "notes": f"Auto-linked from {meta.get('name', target_name)}",
            "added": now()
        })
        write_all_files(linked, other_meta)
        console.print(f"[dim]Back-link added to {linked}[/dim]")

    write_all_files(target_name, meta)
    console.print("[green]Relationship added — both nodes linked in Obsidian[/green]")
    return meta

def add_note(target_name: str, meta: dict) -> dict:
    console.print()
    content = Prompt.ask("Note")
    if not content:
        return meta

    meta.setdefault("notes", []).append({
        "date": now(),
        "content": content
    })
    write_all_files(target_name, meta)
    console.print("[green]Note added[/green]")
    return meta

# ── Show / Dashboard ──────────────────────────────────────────────────────────

def show_findings(target_name: str, meta: dict):
    console.print()
    console.rule(f"[bold]{meta.get('name', target_name)} — All Findings[/bold]")

    sections = [
        ("Emails",        meta.get("emails", []),        ["email", "source", "verified"]),
        ("Domains",       meta.get("domains", []),       ["domain", "type", "source"]),
        ("Social",        meta.get("social", []),        ["platform", "username", "url"]),
        ("Breaches",      meta.get("breaches", []),      ["name", "date", "data_types"]),
        ("Relationships", meta.get("relationships", []), ["target", "type", "notes"]),
    ]

    for title, items, fields in sections:
        if items:
            t = Table(title=title, show_header=True, header_style="bold cyan")
            for f in fields:
                t.add_column(f.title())
            for item in items:
                t.add_row(*[str(item.get(f, "")) for f in fields])
            console.print(t)
            console.print()

    notes = meta.get("notes", [])
    if notes:
        console.print("[bold]Notes[/bold]")
        for n in notes:
            console.print(f"  [dim]{n['date']}[/dim] — {n['content']}")

def menu_relationships():
    targets = list_targets()
    if not targets:
        console.print("[yellow]No targets yet.[/yellow]")
        return

    console.print()
    console.rule("[bold cyan]All Relationships[/bold cyan]")

    for t in targets:
        meta = load_meta(t)
        rels = meta.get("relationships", [])
        if rels:
            console.print(f"\n[bold]{meta.get('name', t)}[/bold]")
            for r in rels:
                console.print(f"  -- [cyan]{r['target']}[/cyan] [dim]({r['type']})[/dim]")

def menu_dashboard():
    targets = list_targets()
    console.print()
    console.rule("[bold cyan]Dashboard[/bold cyan]")

    t = Table(show_header=True, header_style="bold cyan")
    t.add_column("Target")
    t.add_column("Type")
    t.add_column("Emails",        justify="right")
    t.add_column("Domains",       justify="right")
    t.add_column("Social",        justify="right")
    t.add_column("Breaches",      justify="right")
    t.add_column("Relationships", justify="right")

    for target in targets:
        meta = load_meta(target)
        t.add_row(
            meta.get("name", target),
            meta.get("type", "?"),
            str(len(meta.get("emails", []))),
            str(len(meta.get("domains", []))),
            str(len(meta.get("social", []))),
            str(len(meta.get("breaches", []))),
            str(len(meta.get("relationships", []))),
        )

    console.print(t)
    console.print(f"\n[dim]Vault location: {BASE_DIR}[/dim]")

def menu_run_tools():
    targets = list_targets()
    if not targets:
        console.print("[yellow]No targets yet. Create one first.[/yellow]")
        return

    target_name = questionary.select("Select target:", choices=targets).ask()
    if not target_name:
        return

    meta = load_meta(target_name)
    tool = questionary.select(
        "Select tool:",
        choices=[
            "theHarvester — domain recon",
            "mosint — email OSINT",
            "Back"
        ]
    ).ask()

    if "theHarvester" in tool:
        domain = Prompt.ask("Domain to scan")
        if domain:
            meta = run_theharvester(target_name, domain, meta)
            write_all_files(target_name, meta)
    elif "mosint" in tool:
        emails = [e["email"] for e in meta.get("emails", [])]
        if not emails:
            email = Prompt.ask("Email to scan")
        else:
            email = questionary.select("Select email:", choices=emails).ask()
        if email:
            meta = run_mosint(target_name, email, meta)
            write_all_files(target_name, meta)

# ── Entry Point ───────────────────────────────────────────────────────────────

def main():
    ensure_dirs()
    banner()
    console.print(f"[dim]Vault: {BASE_DIR}[/dim]")
    console.print(f"[dim]Open {BASE_DIR} as an Obsidian vault to use graph view[/dim]\n")
    menu_main()

if __name__ == "__main__":
    main()