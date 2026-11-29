"""
menus.py — TUI menus and display

Navigation: Esc / ← / Ctrl+C go back from any menu, q cancels a text prompt.
Every sub-menu loops until you choose Back, so you can add several findings
or run several tools without being bounced up a level each time.
"""

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from modules.config import BASE_DIR
from modules.helpers import now, slug, target_dir
from modules.meta import list_targets, load_meta
from modules.markdown import write_all_files
from modules.findings import (
    add_email, add_domain, add_social,
    add_breach, add_relationship, add_note,
    add_alias, add_address, add_vehicle,
    add_physical, add_timeline_event,
    sync_all_relationships,
    edit_delete_findings,
)
from modules import tools as T
from modules.ui import (
    select as _select, checkbox as _checkbox, ask as _ask, ask_keep as _keep,
    confirm as _confirm, pause as _pause, NAV_HINT,
)

console = Console()

# ── Colour palette ───────────────────────────────────────────────────────────
C_PRIMARY   = "cyan"
C_SUCCESS   = "green"
C_WARN      = "yellow"
C_DANGER    = "red"
C_DIM       = "dim"
C_ACCENT    = "bright_cyan"


def _back(label: str = "Back") -> list:
    """Separator + Back entry for the end of a choice list (select() maps it to None)."""
    return [questionary.Separator(" "), questionary.Choice(f"  ←  {label}", "Back")]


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


# ── Target picking ───────────────────────────────────────────────────────────

def _choose_target(prompt: str = "Select target:") -> str | None:
    """Pick a target; returns its slug (not its display name) or None."""
    targets = list_targets()
    if not targets:
        console.print("[yellow]  No targets yet — create one first.[/yellow]")
        return None
    choices = []
    for t in targets:
        m = load_meta(t)
        choices.append(questionary.Choice(f"{m.get('name', t)}  ·  {m.get('type', '?')}", t))
    return _select(prompt, choices=choices + _back())


# ── Main menu ────────────────────────────────────────────────────────────────

def menu_main():
    # Silently sync relationship snapshots on every launch
    try:
        sync_all_relationships()
    except Exception:
        pass

    while True:
        from modules.cases import list_cases
        targets = list_targets()
        cases   = list_cases()

        console.print(
            f"\n  [dim]targets:[/dim] [cyan]{len(targets)}[/cyan]"
            f"  [dim]cases:[/dim] [cyan]{len(cases)}[/cyan]"
            f"  [dim]vault:[/dim] [dim]{BASE_DIR}[/dim]"
        )
        console.rule("[bold cyan]Main Menu[/bold cyan]")
        console.print(f"  {NAV_HINT}")

        choice = _select(
            "",
            choices=[
                questionary.Choice("  ＋  New target",                "new"),
                questionary.Choice("  ▶  Open target",                "open"),
                questionary.Choice("  ◈  Cases & operations",         "cases"),
                questionary.Choice("  ◉  View all relationships",     "relationships"),
                questionary.Choice("  ⚡  Run tools",                 "tools"),
                questionary.Choice("  ◎  Dashboard",                  "dashboard"),
                questionary.Choice("  ⚙  Setup & update tools",       "setup"),
                questionary.Separator(" "),
                questionary.Choice("  ✕  Quit",                       "quit"),
            ]
        )

        if choice is None:
            # Esc / Ctrl+C at the top level — confirm instead of silently looping
            if _confirm("\n  Quit osint-dossier?", default=True):
                choice = "quit"
            else:
                continue

        if   choice == "new":           menu_new_target()
        elif choice == "open":          menu_open_target()
        elif choice == "cases":         menu_cases()
        elif choice == "relationships": menu_relationships(); _pause()
        elif choice == "tools":         menu_run_tools()
        elif choice == "dashboard":     menu_dashboard(); _pause()
        elif choice == "setup":         menu_setup()
        elif choice == "quit":
            console.print("\n[cyan]  Stay ethical. Stay legal.[/cyan]\n")
            break


# ── Setup ────────────────────────────────────────────────────────────────────

