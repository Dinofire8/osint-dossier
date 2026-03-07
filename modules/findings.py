"""
findings.py — functions for adding OSINT findings to a target
"""

import questionary
from rich.console import Console
from rich.prompt import Prompt, Confirm

from modules.config import RELATIONSHIP_TYPES, SOCIAL_PLATFORMS
from modules.helpers import now, slug
from modules.meta import list_targets, list_target_names, load_meta, name_to_slug_map
from modules.markdown import write_all_files

console = Console()


def add_email(target_name: str, meta: dict) -> dict:
    console.print()
    email = Prompt.ask("Email address (leave blank to go back)")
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
    domain = Prompt.ask("Domain or subdomain (leave blank to go back)")
    if not domain:
        return meta

    dtype = questionary.select("Type:", choices=["domain", "subdomain", "ip", "Back"]).ask()
    if not dtype or dtype == "Back":
        return meta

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
    platform = questionary.select("Platform:", choices=SOCIAL_PLATFORMS + ["Back"]).ask()
    if not platform or platform == "Back":
        return meta

    username = Prompt.ask("Username (leave blank to go back)")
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
    name = Prompt.ask("Breach name (leave blank to go back)")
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


def collect_person_details(person_name: str, existing_meta: dict, context_name: str) -> dict:
    """Collect or update person details — used for both new and existing targets."""
    console.print(f"\n[dim]--- Enter what you know about {person_name} ---[/dim]\n")

    # DOB / Age
    current_dob = existing_meta.get("facts", {}).get("DOB", "")
    dob = Prompt.ask(f"  Date of birth (YYYY-MM-DD)", default=current_dob)
    if dob:
        existing_meta["facts"]["DOB"] = dob
        try:
            import datetime
            birth = datetime.date.fromisoformat(dob)
            today = datetime.date.today()
            age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
            existing_meta["facts"]["Age"] = str(age)
            console.print(f"  [dim]Age calculated: {age}[/dim]")
        except ValueError:
            console.print("  [yellow]Could not parse DOB[/yellow]")
            age_val = Prompt.ask("  Age", default=existing_meta.get("facts", {}).get("Age", ""))
            if age_val:
                existing_meta["facts"]["Age"] = age_val
    else:
        age_val = Prompt.ask("  Age (leave blank to skip)", default=existing_meta.get("facts", {}).get("Age", ""))
        if age_val:
            existing_meta["facts"]["Age"] = age_val

    # Core facts
    for field in ["Location", "Employer", "Phone"]:
        current = existing_meta.get("facts", {}).get(field, "")
        val = Prompt.ask(f"  {field}", default=current)
        if val:
            existing_meta["facts"][field] = val

    # Email
    email_val = Prompt.ask("  Email (leave blank to skip)", default="")
    if email_val:
        existing_emails = {e["email"] for e in existing_meta.get("emails", [])}
        if email_val not in existing_emails:
            existing_meta.setdefault("emails", []).append({
                "email": email_val,
                "source": "manual",
                "verified": False,
                "notes": f"Added via relationship with {context_name}",
                "added": now()
            })

    # Social media
    if Confirm.ask("  Add social media profiles?", default=False):
        while True:
            platform = questionary.select(
                "  Platform:",
                choices=SOCIAL_PLATFORMS + ["Done"]
            ).ask()
            if not platform or platform == "Done":
                break
            username = Prompt.ask("  Username", default="")
            url = Prompt.ask("  URL (optional)", default="")
            if username:
                existing_meta.setdefault("social", []).append({
                    "platform": platform,
                    "username": username,
                    "url": url,
                    "notes": "",
                    "added": now()
                })

    # Notes
    note_val = Prompt.ask("  Investigation notes (optional)", default="")
    if note_val:
        existing_meta.setdefault("notes", []).append({
            "date": now(),
            "content": note_val
        })

    return existing_meta


def add_relationship(target_name: str, meta: dict) -> dict:
    console.print()

    all_names = list_target_names()

    choices = all_names + ["Add new person", "Back"]
    selection = questionary.select("Link to existing target or add new person:", choices=choices).ask()

    if not selection or selection == "Back":
        return meta

    if selection == "Add new person":
        linked_name = Prompt.ask("Full name (leave blank to go back)")
        if not linked_name:
            return meta

        new_meta = {
            "name": linked_name,
            "type": "person",
            "created": now(),
            "summary": Prompt.ask("  Brief summary (optional)", default=""),
            "facts": {},
            "emails": [],
            "domains": [],
            "social": [],
            "breaches": [],
            "notes": [],
            "relationships": [],
            "tags": ["person", "osint"],
        }

        new_meta = collect_person_details(linked_name, new_meta, meta.get("name", target_name))
        write_all_files(linked_name, new_meta)
        console.print(f"\n[green]Target '{linked_name}' created[/green]")
        linked_name_final = linked_name

    else:
        # Existing target — load their profile and let user update it
        linked_name_final = selection
        slug_map = name_to_slug_map()
        linked_slug = slug_map.get(linked_name_final)
        if linked_slug:
            existing_meta = load_meta(linked_slug)
            console.print(f"[dim]Updating profile for {linked_name_final}...[/dim]")
            existing_meta = collect_person_details(
                linked_name_final, existing_meta, meta.get("name", target_name)
            )
            write_all_files(linked_name_final, existing_meta)
            console.print(f"[green]Profile updated for {linked_name_final}[/green]")

    # Relationship details
    rel_type = questionary.select(
        "Relationship type:",
        choices=RELATIONSHIP_TYPES + ["Back"]
    ).ask()
    if not rel_type or rel_type == "Back":
        return meta

    notes = Prompt.ask("Notes about this relationship (optional)", default="")

    meta.setdefault("relationships", []).append({
        "target": linked_name_final,
        "type": rel_type,
        "notes": notes,
        "added": now()
    })

    # Write back-link
    updated_slug_map = name_to_slug_map()
    linked_slug = updated_slug_map.get(linked_name_final)
    if linked_slug and linked_slug in list_targets():
        current_name = meta.get("name", target_name)
        other_meta = load_meta(linked_slug)
        other_meta.setdefault("relationships", []).append({
            "target": current_name,
            "type": rel_type,
            "notes": f"Auto-linked from {current_name}. {notes}".strip(". "),
            "added": now()
        })
        write_all_files(linked_slug, other_meta)
        console.print(f"[dim]Back-link added to {linked_name_final}[/dim]")

    write_all_files(target_name, meta)
    console.print("[green]Relationship added — both nodes linked in Obsidian[/green]")
    return meta


def add_note(target_name: str, meta: dict) -> dict:
    console.print()
    content = Prompt.ask("Note (leave blank to go back)")
    if not content:
        return meta

    meta.setdefault("notes", []).append({
        "date": now(),
        "content": content
    })
    write_all_files(target_name, meta)
    console.print("[green]Note added[/green]")
    return meta
