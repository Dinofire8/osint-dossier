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


def add_relationship(target_name: str, meta: dict) -> dict:
    console.print()

    all_targets = list_targets()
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

        console.print(f"\n[dim]--- Enter what you know about {linked_name} ---[/dim]\n")

        # DOB / Age
        dob = Prompt.ask("  Date of birth (YYYY-MM-DD, leave blank to skip)", default="")
        if dob:
            new_meta["facts"]["DOB"] = dob
            try:
                import datetime
                birth = datetime.date.fromisoformat(dob)
                today = datetime.date.today()
                age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
                new_meta["facts"]["Age"] = str(age)
                console.print(f"  [dim]Age calculated: {age}[/dim]")
            except ValueError:
                console.print("  [yellow]Could not parse DOB[/yellow]")
                age_val = Prompt.ask("  Age", default="")
                if age_val:
                    new_meta["facts"]["Age"] = age_val
        else:
            age_val = Prompt.ask("  Age (leave blank to skip)", default="")
            if age_val:
                new_meta["facts"]["Age"] = age_val

        # Core facts
        for field in ["Location", "Employer", "Phone"]:
            val = Prompt.ask(f"  {field} (leave blank to skip)", default="")
            if val:
                new_meta["facts"][field] = val

        # Email
        email_val = Prompt.ask("  Email (leave blank to skip)", default="")
        if email_val:
            new_meta["emails"].append({
                "email": email_val,
                "source": "manual",
                "verified": False,
                "notes": f"Added via relationship with {meta.get('name', target_name)}",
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
                    new_meta["social"].append({
                        "platform": platform,
                        "username": username,
                        "url": url,
                        "notes": "",
                        "added": now()
                    })

        # Notes
        note_val = Prompt.ask("  Investigation notes (optional)", default="")
        if note_val:
            new_meta["notes"].append({
                "date": now(),
                "content": note_val
            })

        # Create the new target
        write_all_files(linked_name, new_meta)
        console.print(f"\n[green]Target '{linked_name}' created[/green]")
        linked_name_final = linked_name

    else:
        linked_name_final = selection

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