def menu_setup():
    from modules import deps
    while True:
        deps.print_status()
        choice = _select("Setup:", choices=[
            questionary.Choice("  ⟳  Update / install all tools", "update"),
            questionary.Choice("  ＋  Install maigret (optional, large)", "maigret"),
        ] + _back())
        if choice is None:
            return
        if choice == "update":
            deps.update_all()
        elif choice == "maigret":
            deps._run_step("Installing maigret", deps.pip_cmd("--upgrade", "maigret"))


# ── New target ───────────────────────────────────────────────────────────────

def menu_new_target():
    _section("New Target", C_SUCCESS)

    name = _ask("[cyan]Target name[/cyan] [dim](q to cancel)[/dim]")
    if not name:
        return

    target_slug = slug(name)
    if not target_slug:
        console.print("[red]  That name has no usable characters.[/red]")
        return
    if (target_dir(name) / ".meta.json").exists():
        existing = load_meta(target_slug).get("name", target_slug)
        console.print(f"[yellow]  A target called '{existing}' already exists.[/yellow]")
        if _confirm("  Open it instead?", default=True):
            menu_target_detail(target_slug)
        return

    ttype = _select("Type:", choices=["person", "organisation", "domain", "email"] + _back())
    if not ttype:
        return

    summary = _ask("Summary [dim](optional)[/dim]")

    meta = {
        "name": name, "type": ttype, "created": now(),
        "summary": summary, "facts": {}, "emails": [], "domains": [],
        "social": [], "breaches": [], "notes": [], "relationships": [],
        "aliases": [], "addresses": [], "vehicles": [], "timeline": [],
        "tags": [ttype, "osint"],
    }

    if ttype == "person" and _confirm("Add known details now?", default=True):
        dob = _ask("  DOB [dim](YYYY-MM-DD, optional)[/dim]")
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
                console.print("  [yellow]Couldn't parse that date[/yellow]")
        if not meta["facts"].get("Age"):
            age_val = _ask("  Age [dim](optional)[/dim]")
            if age_val:
                meta["facts"]["Age"] = age_val

        for field in ["Location", "Employer", "Phone"]:
            val = _ask(f"  {field} [dim](optional)[/dim]")
            if val:
                meta["facts"][field] = val
    elif ttype == "email":
        meta["emails"].append({"email": name, "source": "target", "verified": False,
                               "notes": "Target email", "added": now()})
    elif ttype == "domain":
        meta["domains"].append({"domain": T._clean_domain(name), "type": "domain",
                                "source": "target", "notes": "Target domain", "added": now()})

    write_all_files(target_slug, meta)
    console.print(f"\n  [green]✓[/green] Target [bold]{name}[/bold] created")
    menu_target_detail(target_slug)


# ── Open target ──────────────────────────────────────────────────────────────

def menu_open_target():
    target_slug = _choose_target()
    if target_slug:
        menu_target_detail(target_slug)


# ── Target detail ────────────────────────────────────────────────────────────

