"""
menus.py — all TUI menu and display functions
"""

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.rule import Rule
from rich.table import Table

from modules.config import BASE_DIR, TARGETS_DIR
from modules.helpers import now, target_dir
from modules.meta import list_targets, list_target_names, load_meta
from modules.markdown import write_all_files
from modules.findings import (
    add_email, add_domain, add_social,
    add_breach, add_relationship, add_note,
    add_alias, add_address, add_vehicle,
    add_physical, add_timeline_event,
)
from modules.tools import run_theharvester, run_mosint

console = Console()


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


def show_findings(target_name: str, meta: dict):
    console.print()
    console.rule(f"[bold]{meta.get('name', target_name)} — All Findings[/bold]")

    sections = [
        ("Emails",        meta.get("emails", []),        ["email", "source", "verified"]),
        ("Domains",       meta.get("domains", []),       ["domain", "type", "source"]),
        ("Social",        meta.get("social", []),        ["platform", "username", "url"]),
        ("Breaches",      meta.get("breaches", []),      ["name", "date", "data_types"]),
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

    # Relationships — separate handling due to nested person structure
    rels = meta.get("relationships", [])
    if rels:
        t = Table(title="Relationships", show_header=True, header_style="bold cyan")
        t.add_column("Name")
        t.add_column("Relationship")
        t.add_column("Age")
        t.add_column("Location")
        t.add_column("Email")
        for r in rels:
            p = r.get("person", {})
            facts = p.get("facts", {})
            emails = p.get("emails", [])
            email_str = emails[0]["email"] if emails else ""
            t.add_row(
                p.get("name", "?"),
                r.get("type", "?"),
                facts.get("Age", ""),
                facts.get("Location", ""),
                email_str,
            )
        console.print(t)
        console.print()

    notes = meta.get("notes", [])
    if notes:
        console.print("[bold]Notes[/bold]")
        for n in notes:
            console.print(f"  [dim]{n['date']}[/dim] — {n['content']}")


def menu_main():
    while True:
        console.print()
        console.rule("[bold cyan]Main Menu[/bold cyan]")

        targets = list_targets()
        target_count = f"({len(targets)} targets)"

        choice = questionary.select(
            "What would you like to do?",
            choices=[
                questionary.Choice("New target",              "new"),
                questionary.Choice(f"Open target  {target_count}", "open"),
                questionary.Choice("Cases / operations",      "cases"),
                questionary.Choice("View all relationships",  "relationships"),
                questionary.Choice("Run tools on target",     "tools"),
                questionary.Choice("Summary dashboard",       "dashboard"),
                questionary.Choice("Quit",                    "quit"),
            ]
        ).ask()

        if choice == "new":
            menu_new_target()
        elif choice == "open":
            menu_open_target()
        elif choice == "cases":
            menu_cases()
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

    name = Prompt.ask("Target full name (leave blank to go back)")
    if not name:
        return

    ttype = questionary.select(
        "Target type:",
        choices=["person", "organisation", "domain", "email", "Back"]
    ).ask()
    if not ttype or ttype == "Back":
        return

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
            # DOB first — auto-calculate age if provided
            dob = Prompt.ask("  Date of birth (YYYY-MM-DD, leave blank to skip)", default="")
            if dob:
                meta["facts"]["DOB"] = dob
                try:
                    import datetime
                    birth = datetime.date.fromisoformat(dob)
                    today = datetime.date.today()
                    age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
                    meta["facts"]["Age"] = str(age)
                    console.print(f"  [dim]Age calculated: {age}[/dim]")
                except ValueError:
                    console.print("  [yellow]Could not parse DOB — enter age manually[/yellow]")
                    age_val = Prompt.ask("  Age", default="")
                    if age_val:
                        meta["facts"]["Age"] = age_val
            else:
                age_val = Prompt.ask("  Age (leave blank to skip)", default="")
                if age_val:
                    meta["facts"]["Age"] = age_val

            for field in ["Real name", "Location", "Employer", "Phone"]:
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

    names = list_target_names()
    choice = questionary.select(
        "Select target:",
        choices=names + ["Back"]
    ).ask()

    if not choice or choice == "Back":
        return

    # Resolve name back to slug
    name_map = {load_meta(t).get("name", t): t for t in targets}
    target_slug = name_map.get(choice, choice)

    meta = load_meta(target_slug)
    menu_target_detail(target_slug, meta)


def menu_target_detail(target_name: str, meta: dict):
    while True:
        console.print()
        console.rule(f"[bold cyan]{meta.get('name', target_name)}[/bold cyan]")

        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column(style="dim")
        table.add_column(style="cyan")
        table.add_row("Emails",        str(len(meta.get("emails", []))))
        table.add_row("Social",        str(len(meta.get("social", []))))
        table.add_row("Aliases",       str(len(meta.get("aliases", []))))
        table.add_row("Addresses",     str(len(meta.get("addresses", []))))
        table.add_row("Vehicles",      str(len(meta.get("vehicles", []))))
        table.add_row("Breaches",      str(len(meta.get("breaches", []))))
        table.add_row("Relationships", str(len(meta.get("relationships", []))))
        table.add_row("Timeline",      str(len(meta.get("timeline", []))))
        console.print(table)

        choice = questionary.select(
            "Section:",
            choices=[
                questionary.Choice("Identity",      "identity"),
                questionary.Choice("Digital",       "digital"),
                questionary.Choice("Physical",      "physical_menu"),
                questionary.Choice("Intelligence",  "intel"),
                questionary.Choice("Run tools",     "tools_menu"),
                questionary.Choice("Show all findings", "show"),
                questionary.Choice("Back",          "back"),
            ]
        ).ask()

        if choice == "identity":
            meta = _menu_identity(target_name, meta)
        elif choice == "digital":
            meta = _menu_digital(target_name, meta)
        elif choice == "physical_menu":
            meta = _menu_physical(target_name, meta)
        elif choice == "intel":
            meta = _menu_intel(target_name, meta)
        elif choice == "tools_menu":
            meta = _menu_tools(target_name, meta)
        elif choice == "show":
            show_findings(target_name, meta)
        elif choice == "back":
            break


def _menu_identity(target_name: str, meta: dict) -> dict:
    choice = questionary.select(
        "Identity:",
        choices=[
            "Add alias / username",
            "Add relationship",
            "Add note",
            "Back",
        ]
    ).ask()
    if choice == "Add alias / username":
        meta = add_alias(target_name, meta)
    elif choice == "Add relationship":
        meta = add_relationship(target_name, meta)
    elif choice == "Add note":
        meta = add_note(target_name, meta)
    return meta


def _menu_digital(target_name: str, meta: dict) -> dict:
    choice = questionary.select(
        "Digital footprint:",
        choices=[
            "Add email",
            "Add domain / subdomain",
            "Add social media profile",
            "Add breach",
            "Back",
        ]
    ).ask()
    if choice == "Add email":
        meta = add_email(target_name, meta)
    elif choice == "Add domain / subdomain":
        meta = add_domain(target_name, meta)
    elif choice == "Add social media profile":
        meta = add_social(target_name, meta)
    elif choice == "Add breach":
        meta = add_breach(target_name, meta)
    return meta


def _menu_physical(target_name: str, meta: dict) -> dict:
    choice = questionary.select(
        "Physical:",
        choices=[
            "Physical description",
            "Add vehicle",
            "Add address",
            "Add timeline event",
            "Back",
        ]
    ).ask()
    if choice == "Physical description":
        meta = add_physical(target_name, meta)
    elif choice == "Add vehicle":
        meta = add_vehicle(target_name, meta)
    elif choice == "Add address":
        meta = add_address(target_name, meta)
    elif choice == "Add timeline event":
        meta = add_timeline_event(target_name, meta)
    return meta


def _menu_intel(target_name: str, meta: dict) -> dict:
    choice = questionary.select(
        "Intelligence:",
        choices=[
            "Add timeline event",
            "Add note",
            "Back",
        ]
    ).ask()
    if choice == "Add timeline event":
        meta = add_timeline_event(target_name, meta)
    elif choice == "Add note":
        meta = add_note(target_name, meta)
    return meta


def _menu_tools(target_name: str, meta: dict) -> dict:
    choice = questionary.select(
        "Run tools:",
        choices=[
            "mosint — email OSINT",
            "theHarvester — domain recon",
            "Back",
        ]
    ).ask()

    if choice == "mosint — email OSINT":
        emails = [e["email"] for e in meta.get("emails", [])]
        if not emails:
            email = Prompt.ask("Email to scan (leave blank to go back)")
        else:
            email = questionary.select("Select email:", choices=emails + ["Back"]).ask()
        if email and email != "Back":
            meta = run_mosint(target_name, email, meta)
            write_all_files(target_name, meta)

    elif choice == "theHarvester — domain recon":
        domain = Prompt.ask("Domain to scan (leave blank to go back)")
        if domain:
            meta = run_theharvester(target_name, domain, meta)
            write_all_files(target_name, meta)

    return meta


def menu_relationships():
    targets = list_targets()
    if not targets:
        console.print("[yellow]No targets yet.[/yellow]")
        return

    console.print()
    console.rule("[bold cyan]All Relationships[/bold cyan]")

    found_any = False
    for t in targets:
        meta = load_meta(t)
        rels = meta.get("relationships", [])
        if rels:
            found_any = True
            console.print(f"\n[bold]{meta.get('name', t)}[/bold]")
            for r in rels:
                p = r.get("person", {})
                name = p.get("name", "?")
                facts = p.get("facts", {})
                location = f" — {facts['Location']}" if facts.get("Location") else ""
                console.print(f"  -- [cyan]{name}[/cyan] [dim]({r.get('type','?')}){location}[/dim]")

    if not found_any:
        console.print("[dim]No relationships recorded yet.[/dim]")


def menu_dashboard():
    targets = list_targets()
    console.print()
    console.rule("[bold cyan]Dashboard[/bold cyan]")

    if not targets:
        console.print("[dim]No targets yet.[/dim]")
        return

    t = Table(show_header=True, header_style="bold cyan")
    t.add_column("Target")
    t.add_column("Type")
    t.add_column("Emails",        justify="right")
    t.add_column("Social",        justify="right")
    t.add_column("Aliases",       justify="right")
    t.add_column("Addresses",     justify="right")
    t.add_column("Vehicles",      justify="right")
    t.add_column("Breaches",      justify="right")
    t.add_column("Relationships", justify="right")
    t.add_column("Events",        justify="right")

    for target in targets:
        meta = load_meta(target)
        t.add_row(
            meta.get("name", target),
            meta.get("type", "?"),
            str(len(meta.get("emails", []))),
            str(len(meta.get("social", []))),
            str(len(meta.get("aliases", []))),
            str(len(meta.get("addresses", []))),
            str(len(meta.get("vehicles", []))),
            str(len(meta.get("breaches", []))),
            str(len(meta.get("relationships", []))),
            str(len(meta.get("timeline", []))),
        )

    console.print(t)
    console.print(f"\n[dim]Vault location: {BASE_DIR}[/dim]")


def menu_run_tools():
    targets = list_targets()
    if not targets:
        console.print("[yellow]No targets yet. Create one first.[/yellow]")
        return

    names = list_target_names()
    choice = questionary.select(
        "Select target:",
        choices=names + ["Back"]
    ).ask()

    if not choice or choice == "Back":
        return

    name_map = {load_meta(t).get("name", t): t for t in targets}
    target_slug = name_map.get(choice, choice)
    meta = load_meta(target_slug)

    tool = questionary.select(
        "Select tool:",
        choices=[
            "theHarvester — domain recon",
            "mosint — email OSINT",
            "Back"
        ]
    ).ask()

    if not tool or tool == "Back":
        return

    if "theHarvester" in tool:
        domain = Prompt.ask("Domain to scan (leave blank to go back)")
        if domain:
            meta = run_theharvester(target_slug, domain, meta)
            write_all_files(target_slug, meta)
    elif "mosint" in tool:
        emails = [e["email"] for e in meta.get("emails", [])]
        if not emails:
            email = Prompt.ask("Email to scan (leave blank to go back)")
        else:
            email = questionary.select(
                "Select email:",
                choices=emails + ["Back"]
            ).ask()
        if email and email != "Back":
            meta = run_mosint(target_slug, email, meta)
            write_all_files(target_slug, meta)


def menu_cases():
    from modules.cases import (
        list_cases, list_case_names, load_case_meta,
        write_case_files, case_name_to_slug_map
    )
    from modules.config import CASE_STATUSES
    from modules.helpers import now

    while True:
        console.print()
        console.rule("[bold cyan]Cases & Operations[/bold cyan]")

        cases = list_cases()
        case_count = f"({len(cases)} cases)"

        choice = questionary.select(
            "Cases menu:",
            choices=[
                questionary.Choice("New case / operation",        "new"),
                questionary.Choice(f"Open case  {case_count}",   "open"),
                questionary.Choice("Back",                        "back"),
            ]
        ).ask()

        if not choice or choice == "back":
            break
        elif choice == "new":
            _menu_new_case()
        elif choice == "open":
            _menu_open_case()


def _menu_new_case():
    from modules.cases import write_case_files
    from modules.config import CASE_STATUSES
    from modules.helpers import now
    from modules.meta import list_target_names, list_targets, load_meta

    console.print()
    console.rule("[bold green]New Case[/bold green]")

    name = Prompt.ask("Case name / operation name (leave blank to go back)")
    if not name:
        return

    status = questionary.select("Status:", choices=CASE_STATUSES).ask()
    if not status:
        return

    summary = Prompt.ask("Brief summary", default="")
    tags_raw = Prompt.ask("Tags (comma separated, optional)", default="")
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

    # Assign targets
    all_names = list_target_names()
    assigned = []
    if all_names:
        if Confirm.ask("Assign targets to this case?", default=True):
            selected = questionary.checkbox("Select targets:", choices=all_names).ask()
            if selected:
                assigned = selected

    case_meta = {
        "name":     name,
        "status":   status,
        "created":  now(),
        "summary":  summary,
        "tags":     tags,
        "targets":  assigned,
        "timeline": [],
        "notes":    "",
    }

    write_case_files(name, case_meta)
    console.print(f"[green]Case '{name}' created[/green]")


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
        console.print("[yellow]No cases yet.[/yellow]")
        return

    names = list_case_names()
    choice = questionary.select("Select case:", choices=names + ["Back"]).ask()
    if not choice or choice == "Back":
        return

    slug_map  = case_name_to_slug_map()
    case_slug = slug_map.get(choice, choice)
    meta      = load_case_meta(case_slug)

    while True:
        console.print()
        console.rule(f"[bold cyan]Case: {meta.get('name', case_slug)}[/bold cyan]")
        console.print(f"  Status:  {meta.get('status','?')}")
        console.print(f"  Targets: {len(meta.get('targets', []))}")
        console.print(f"  Events:  {len(meta.get('timeline', []))}")
        console.print()

        action = questionary.select(
            "What would you like to do?",
            choices=[
                "Add timeline event",
                "Assign target",
                "Change status",
                "Edit notes",
                "View case",
                "Back",
            ]
        ).ask()

        if not action or action == "Back":
            break

        elif action == "Add timeline event":
            date   = Prompt.ask("Date (YYYY-MM-DD)")
            title  = Prompt.ask("Event title")
            detail = Prompt.ask("Detail", default="")
            target = Prompt.ask("Related target (optional)", default="")
            source = Prompt.ask("Source", default="manual")
            if date and title:
                meta.setdefault("timeline", []).append({
                    "date": date, "title": title,
                    "detail": detail, "target": target,
                    "source": source, "added": now(),
                })
                meta["timeline"].sort(key=lambda e: e.get("date", ""))
                write_case_files(meta["name"], meta)
                console.print("[green]Event added[/green]")

        elif action == "Assign target":
            all_names = list_target_names()
            current   = set(meta.get("targets", []))
            available = [n for n in all_names if n not in current]
            if not available:
                console.print("[dim]All targets already assigned.[/dim]")
            else:
                selected = questionary.checkbox("Select targets to add:", choices=available).ask()
                if selected:
                    meta.setdefault("targets", []).extend(selected)
                    write_case_files(meta["name"], meta)
                    console.print("[green]Targets assigned[/green]")

        elif action == "Change status":
            new_status = questionary.select("New status:", choices=CASE_STATUSES).ask()
            if new_status:
                meta["status"] = new_status
                write_case_files(meta["name"], meta)
                console.print(f"[green]Status updated to {new_status}[/green]")

        elif action == "Edit notes":
            meta["notes"] = Prompt.ask("Notes", default=meta.get("notes", ""))
            write_case_files(meta["name"], meta)
            console.print("[green]Notes saved[/green]")

        elif action == "View case":
            idx = case_dir(meta["name"]) / "index.md"
            console.print(f"\n[dim]{idx.read_text()}[/dim]")
