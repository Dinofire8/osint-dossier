"""
menus.py — TUI menus and display
"""

import sys
import questionary
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.columns import Columns
from rich.text import Text
from rich import box

from modules.config import BASE_DIR, TARGETS_DIR
from modules.helpers import now, target_dir, slug
from modules.meta import list_targets, list_target_names, load_meta
from modules.markdown import write_all_files
from modules.findings import (
    add_email, add_domain, add_social,
    add_breach, add_relationship, add_note,
    add_alias, add_address, add_vehicle,
    add_physical, add_timeline_event,
    sync_all_relationships,
    edit_delete_findings,
)
from modules.tools import run_theharvester, run_mosint, run_sherlock, run_h8mail, run_holehe, run_onionsearch, run_phoneintel

console = Console()

# ── Colour palette ───────────────────────────────────────────────────────────
C_PRIMARY   = "cyan"
C_SUCCESS   = "green"
C_WARN      = "yellow"
C_DANGER    = "red"
C_DIM       = "dim"
C_ACCENT    = "bright_cyan"


# ── Navigation helpers ───────────────────────────────────────────────────────
# Ctrl+C anywhere = go back / cancel
# q on any text prompt = go back

BACK_SENTINEL = "__BACK__"

def _select(prompt: str, choices: list, **kwargs):
    """questionary.select with Ctrl+C → back."""
    try:
        result = questionary.select(prompt, choices=choices, **kwargs).ask()
        return result
    except KeyboardInterrupt:
        return None


def _checkbox(prompt: str, choices: list, **kwargs):
    try:
        return questionary.checkbox(prompt, choices=choices, **kwargs).ask()
    except KeyboardInterrupt:
        return None


def _ask(prompt: str, default: str = "") -> str:
    """Rich Prompt.ask with Ctrl+C or 'q' → back (returns empty string)."""
    try:
        val = Prompt.ask(prompt, default=default)
        return "" if val.strip().lower() == "q" else val
    except KeyboardInterrupt:
        return ""


def _confirm(prompt: str, default: bool = True) -> bool:
    try:
        return Confirm.ask(prompt, default=default)
    except KeyboardInterrupt:
        return False


def _hint(text: str) -> str:
    """Append dim nav hint to a section prompt."""
    return f"{text}  [dim](ctrl+c to go back)[/dim]"


# ── Banner ───────────────────────────────────────────────────────────────────

def banner():
    art = (
        "[bold cyan]"
        "  ██████╗ ███████╗██╗███╗   ██╗████████╗\n"
        " ██╔═══██╗██╔════╝██║████╗  ██║╚══██╔══╝\n"
        " ██║   ██║███████╗██║██╔██╗ ██║   ██║   \n"
        " ██║   ██║╚════██║██║██║╚██╗██║   ██║   \n"
        " ╚██████╔╝███████║██║██║ ╚████║   ██║   \n"
        "  ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝   ╚═╝  \n"
        "[/bold cyan]"
        "[dim]         D O S S I E R  ·  O B S I D I A N[/dim]\n"
        f"[dim]         vault: {BASE_DIR}[/dim]"
    )
    console.print(Panel(art, border_style="cyan", padding=(0, 2)))
    console.print()


def _section(title: str, colour: str = C_PRIMARY):
    console.print()
    console.rule(f"[bold {colour}]{title}[/bold {colour}]")
    console.print()


def _badge(label: str, value: str, colour: str = C_PRIMARY) -> str:
    return f"[{colour}]{label}[/{colour}] [bold]{value}[/bold]"


# ── Target summary card ──────────────────────────────────────────────────────

def _target_card(meta: dict, target_name: str):
    name  = meta.get("name", target_name)
    ttype = meta.get("type", "person")
    facts = meta.get("facts", {})

    # Stat pills
    stats = [
        ("Emails",     len(meta.get("emails",        [])), C_ACCENT),
        ("Social",     len(meta.get("social",         [])), C_ACCENT),
        ("Aliases",    len(meta.get("aliases",        [])), C_ACCENT),
        ("Addresses",  len(meta.get("addresses",      [])), C_ACCENT),
        ("Vehicles",   len(meta.get("vehicles",       [])), C_ACCENT),
        ("Breaches",   len(meta.get("breaches",       [])), C_DANGER),
        ("Relations",  len(meta.get("relationships",  [])), "magenta"),
        ("Events",     len(meta.get("timeline",       [])), "yellow"),
    ]

    stat_line = "  ".join(
        f"[{c}]{v}[/{c}] [dim]{k}[/dim]" for k, v, c in stats
    )

    detail_parts = []
    if facts.get("Age"):
        detail_parts.append(f"Age {facts['Age']}")
    if facts.get("Location"):
        detail_parts.append(facts["Location"])
    if facts.get("Employer"):
        detail_parts.append(facts["Employer"])
    detail_line = "  ·  ".join(detail_parts) if detail_parts else ""

    lines = [
        f"[bold white]{name}[/bold white]  [dim]{ttype}[/dim]",
    ]
    if detail_line:
        lines.append(f"[dim]{detail_line}[/dim]")
    lines.append("")
    lines.append(stat_line)

    console.print(Panel("\n".join(lines), border_style="cyan", padding=(0, 2)))