def menu_target_detail(target_slug: str, meta: dict | None = None):
    target_slug = slug(target_slug)
    while True:
        # Always reload from disk so we see the latest data (tools, back-links…)
        meta = load_meta(target_slug)
        if not meta:
            console.print(f"[red]  Couldn't load target '{target_slug}'.[/red]")
            return
        console.print()
        _target_card(meta, target_slug)

        choice = _select(
            "Section:",
            choices=[
                questionary.Choice("  ⚡  Run complete auto-scan  every tool + PDF", "autoscan"),
                questionary.Choice("  ◈  Identity      aliases · relationships · notes", "identity"),
                questionary.Choice("  ◉  Digital       emails · domains · social · breaches", "digital"),
                questionary.Choice("  ◈  Physical      description · vehicles · addresses", "physical"),
                questionary.Choice("  ◈  Intelligence  timeline · notes", "intel"),
                questionary.Choice("  ⚡  Run tools", "tools"),
                questionary.Choice("  ✎  Edit / delete findings", "edit"),
                questionary.Choice("  ▶  Show full profile", "show"),
                questionary.Choice("  ⬇  Export PDF", "export"),
            ] + _back("Back to main menu")
        )

        if choice is None:
            break
        elif choice == "autoscan": _menu_auto_scan(target_slug, meta); _pause()
        elif choice == "identity": _submenu("Identity:", target_slug, [
            ("  Add alias / username", add_alias),
            ("  Add relationship",     add_relationship),
            ("  Add note",             add_note),
        ])
        elif choice == "digital": _submenu("Digital footprint:", target_slug, [
            ("  Add email",                add_email),
            ("  Add domain / subdomain",   add_domain),
            ("  Add social media profile", add_social),
            ("  Add breach",               add_breach),
        ])
        elif choice == "physical": _submenu("Physical:", target_slug, [
            ("  Physical description", add_physical),
            ("  Add vehicle",          add_vehicle),
            ("  Add address",          add_address),
        ])
        elif choice == "intel": _submenu("Intelligence:", target_slug, [
            ("  Add timeline event", add_timeline_event),
            ("  Add note",           add_note),
        ])
        elif choice == "tools":  _menu_tools(target_slug, meta)
        elif choice == "edit":   edit_delete_findings(target_slug, meta)
        elif choice == "show":   show_findings(target_slug, meta); _pause()
        elif choice == "export": _export_pdf(target_slug, meta)


def _submenu(title: str, target_slug: str, items: list):
    """Loop a section menu until Back, so several findings can be added in a row."""
    meta = load_meta(target_slug)
    while True:
        choice = _select(title, choices=[questionary.Choice(label, i)
                                         for i, (label, _) in enumerate(items)] + _back())
        if choice is None:
            return
        meta = items[choice][1](target_slug, meta)


def _export_pdf(target_slug: str, meta: dict):
    from modules.report import generate_dossier_pdf
    console.print()
    console.print("  [dim]Generating dossier PDF...[/dim]")
    try:
        path = generate_dossier_pdf(target_slug, meta)
        console.print(f"  [green]✓[/green] Saved to [cyan]{path}[/cyan]")
        console.print("  [bold green]Export complete.[/bold green]")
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


# ── Input pickers for tools ──────────────────────────────────────────────────

_WEBMAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com",
            "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "gmx.com", "yandex.com",
            "mail.com", "hotmail.co.uk", "yahoo.co.uk", "btinternet.com"}


def _pick_from(prompt: str, known: list, manual_prompt: str) -> str | None:
    known = list(dict.fromkeys(k for k in known if k))
    if not known:
        return _ask(f"{manual_prompt} [dim](q to cancel)[/dim]") or None
    choice = _select(prompt, choices=known + [questionary.Choice("  ✎  Enter manually", "__manual__")] + _back())
    if choice is None:
        return None
    if choice == "__manual__":
        return _ask(f"{manual_prompt} [dim](q to cancel)[/dim]") or None
    return choice


def _pick_email(meta: dict) -> str | None:
    return _pick_from("Select email:", [e.get("email") for e in meta.get("emails", [])], "Email address")


def _pick_username(meta: dict) -> str | None:
    known = [a["alias"] for a in meta.get("aliases", [])
             if a.get("context") in ("username", "gamertag", "forum handle", "dark web", "pseudonym")]
    known += [s["username"] for s in meta.get("social", []) if s.get("username")]
    return _pick_from("Select username:", known, "Username")


def _pick_phone(meta: dict) -> str | None:
    known = []
    if meta.get("facts", {}).get("Phone"):
        known.append(meta["facts"]["Phone"])
    for r in meta.get("relationships", []):
        ph = r.get("person", {}).get("facts", {}).get("Phone")
        if ph:
            known.append(questionary.Choice(f"{r['person'].get('name', '?')}: {ph}", ph))
    plain = [k for k in known if isinstance(k, str)]
    others = [k for k in known if not isinstance(k, str)]
    if not known:
        return _ask("Phone number with country code, e.g. +12025551234 [dim](q to cancel)[/dim]") or None
    choice = _select("Select number:", choices=plain + others +
                     [questionary.Choice("  ✎  Enter manually", "__manual__")] + _back())
    if choice == "__manual__":
        return _ask("Phone number with country code, e.g. +12025551234") or None
    return choice


def _pick_domain(meta: dict) -> str | None:
    known = [d["domain"] for d in meta.get("domains", []) if d.get("type") in ("domain", None, "")]
    known += [e["email"].split("@", 1)[1].lower() for e in meta.get("emails", [])
              if "@" in e.get("email", "") and e["email"].split("@", 1)[1].lower() not in _WEBMAIL]
    return _pick_from("Select domain:", known, "Domain (e.g. example.com)")


def _pick_file(meta: dict) -> str | None:
    return _ask("Path to an image, document or folder [dim](q to cancel)[/dim]") or None


def _pick_query(meta: dict) -> str | None:
    known = [meta.get("name", "")]
    known += [e["email"] for e in meta.get("emails", [])][:3]
    known += [a["alias"] for a in meta.get("aliases", [])][:3]
    return _pick_from("Search query:", known, "Search query (name, email, username...)")


# ── Tools menu ───────────────────────────────────────────────────────────────
# (key, label, [(tool name, description, runner, deps-name or None)], picker)

TOOL_CATEGORIES = [
    ("email", "Email", [
        ("mosint",   "full email OSINT (breaches, socials, DNS)", T.run_mosint,   "mosint"),
        ("holehe",   "which sites the email is registered on",    T.run_holehe,   "holehe"),
        ("h8mail",   "breach database search",                    T.run_h8mail,   "h8mail"),
        ("gravatar", "public profile & linked accounts",          T.run_gravatar, None),
    ], _pick_email),
    ("username", "Username", [
        ("sherlock", "hunt username across 400+ platforms",       T.run_sherlock, "sherlock"),
        ("maigret",  "deeper hunt across 3000+ sites (optional)", T.run_maigret,  "maigret"),
    ], _pick_username),
    ("phone", "Phone", [
        ("phoneintel", "carrier, location, account check",        T.run_phoneintel, "phoneintel"),
    ], _pick_phone),
    ("domain", "Domain", [
        ("theHarvester", "emails, subdomains, hosts",             T.run_theharvester, "theHarvester"),
        ("whois",        "registrar, dates, registrant contacts", T.run_whois,        "whois"),
        ("crt.sh",       "subdomains from certificate logs",      T.run_crtsh,        None),
        ("wayback",      "archive history & old URLs",            T.run_wayback,      None),
    ], _pick_domain),
    ("files", "Files", [
        ("exiftool", "photo/document metadata (GPS, camera, author)", T.run_exiftool, "exiftool"),
    ], _pick_file),
    ("darkweb", "Dark web", [
        ("onionsearch", "search dark web engines via Tor",        T.run_onionsearch, "onionsearch"),
    ], _pick_query),
]


def _tool_label(name: str, desc: str, dep: str | None, installed: dict) -> str:
    missing = dep is not None and not installed.get(dep, True)
    tag = "  (not installed)" if missing else ""
    return f"  {name:<13}— {desc}{tag}"


def _menu_tools(target_slug: str, meta: dict | None = None):
    from modules.deps import tool_found
    while True:
        cats = [questionary.Choice(
            f"  {label:<9} — {' · '.join(t[0] for t in tools)}", key)
            for key, label, tools, _ in TOOL_CATEGORIES]
        key = _select("Tools:", choices=cats + _back())
        if key is None:
            return
        _, label, tools, picker = next(c for c in TOOL_CATEGORIES if c[0] == key)
        installed = {dep: tool_found(dep) for *_, dep in tools if dep}

        while True:
            choices = [questionary.Choice(_tool_label(n, d, dep, installed), i)
                       for i, (n, d, _, dep) in enumerate(tools)]
            if len(tools) > 1:
                choices.append(questionary.Choice(f"  ★  Run all {label.lower()} tools", "all"))
            pick = _select(f"{label} tools:", choices=choices + _back())
            if pick is None:
                break

            meta = load_meta(target_slug)
            value = picker(meta)
            if not value:
                continue

            selected = tools if pick == "all" else [tools[pick]]
            for name, _, runner, dep in selected:
                if pick == "all" and dep and not installed.get(dep, True):
                    console.print(f"\n  [dim]Skipping {name} (not installed)[/dim]")
                    continue
                try:
                    meta = runner(target_slug, value, meta)
                except KeyboardInterrupt:
                    console.print(f"\n  [yellow]⚠ {name} cancelled[/yellow]")
                except Exception as e:  # a single tool must never crash the app
                    console.print(f"\n  [red]{name} failed unexpectedly: {e}[/red]")
                write_all_files(target_slug, meta)