# ── show_findings ────────────────────────────────────────────────────────────

def show_findings(target_name: str, meta: dict):
    _section(f"{meta.get('name', target_name)} — Full Profile", C_PRIMARY)

    # Emails
    emails = meta.get("emails", [])
    if emails:
        t = Table(title="✉  Emails", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Email",    style="cyan")
        t.add_column("Source",   style="dim")
        t.add_column("Verified", style="green")
        t.add_column("Notes",    style="dim")
        for e in emails:
            t.add_row(e["email"], e.get("source","?"),
                      "✓" if e.get("verified") else "—", e.get("notes",""))
        console.print(t)

    # Aliases
    aliases = meta.get("aliases", [])
    if aliases:
        t = Table(title="◈  Aliases & Usernames", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Alias",      style="cyan")
        t.add_column("Context",    style="dim")
        t.add_column("Platform",   style="dim")
        t.add_column("Confidence", style="yellow")
        for a in aliases:
            t.add_row(a["alias"], a.get("context","?"),
                      a.get("platform",""), a.get("confidence","?"))
        console.print(t)

    # Social
    social = meta.get("social", [])
    if social:
        t = Table(title="◉  Social Media", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Platform",  style="cyan")
        t.add_column("Username",  style="white")
        t.add_column("URL",       style="dim")
        t.add_column("Notes",     style="dim")
        for s in social:
            t.add_row(s["platform"], s.get("username","—"),
                      s.get("url",""), s.get("notes",""))
        console.print(t)

    # Physical
    p = meta.get("physical", {})
    if p:
        t = Table(title="◈  Physical Description", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Field", style="dim")
        t.add_column("Value", style="white")
        for k, label in [("height","Height"),("build","Build"),("hair","Hair"),
                         ("eyes","Eyes"),("marks","Marks"),("last_seen_wearing","Last Seen Wearing")]:
            if p.get(k):
                t.add_row(label, p[k])
        console.print(t)

    # Vehicles
    vehicles = meta.get("vehicles", [])
    if vehicles:
        t = Table(title="◈  Vehicles", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Plate",   style="cyan")
        t.add_column("Type",    style="dim")
        t.add_column("Details", style="white")
        t.add_column("Confidence", style="yellow")
        for v in vehicles:
            desc = " ".join(filter(None,[v.get("year"),v.get("colour"),v.get("make"),v.get("model")]))
            t.add_row(v["plate"], v.get("type","?"), desc, v.get("confidence","?"))
        console.print(t)

    # Addresses
    addresses = meta.get("addresses", [])
    if addresses:
        t = Table(title="◈  Addresses", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Address",    style="white")
        t.add_column("Type",       style="dim")
        t.add_column("Period",     style="dim")
        t.add_column("Confidence", style="yellow")
        for a in addresses:
            period = f"{a.get('date_from','?')} → {a.get('date_to','?')}"
            t.add_row(a["address"], a.get("type","?"), period, a.get("confidence","?"))
        console.print(t)

    # Domains
    domains = meta.get("domains", [])
    if domains:
        t = Table(title="◈  Domains", box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}")
        t.add_column("Domain", style="cyan")
        t.add_column("Type",   style="dim")
        t.add_column("Source", style="dim")
        for d in domains:
            t.add_row(d["domain"], d.get("type","?"), d.get("source","?"))
        console.print(t)

    # Breaches
    breaches = meta.get("breaches", [])
    if breaches:
        t = Table(title="⚠  Breaches", box=box.SIMPLE_HEAD, header_style=f"bold {C_DANGER}")
        t.add_column("Breach",     style="red")
        t.add_column("Date",       style="dim")
        t.add_column("Data Types", style="white")
        t.add_column("Source",     style="dim")
        for b in breaches:
            t.add_row(b["name"], b.get("date","?"),
                      b.get("data_types","?"), b.get("source","?"))
        console.print(t)

    # Relationships
    rels = meta.get("relationships", [])
    if rels:
        t = Table(title="◈  Relationships", box=box.SIMPLE_HEAD, header_style="bold magenta")
        t.add_column("Name",         style="white")
        t.add_column("Type",         style="magenta")
        t.add_column("Age",          style="dim")
        t.add_column("Location",     style="dim")
        t.add_column("Email",        style="cyan")
        for r in rels:
            p2 = r.get("person", {})
            facts2 = p2.get("facts", {})
            em = p2.get("emails", [])
            t.add_row(p2.get("name","?"), r.get("type","?"),
                      facts2.get("Age",""), facts2.get("Location",""),
                      em[0]["email"] if em else "")
        console.print(t)

    # Timeline
    events = meta.get("timeline", [])
    if events:
        t = Table(title="◈  Timeline", box=box.SIMPLE_HEAD, header_style="bold yellow")
        t.add_column("Date",   style="yellow")
        t.add_column("Event",  style="white")
        t.add_column("Detail", style="dim")
        for e in sorted(events, key=lambda x: x.get("date","")):
            t.add_row(e["date"], e["title"], e.get("detail",""))
        console.print(t)

    # Notes
    notes = meta.get("notes", [])
    if notes:
        console.print()
        console.print("[bold dim]Notes[/bold dim]")
        for n in notes:
            console.print(f"  [dim]{n['date']}[/dim]  {n['content']}")
    console.print()


# ── Main menu ────────────────────────────────────────────────────────────────

def menu_main():
    # Silently sync relationship snapshots on every launch
    try:
        sync_all_relationships()
    except Exception:
        pass

    while True:
        targets = list_targets()
        from modules.cases import list_cases
        cases   = list_cases()

        console.print(
            f"\n  [dim]targets:[/dim] [cyan]{len(targets)}[/cyan]"
            f"  [dim]cases:[/dim] [cyan]{len(cases)}[/cyan]"
            f"  [dim]vault:[/dim] [dim]{BASE_DIR}[/dim]"
        )
        console.rule("[bold cyan]Main Menu[/bold cyan]")

        choice = _select(
            "",
            choices=[
                questionary.Choice("  ＋  New target",                    "new"),
                questionary.Choice("  ▶  Open target",                    "open"),
                questionary.Choice("  ◈  Cases & operations",             "cases"),
                questionary.Choice("  ◉  View all relationships",         "relationships"),
                questionary.Choice("  ⚡  Run tools",                     "tools"),
                questionary.Choice("  ◎  Dashboard",                      "dashboard"),
                questionary.Choice("  ✕  Quit",                           "quit"),
            ]
        )

        if   choice == "new":           menu_new_target()
        elif choice == "open":          menu_open_target()
        elif choice == "cases":         menu_cases()
        elif choice == "relationships": menu_relationships()
        elif choice == "tools":         menu_run_tools()
        elif choice == "dashboard":     menu_dashboard()
        elif choice == "quit":
            console.print("\n[cyan]  Stay ethical. Stay legal.[/cyan]\n")
            break


# ── New target ───────────────────────────────────────────────────────────────

def menu_new_target():
    _section("New Target", C_SUCCESS)

    name = _ask("[cyan]Target name[/cyan]")
    if not name:
        return

    new_slug = slug(name)
    if not new_slug:
        console.print("[red]  Target name must contain at least one letter or number.[/red]")
        return

    if new_slug in list_targets():
        console.print(f"[yellow]  A target already exists at that name ([bold]{new_slug}[/bold]).[/yellow]")
        if not _confirm("  Overwrite it?", default=False):
            return

    ttype = _select(
        "Type:",
        choices=["person", "organisation", "domain", "email", "Back"]
    )
    if not ttype or ttype == "Back":
        return

    summary = _ask("Summary [dim](optional)[/dim]", default="")

    meta = {
        "name": name, "type": ttype, "created": now(),
        "summary": summary, "facts": {}, "emails": [], "domains": [],
        "social": [], "breaches": [], "notes": [], "relationships": [],
        "aliases": [], "addresses": [], "vehicles": [], "timeline": [],
        "tags": [ttype, "osint"],
    }

    if ttype == "person":
        if _confirm("Add known details now?", default=True):
            dob = _ask("  DOB [dim](YYYY-MM-DD)[/dim]", default="")
            if dob:
                meta["facts"]["DOB"] = dob
                try:
                    import datetime
                    birth = datetime.date.fromisoformat(dob)
                    today = datetime.date.today()
                    age   = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
                    meta["facts"]["Age"] = str(age)
                    console.print(f"  [dim]Age: {age}[/dim]")
                except ValueError:
                    age_val = _ask("  Age", default="")
                    if age_val:
                        meta["facts"]["Age"] = age_val
            else:
                age_val = _ask("  Age [dim](optional)[/dim]", default="")
                if age_val:
                    meta["facts"]["Age"] = age_val

            for field in ["Location", "Employer", "Phone"]:
                val = _ask(f"  {field} [dim](optional)[/dim]", default="")
                if val:
                    meta["facts"][field] = val

    write_all_files(name, meta)
    console.print(f"\n  [green]✓[/green] Target [bold]{name}[/bold] created")

    if _confirm("\n  Add findings now?", default=True):
        menu_target_detail(name, meta)


# ── Open target ──────────────────────────────────────────────────────────────

def menu_open_target():
    targets = list_targets()
    if not targets:
        console.print("[yellow]  No targets yet.[/yellow]")
        return

    names  = list_target_names()
    choice = _select("Select target:", choices=names + ["Back"])
    if not choice or choice == "Back":
        return

    name_map    = {load_meta(t).get("name", t): t for t in targets}
    target_slug = name_map.get(choice, choice)
    meta        = load_meta(target_slug)
    menu_target_detail(target_slug, meta)


# ── Target detail ────────────────────────────────────────────────────────────

def menu_target_detail(target_name: str, meta: dict):
    while True:
        # Always reload from disk so we see latest data
        meta = load_meta(target_name)
        console.print()
        _target_card(meta, target_name)

        choice = _select(
            "Section:",
            choices=[
                questionary.Choice("  ⚡  Run complete auto-scan", "autoscan"),
                questionary.Choice("  ◈  Identity",     "identity"),
                questionary.Choice("  ◉  Digital",       "digital"),
                questionary.Choice("  ◈  Physical",      "physical_menu"),
                questionary.Choice("  ◈  Intelligence",  "intel"),
                questionary.Choice("  ⚡  Run tools",    "tools_menu"),
                questionary.Choice("  ✎  Edit / delete", "edit"),
                questionary.Choice("  ▶  Show profile",  "show"),
                questionary.Choice("  ⬇  Export PDF",    "export"),
                questionary.Choice("  ←  Back",          "back"),
            ]
        )

        if   choice == "autoscan":      meta = _menu_auto_scan(target_name, meta)
        elif choice == "identity":      meta = _menu_identity(target_name, meta)
        elif choice == "digital":       meta = _menu_digital(target_name, meta)
        elif choice == "physical_menu": meta = _menu_physical(target_name, meta)
        elif choice == "intel":         meta = _menu_intel(target_name, meta)
        elif choice == "tools_menu":    meta = _menu_tools(target_name, meta)
        elif choice == "edit":          meta = edit_delete_findings(target_name, meta)
        elif choice == "show":          show_findings(target_name, meta)
        elif choice == "export":        _export_pdf(target_name, meta)
        elif choice == "back":          break


def _export_pdf(target_name: str, meta: dict):
    from modules.report import generate_dossier_pdf
    console.print()
    console.print(f"  [dim]Generating dossier PDF...[/dim]")
    try:
        path = generate_dossier_pdf(target_name, meta)
        console.print(f"  [green]✓[/green] Saved to [cyan]{path}[/cyan]")
        console.print(f"  [bold green]Export complete.[/bold green]")
    except Exception as e:
        console.print(f"  [red]PDF generation failed: {e}[/red]")


def _menu_auto_scan(target_name: str, meta: dict) -> dict:
    from modules.tools import run_auto_scan
    from modules.report import generate_dossier_pdf

    name = meta.get("name", target_name)
    console.print()
    console.rule(f"[bold cyan]Run complete auto-scan — {name}[/bold cyan]")

    known_emails = [e["email"] for e in meta.get("emails", [])]
    if known_emails:
        console.print(f"  [dim]Known emails:[/dim] {', '.join(known_emails)}")
    extra_email = _ask("  Add another email? (optional, blank to skip)", default="")

    known_usernames = list({
        a["alias"] for a in meta.get("aliases", [])
        if a.get("context") in ("username", "gamertag", "forum handle")
    } | {
        s["username"] for s in meta.get("social", []) if s.get("username")
    })
    if known_usernames:
        console.print(f"  [dim]Known usernames:[/dim] {', '.join(known_usernames)}")
    extra_username = _ask("  Add another username/handle? (optional, blank to skip)", default="")

    known_phone = meta.get("facts", {}).get("Phone")
    if known_phone:
        console.print(f"  [dim]Known phone:[/dim] {known_phone}")
        extra_phone = ""
    else:
        extra_phone = _ask("  Phone number (optional, blank to skip)", default="")

    console.print(f"\n  [cyan]Running complete auto-scan for {name}...[/cyan]\n")
    meta, results = run_auto_scan(
        target_name, meta,
        extra_email=extra_email, extra_username=extra_username, extra_phone=extra_phone,
    )
    # run_auto_scan already saves meta to disk after every tool call it attempts —
    # no separate write_all_files call needed here.

    console.print()
    console.rule(f"[bold cyan]Auto-scan complete for {name}[/bold cyan]")
    icons = {"ok": "[green]✓[/green]", "skipped": "[dim]—[/dim]", "error": "[red]✗[/red]"}
    for r in results:
        ident = f" ({r['identifier']})" if r["identifier"] != "-" else ""
        console.print(f"  {icons[r['status']]} [bold]{r['tool']:<11}[/bold]{ident}  {r['message']}")

    console.print()
    console.print("  [dim]Generating dossier PDF...[/dim]")
    try:
        path = generate_dossier_pdf(target_name, meta)
        console.print(f"  [green]✓[/green] Saved to [cyan]{path}[/cyan]")
        console.print(f"  [bold green]Export complete.[/bold green]")
    except Exception as e:
        console.print(f"  [red]PDF generation failed: {e}[/red]")

    return meta


def _menu_identity(target_name: str, meta: dict) -> dict:
    choice = _select(
        "Identity:",
        choices=[
            "  Add alias / username",
            "  Add relationship",
            "  Add note",
            "  Back",
        ]
    )
    if choice and "alias"      in choice: meta = add_alias(target_name, meta)
    elif choice and "relation" in choice: meta = add_relationship(target_name, meta)
    elif choice and "note"     in choice: meta = add_note(target_name, meta)
    return meta


def _menu_digital(target_name: str, meta: dict) -> dict:
    choice = _select(
        "Digital footprint:",
        choices=[
            "  Add email",
            "  Add domain / subdomain",
            "  Add social media profile",
            "  Add breach",
            "  Back",
        ]
    )
    if   choice and "email"   in choice: meta = add_email(target_name, meta)
    elif choice and "domain"  in choice: meta = add_domain(target_name, meta)
    elif choice and "social"  in choice: meta = add_social(target_name, meta)
    elif choice and "breach"  in choice: meta = add_breach(target_name, meta)
    return meta


def _menu_physical(target_name: str, meta: dict) -> dict:
    choice = _select(
        "Physical:",
        choices=[
            "  Physical description",
            "  Add vehicle",
            "  Add address",
            "  Back",
        ]
    )
    if   choice and "description" in choice: meta = add_physical(target_name, meta)
    elif choice and "vehicle"     in choice: meta = add_vehicle(target_name, meta)
    elif choice and "address"     in choice: meta = add_address(target_name, meta)
    return meta


def _menu_intel(target_name: str, meta: dict) -> dict:
    choice = _select(
        "Intelligence:",
        choices=[
            "  Add timeline event",
            "  Add note",
            "  Back",
        ]
    )
    if   choice and "timeline" in choice: meta = add_timeline_event(target_name, meta)
    elif choice and "note"     in choice: meta = add_note(target_name, meta)
    return meta


def _pick_email(meta: dict) -> str | None:
    emails = [e["email"] for e in meta.get("emails", [])]
    if emails:
        choice = _select("Select email:", choices=emails + ["Enter manually", "Back"])
        if choice == "Back" or choice is None:
            return None
        if choice == "Enter manually":
            return _ask("Email address") or None
        return choice
    return _ask("Email address") or None


def _pick_username(meta: dict) -> str | None:
    known = list({
        a["alias"] for a in meta.get("aliases", [])
        if a.get("context") in ("username", "gamertag", "forum handle")
    } | {
        s["username"] for s in meta.get("social", []) if s.get("username")
    })
    if known:
        choice = _select("Select username:", choices=known + ["Enter manually", "Back"])
        if choice == "Back" or choice is None:
            return None
        if choice == "Enter manually":
            return _ask("Username") or None
        return choice
    return _ask("Username") or None


def _pick_phone(meta: dict) -> str | None:
    known = []
    if meta.get("facts", {}).get("Phone"):
        known.append(meta["facts"]["Phone"])
    for r in meta.get("relationships", []):
        p = r.get("person", {}).get("facts", {})
        if p.get("Phone"):
            known.append(f"{r['person']['name']}: {p['Phone']}")
    if known:
        choice = _select("Select number:", choices=known + ["Enter manually", "Back"])
        if choice == "Back" or choice is None:
            return None
        if choice == "Enter manually":
            return _ask("Phone number (include country code e.g. +12025551234)") or None
        return choice.split(": ", 1)[1] if ":" in choice else choice
    return _ask("Phone number (include country code e.g. +12025551234)") or None


def _menu_tools_email(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Email tools:",
            choices=[
                "  mosint   — full email OSINT (breaches, socials, DNS)",
                "  h8mail   — breach database search",
                "  holehe   — platform account checker",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break

        email = _pick_email(meta)
        if not email:
            continue

        if "mosint" in choice:
            meta = run_mosint(target_name, email, meta)
        elif "h8mail" in choice:
            meta = run_h8mail(target_name, email, meta)
        elif "holehe" in choice:
            meta = run_holehe(target_name, email, meta)
        write_all_files(target_name, meta)

    return meta


def _menu_tools_username(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Username tools:",
            choices=[
                "  sherlock  — hunt username across platforms",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break

        username = _pick_username(meta)
        if not username:
            continue

        if "sherlock" in choice:
            meta = run_sherlock(target_name, username, meta)
        write_all_files(target_name, meta)

    return meta


def _menu_tools_phone(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Phone tools:",
            choices=[
                "  phoneintel  — carrier, location, account check",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break

        phone = _pick_phone(meta)
        if not phone:
            continue

        if "phoneintel" in choice:
            meta = run_phoneintel(target_name, phone, meta)
        write_all_files(target_name, meta)

    return meta


def _menu_tools_domain(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Domain tools:",
            choices=[
                "  theHarvester  — emails, subdomains, hosts",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break

        domain = _ask("Domain to scan (e.g. example.com)")
        if not domain:
            continue

        if "Harvester" in choice:
            meta = run_theharvester(target_name, domain, meta)
        write_all_files(target_name, meta)

    return meta


def _menu_tools_darkweb(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Dark web tools:",
            choices=[
                "  onionsearch  — search dark web via Tor",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break

        name      = meta.get("name", "")
        emails    = [e["email"] for e in meta.get("emails", [])]
        aliases   = [a["alias"] for a in meta.get("aliases", [])]
        suggestions = ([name] if name else []) + emails[:2] + aliases[:2]
        if suggestions:
            query = _select(
                "Search query:",
                choices=suggestions + ["Enter custom query", "Back"]
            )
            if query == "Enter custom query":
                query = _ask("Search query")
            elif query == "Back" or query is None:
                continue
        else:
            query = _ask("Search query (name, email, username...)")
        if not query:
            continue

        console.print(f"\n  [dim]Requires Tor: sudo systemctl start tor[/dim]")
        meta = run_onionsearch(target_name, query, meta)
        write_all_files(target_name, meta)

    return meta


def _menu_tools(target_name: str, meta: dict) -> dict:
    while True:
        choice = _select(
            "Tools:",
            choices=[
                "  Email     — mosint · h8mail · holehe",
                "  Username  — sherlock",
                "  Phone     — phoneintel",
                "  Domain    — theHarvester",
                "  Dark Web  — onionsearch",
                "  Back",
            ]
        )
        if not choice or "Back" in choice:
            break
        elif "Email"    in choice: meta = _menu_tools_email(target_name, meta)
        elif "Username" in choice: meta = _menu_tools_username(target_name, meta)
        elif "Phone"    in choice: meta = _menu_tools_phone(target_name, meta)
        elif "Domain"   in choice: meta = _menu_tools_domain(target_name, meta)
        elif "Dark Web" in choice: meta = _menu_tools_darkweb(target_name, meta)

    return meta


# ── Relationships view ───────────────────────────────────────────────────────

def menu_relationships():
    targets = list_targets()
    if not targets:
        console.print("[yellow]  No targets yet.[/yellow]")
        return

    _section("All Relationships", "magenta")
    found_any = False

    for t in targets:
        meta = load_meta(t)
        rels = meta.get("relationships", [])
        if rels:
            found_any = True
            console.print(f"  [bold white]{meta.get('name', t)}[/bold white]")
            for r in rels:
                p       = r.get("person", {})
                name    = p.get("name", "?")
                facts   = p.get("facts", {})
                loc     = f"  [dim]{facts['Location']}[/dim]" if facts.get("Location") else ""
                console.print(f"    [magenta]└─[/magenta] [cyan]{name}[/cyan] [dim]({r.get('type','?')})[/dim]{loc}")
            console.print()

    if not found_any:
        console.print("[dim]  No relationships recorded yet.[/dim]")


# ── Dashboard ────────────────────────────────────────────────────────────────

def menu_dashboard():
    from modules.cases import list_cases, load_case_meta
    targets = list_targets()
    cases   = list_cases()

    _section("Dashboard", C_PRIMARY)

    if not targets:
        console.print("[dim]  No targets yet.[/dim]")
        return

    t = Table(box=box.SIMPLE_HEAD, header_style=f"bold {C_ACCENT}", show_edge=False)
    t.add_column("Target",      style="white",   min_width=16)
    t.add_column("Type",        style="dim",     min_width=10)
    t.add_column("Emails",      justify="right", style="cyan")
    t.add_column("Social",      justify="right", style="cyan")
    t.add_column("Aliases",     justify="right", style="cyan")
    t.add_column("Addresses",   justify="right", style="cyan")
    t.add_column("Vehicles",    justify="right", style="cyan")
    t.add_column("Breaches",    justify="right", style="red")
    t.add_column("Relations",   justify="right", style="magenta")
    t.add_column("Events",      justify="right", style="yellow")

    for target in targets:
        meta = load_meta(target)
        t.add_row(
            meta.get("name", target),
            meta.get("type", "?"),
            str(len(meta.get("emails",        []))),
            str(len(meta.get("social",        []))),
            str(len(meta.get("aliases",       []))),
            str(len(meta.get("addresses",     []))),
            str(len(meta.get("vehicles",      []))),
            str(len(meta.get("breaches",      []))),
            str(len(meta.get("relationships", []))),
            str(len(meta.get("timeline",      []))),
        )
    console.print(t)

    if cases:
        console.print()
        ct = Table(title="Cases", box=box.SIMPLE_HEAD,
                   header_style="bold yellow", show_edge=False)
        ct.add_column("Case",    style="white")
        ct.add_column("Status",  style="yellow")
        ct.add_column("Targets", justify="right", style="cyan")
        for c in cases:
            cm = load_case_meta(c)
            ct.add_row(cm.get("name",c), cm.get("status","?"),
                       str(len(cm.get("targets",[]))))
        console.print(ct)


# ── Run tools (from main menu) ───────────────────────────────────────────────

def menu_run_tools():
    targets = list_targets()
    if not targets:
        console.print("[yellow]  No targets yet.[/yellow]")
        return

    names  = list_target_names()
    choice = _select("Select target:", choices=names + ["Back"])
    if not choice or choice == "Back":
        return

    name_map    = {load_meta(t).get("name", t): t for t in targets}
    target_slug = name_map.get(choice, choice)
    meta        = load_meta(target_slug)
    meta        = _menu_tools(target_slug, meta)


# ── Cases ────────────────────────────────────────────────────────────────────

def menu_cases():
    from modules.cases import (
        list_cases, list_case_names, load_case_meta,
        write_case_files, case_name_to_slug_map
    )
    from modules.config import CASE_STATUSES
    from modules.helpers import now

    while True:
        _section("Cases & Operations", "yellow")
        cases      = list_cases()
        case_count = f"[dim]({len(cases)})[/dim]"

        choice = _select(
            "",
            choices=[
                questionary.Choice(f"  ＋  New case    {case_count}", "new"),
                questionary.Choice( "  ▶  Open case",                "open"),
                questionary.Choice( "  ←  Back",                     "back"),
            ]
        )

        if not choice or choice == "back": break
        elif choice == "new":  _menu_new_case()
        elif choice == "open": _menu_open_case()


def _menu_new_case():
    from modules.cases import write_case_files, list_cases
    from modules.config import CASE_STATUSES
    from modules.helpers import now
    from modules.meta import list_target_names

    _section("New Case", C_SUCCESS)

    name = _ask("[cyan]Case name[/cyan]")
    if not name:
        return

    new_slug = slug(name)
    if not new_slug:
        console.print("[red]  Case name must contain at least one letter or number.[/red]")
        return

    if new_slug in list_cases():
        console.print(f"[yellow]  A case already exists at that name ([bold]{new_slug}[/bold]).[/yellow]")
        if not _confirm("  Overwrite it?", default=False):
            return

    status   = _select("Status:", choices=CASE_STATUSES)
    if not status:
        return

    summary  = _ask("Summary", default="")
    tags_raw = _ask("Tags [dim](comma separated)[/dim]", default="")
    tags     = [t.strip() for t in tags_raw.split(",") if t.strip()]
    assigned = []

    all_names = list_target_names()
    if all_names and _confirm("Assign targets?", default=True):
        selected = _checkbox("Select targets:", choices=all_names)
        if selected:
            assigned = selected

    case_meta = {
        "name": name, "status": status, "created": now(),
        "summary": summary, "tags": tags,
        "targets": assigned, "timeline": [], "notes": "",
    }
    write_case_files(name, case_meta)
    console.print(f"\n  [green]✓[/green] Case [bold]{name}[/bold] created")


def _menu_open_case():
    from modules.cases import (
        list_cases, list_case_names, load_case_meta,
        write_case_files, case_name_to_slug_map
    )
    from modules.config import CASE_STATUSES
    from modules.helpers import now, case_dir
    from modules.meta import list_target_names

    cases = list_cases()
    if not cases:
        console.print("[yellow]  No cases yet.[/yellow]")
        return

    names  = list_case_names()
    choice = _select("Select case:", choices=names + ["Back"])
    if not choice or choice == "Back":
        return

    slug_map  = case_name_to_slug_map()
    case_slug = slug_map.get(choice, choice)
    meta      = load_case_meta(case_slug)

    while True:
        _section(f"Case: {meta.get('name', case_slug)}", "yellow")

        status_colour = {"active":"green","cold":"yellow","closed":"dim","pending":"cyan"}.get(
            meta.get("status",""), "white")
        console.print(
            f"  Status  [{status_colour}]{meta.get('status','?').upper()}[/{status_colour}]  "
            f"  Targets  [cyan]{len(meta.get('targets',[]))}[/cyan]  "
            f"  Events  [yellow]{len(meta.get('timeline',[]))}[/yellow]"
        )
        console.print()

        action = _select(
            "",
            choices=[
                "  ＋  Add timeline event",
                "  ＋  Assign target",
                "  ◈  Change status",
                "  ◈  Edit notes",
                "  ▶  View case file",
                "  ←  Back",
            ]
        )

        if not action or "Back" in action:
            break
        elif "timeline" in action:
            date   = _ask("Date [dim](YYYY-MM-DD)[/dim]")
            title  = _ask("Event")
            detail = _ask("Detail", default="")
            target = _ask("Related target [dim](optional)[/dim]", default="")
            source = _ask("Source", default="manual")
            if date and title:
                meta.setdefault("timeline",[]).append({
                    "date":date,"title":title,"detail":detail,
                    "target":target,"source":source,"added":now()
                })
                meta["timeline"].sort(key=lambda e: e.get("date",""))
                write_case_files(meta["name"], meta)
                console.print(f"  [green]✓[/green] Event added")
        elif "Assign" in action:
            all_names = list_target_names()
            current   = set(meta.get("targets",[]))
            available = [n for n in all_names if n not in current]
            if not available:
                console.print("[dim]  All targets already assigned.[/dim]")
            else:
                selected = _checkbox("Select targets:", choices=available)
                if selected:
                    meta.setdefault("targets",[]).extend(selected)
                    write_case_files(meta["name"], meta)
                    console.print(f"  [green]✓[/green] Targets assigned")
        elif "status" in action:
            new_status = _select("Status:", choices=CASE_STATUSES)
            if new_status:
                meta["status"] = new_status
                write_case_files(meta["name"], meta)
                console.print(f"  [green]✓[/green] Status → {new_status}")
        elif "notes" in action:
            meta["notes"] = _ask("Notes", default=meta.get("notes",""))
            write_case_files(meta["name"], meta)
            console.print(f"  [green]✓[/green] Notes saved")
        elif "View" in action:
            idx = case_dir(meta["name"]) / "index.md"
            if idx.exists():
                console.print(f"\n[dim]{idx.read_text()}[/dim]")