# ── Run tools (from main menu) ───────────────────────────────────────────────

def menu_run_tools():
    target_slug = _choose_target()
    if target_slug:
        _menu_tools(target_slug)


# ── Cases ────────────────────────────────────────────────────────────────────

def menu_cases():
    from modules.cases import list_cases

    while True:
        _section("Cases & Operations", "yellow")
        cases = list_cases()

        choice = _select(
            "",
            choices=[
                questionary.Choice("  ＋  New case", "new"),
                questionary.Choice(f"  ▶  Open case  ({len(cases)})", "open"),
            ] + _back()
        )

        if choice is None:
            break
        elif choice == "new":
            case_slug = _menu_new_case()
            if case_slug:
                _menu_case_detail(case_slug)
        elif choice == "open":
            _menu_open_case()


def _menu_new_case() -> str | None:
    from modules.cases import write_case_files, list_cases
    from modules.config import CASE_STATUSES
    from modules.meta import list_target_names
    from modules.helpers import slug as _slug

    _section("New Case", C_SUCCESS)

    name = _ask("[cyan]Case name[/cyan] [dim](q to cancel)[/dim]")
    if not name:
        return None
    if _slug(name) in list_cases():
        console.print("[yellow]  A case with that name already exists — opening it.[/yellow]")
        return _slug(name)

    status = _select("Status:", choices=CASE_STATUSES + _back())
    if not status:
        return None

    summary  = _ask("Summary [dim](optional)[/dim]")
    tags_raw = _ask("Tags [dim](comma separated, optional)[/dim]")
    tags     = [t.strip() for t in tags_raw.split(",") if t.strip()]
    assigned = []

    all_names = list_target_names()
    if all_names and _confirm("Assign targets?", default=True):
        assigned = _checkbox("Select targets (space to toggle, enter to confirm):", choices=all_names) or []

    case_meta = {
        "name": name, "status": status, "created": now(),
        "summary": summary, "tags": tags,
        "targets": assigned, "timeline": [], "notes": "",
    }
    write_case_files(name, case_meta)
    console.print(f"\n  [green]✓[/green] Case [bold]{name}[/bold] created")
    return _slug(name)


def _menu_open_case():
    from modules.cases import list_cases, load_case_meta

    cases = list_cases()
    if not cases:
        console.print("[yellow]  No cases yet.[/yellow]")
        return
    choices = []
    for c in cases:
        m = load_case_meta(c)
        choices.append(questionary.Choice(f"{m.get('name', c)}  ·  {m.get('status', '?')}", c))
    case_slug = _select("Select case:", choices=choices + _back())
    if case_slug:
        _menu_case_detail(case_slug)


def _menu_case_detail(case_slug: str):
    from modules.cases import load_case_meta, write_case_files
    from modules.config import CASE_STATUSES
    from modules.helpers import case_dir
    from modules.meta import list_target_names, name_to_slug_map

    while True:
        meta = load_case_meta(case_slug)
        if not meta:
            console.print("[red]  Couldn't load case.[/red]")
            return
        _section(f"Case: {meta.get('name', case_slug)}", "yellow")

        status_colour = {"active": "green", "cold": "yellow", "closed": "dim", "pending": "cyan"}.get(
            meta.get("status", ""), "white")
        console.print(
            f"  Status  [{status_colour}]{meta.get('status','?').upper()}[/{status_colour}]  "
            f"  Targets  [cyan]{len(meta.get('targets',[]))}[/cyan]  "
            f"  Events  [yellow]{len(meta.get('timeline',[]))}[/yellow]"
        )
        if meta.get("targets"):
            console.print(f"  [dim]{', '.join(meta['targets'])}[/dim]")
        console.print()

        action = _select(
            "",
            choices=[
                questionary.Choice("  ▶  Open a target in this case", "open_target"),
                questionary.Choice("  ＋  Add timeline event",         "timeline"),
                questionary.Choice("  ＋  Assign targets",             "assign"),
                questionary.Choice("  －  Remove targets",             "unassign"),
                questionary.Choice("  ◈  Change status",              "status"),
                questionary.Choice("  ◈  Edit summary",               "summary"),
                questionary.Choice("  ◈  Edit notes",                 "notes"),
                questionary.Choice("  ▶  View case file",             "view"),
            ] + _back()
        )

        if action is None:
            break

        elif action == "open_target":
            names = meta.get("targets", [])
            if not names:
                console.print("[dim]  No targets assigned yet.[/dim]")
                continue
            chosen = _select("Target:", choices=names + _back())
            if chosen:
                menu_target_detail(name_to_slug_map().get(chosen, slug(chosen)))

        elif action == "timeline":
            date = _ask("Date [dim](YYYY-MM-DD, q to cancel)[/dim]")
            if not date:
                continue
            title = _ask("Event [dim](q to cancel)[/dim]")
            if not title:
                continue
            detail = _ask("Detail [dim](optional)[/dim]")
            target = ""
            if meta.get("targets"):
                target = _select("Related target:", choices=["(none)"] + meta["targets"]) or "(none)"
                target = "" if target == "(none)" else target
            source = _ask("Source", default="manual")
            meta.setdefault("timeline", []).append({
                "date": date, "title": title, "detail": detail,
                "target": target, "source": source, "added": now(),
            })
            meta["timeline"].sort(key=lambda e: e.get("date", ""))
            write_case_files(meta["name"], meta)
            console.print("  [green]✓[/green] Event added")

        elif action == "assign":
            current   = set(meta.get("targets", []))
            available = [n for n in list_target_names() if n not in current]
            if not available:
                console.print("[dim]  All targets already assigned.[/dim]")
                continue
            selected = _checkbox("Select targets (space to toggle, enter to confirm):", choices=available)
            if selected:
                meta.setdefault("targets", []).extend(selected)
                write_case_files(meta["name"], meta)
                console.print("  [green]✓[/green] Targets assigned")

        elif action == "unassign":
            if not meta.get("targets"):
                console.print("[dim]  No targets assigned.[/dim]")
                continue
            selected = _checkbox("Remove which targets?", choices=meta["targets"])
            if selected and _confirm(f"  Remove {len(selected)} target(s) from this case?", default=False):
                meta["targets"] = [t for t in meta["targets"] if t not in selected]
                write_case_files(meta["name"], meta)
                console.print("  [green]✓[/green] Removed")

        elif action == "status":
            cur = meta.get("status")
            new_status = _select("Status:", choices=CASE_STATUSES,
                                 default=cur if cur in CASE_STATUSES else None)
            if new_status and new_status != cur:
                meta["status"] = new_status
                write_case_files(meta["name"], meta)
                console.print(f"  [green]✓[/green] Status → {new_status}")

        elif action == "summary":
            meta["summary"] = _keep("Summary [dim](Enter keeps, '-' clears)[/dim]", meta.get("summary", ""))
            write_case_files(meta["name"], meta)
            console.print("  [green]✓[/green] Summary saved")

        elif action == "notes":
            meta["notes"] = _keep("Notes [dim](Enter keeps, '-' clears)[/dim]", meta.get("notes", ""))
            write_case_files(meta["name"], meta)
            console.print("  [green]✓[/green] Notes saved")

        elif action == "view":
            idx = case_dir(meta["name"]) / "index.md"
            if idx.exists():
                console.print(f"\n[dim]{idx.read_text()}[/dim]")
                _pause()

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


