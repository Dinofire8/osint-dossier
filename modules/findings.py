"""
findings.py — functions for adding OSINT findings to a target
"""

import questionary
from rich.console import Console
from rich.prompt import Prompt, Confirm

from modules.config import (
    RELATIONSHIP_TYPES, SOCIAL_PLATFORMS, ALIAS_CONTEXTS,
    ADDRESS_TYPES, CONFIDENCE_LEVELS, VEHICLE_TYPES,
    BUILD_TYPES, HAIR_COLOURS, EYE_COLOURS,
)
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
    # Exclude current target from list
    current_name = meta.get("name", target_name)
    other_names = [n for n in all_names if n != current_name]

    choices = other_names + ["Add new person", "Back"]
    selection = questionary.select("Link to existing person or add new:", choices=choices).ask()

    if not selection or selection == "Back":
        return meta

    # ── Relationship type first ──────────────────────────────────────────────
    rel_type = questionary.select(
        "Relationship type:",
        choices=RELATIONSHIP_TYPES + ["Back"]
    ).ask()
    if not rel_type or rel_type == "Back":
        return meta

    # ── Person details ───────────────────────────────────────────────────────
    if selection == "Add new person":
        linked_name = Prompt.ask("Full name (leave blank to go back)")
        if not linked_name:
            return meta

        person = {
            "name": linked_name,
            "relationship": rel_type,
            "facts": {},
            "emails": [],
            "social": [],
            "notes": "",
        }

        console.print(f"\n[dim]--- What do you know about {linked_name}? (leave blank to skip) ---[/dim]\n")

        dob = Prompt.ask("  Date of birth (YYYY-MM-DD)", default="")
        if dob:
            person["facts"]["DOB"] = dob
            try:
                import datetime
                birth = datetime.date.fromisoformat(dob)
                today = datetime.date.today()
                age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
                person["facts"]["Age"] = str(age)
                console.print(f"  [dim]Age calculated: {age}[/dim]")
            except ValueError:
                age_val = Prompt.ask("  Age", default="")
                if age_val:
                    person["facts"]["Age"] = age_val
        else:
            age_val = Prompt.ask("  Age", default="")
            if age_val:
                person["facts"]["Age"] = age_val

        for field in ["Location", "Employer", "Phone"]:
            val = Prompt.ask(f"  {field}", default="")
            if val:
                person["facts"][field] = val

        email_val = Prompt.ask("  Email", default="")
        if email_val:
            person["emails"].append({
                "email": email_val,
                "source": "manual",
                "verified": False,
                "added": now()
            })

        if Confirm.ask("  Add social media?", default=False):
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
                    person["social"].append({
                        "platform": platform,
                        "username": username,
                        "url": url,
                        "added": now()
                    })

        person["notes"] = Prompt.ask("  Notes about this person", default="")

        meta.setdefault("relationships", []).append({
            "type": rel_type,
            "person": person,
            "added": now()
        })

        # No back-link for brand new people — they don't have a target file yet
        write_all_files(target_name, meta)
        console.print(f"  [green]✓[/green] Relationship added")

    else:
        # ── Link to existing target — write back-link both ways ──────────────
        notes = Prompt.ask("Notes about this relationship (optional)", default="")

        # Load the other target's full meta so we can snapshot their details
        slug_map    = name_to_slug_map()
        linked_slug = slug_map.get(selection)
        other_meta  = load_meta(linked_slug) if linked_slug else {}

        def _person_snapshot(name: str, m: dict, rel: str, note: str) -> dict:
            return {
                "name":         name,
                "relationship": rel,
                "facts":        m.get("facts", {}),
                "emails":       m.get("emails", []),
                "social":       m.get("social", []),
                "notes":        note,
            }

        # Add other person → current target
        meta.setdefault("relationships", []).append({
            "type":   rel_type,
            "person": _person_snapshot(selection, other_meta, rel_type, notes),
            "added":  now()
        })
        write_all_files(target_name, meta)

        # Write back-link: current target → other target
        if linked_slug and linked_slug in list_targets():
            already_linked = any(
                r.get("person", {}).get("name") == current_name
                for r in other_meta.get("relationships", [])
            )
            if not already_linked:
                other_meta.setdefault("relationships", []).append({
                    "type":   rel_type,
                    "person": _person_snapshot(
                        current_name, meta, rel_type,
                        f"Auto-linked from {current_name}"
                    ),
                    "added":  now()
                })
                write_all_files(linked_slug, other_meta)
                console.print(f"  [green]✓[/green] Linked {current_name} ↔ {selection}")
            else:
                console.print(f"  [green]✓[/green] Relationship added (back-link already exists)")
        else:
            console.print(f"  [green]✓[/green] Relationship added")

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


def add_alias(target_name: str, meta: dict) -> dict:
    console.print()
    alias = Prompt.ask("Alias / username (leave blank to go back)")
    if not alias:
        return meta

    context = questionary.select("Context:", choices=ALIAS_CONTEXTS).ask()
    if not context:
        return meta

    platform = Prompt.ask("Platform or site (optional)", default="")
    url = Prompt.ask("URL or profile link (optional)", default="")
    confidence = questionary.select("Confidence:", choices=CONFIDENCE_LEVELS).ask()
    if not confidence:
        return meta
    source = Prompt.ask("Source", default="manual")
    notes = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("aliases", []).append({
        "alias": alias,
        "context": context,
        "platform": platform,
        "url": url,
        "confidence": confidence,
        "source": source,
        "notes": notes,
        "added": now(),
    })
    write_all_files(target_name, meta)
    console.print("[green]Alias added[/green]")
    return meta


def add_address(target_name: str, meta: dict) -> dict:
    console.print()
    address = Prompt.ask("Address (leave blank to go back)")
    if not address:
        return meta

    addr_type = questionary.select("Type:", choices=ADDRESS_TYPES).ask()
    if not addr_type:
        return meta

    date_from = Prompt.ask("Date from (YYYY-MM or approximate)", default="")
    date_to   = Prompt.ask("Date to (leave blank if current)", default="")
    confidence = questionary.select("Confidence:", choices=CONFIDENCE_LEVELS).ask()
    if not confidence:
        return meta
    source = Prompt.ask("Source", default="manual")
    notes  = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("addresses", []).append({
        "address":    address,
        "type":       addr_type,
        "date_from":  date_from,
        "date_to":    date_to or "present",
        "confidence": confidence,
        "source":     source,
        "notes":      notes,
        "added":      now(),
    })
    write_all_files(target_name, meta)
    console.print("[green]Address added[/green]")
    return meta


def add_vehicle(target_name: str, meta: dict) -> dict:
    console.print()
    plate = Prompt.ask("Plate / registration (leave blank to go back)")
    if not plate:
        return meta

    vtype = questionary.select("Vehicle type:", choices=VEHICLE_TYPES).ask()
    if not vtype:
        return meta

    make  = Prompt.ask("Make (e.g. Ford)", default="")
    model = Prompt.ask("Model (e.g. Focus)", default="")
    year  = Prompt.ask("Year", default="")
    colour = Prompt.ask("Colour", default="")
    registered_to = Prompt.ask("Registered to (if known)", default="")
    confidence = questionary.select("Confidence:", choices=CONFIDENCE_LEVELS).ask()
    if not confidence:
        return meta
    source = Prompt.ask("Source", default="manual")
    notes  = Prompt.ask("Notes (optional)", default="")

    meta.setdefault("vehicles", []).append({
        "plate":           plate,
        "type":            vtype,
        "make":            make,
        "model":           model,
        "year":            year,
        "colour":          colour,
        "registered_to":   registered_to,
        "confidence":      confidence,
        "source":          source,
        "notes":           notes,
        "added":           now(),
    })
    write_all_files(target_name, meta)
    console.print("[green]Vehicle added[/green]")
    return meta


def add_physical(target_name: str, meta: dict) -> dict:
    console.print()
    console.print("[dim]--- Physical Description (leave blank to skip any field) ---[/dim]\n")

    existing = meta.get("physical", {})

    height  = Prompt.ask("  Height (e.g. 6ft 1in / 185cm)", default=existing.get("height", ""))
    build   = questionary.select("  Build:", choices=["(skip)"] + BUILD_TYPES).ask()
    hair    = questionary.select("  Hair colour:", choices=["(skip)"] + HAIR_COLOURS).ask()
    eyes    = questionary.select("  Eye colour:", choices=["(skip)"] + EYE_COLOURS).ask()
    marks   = Prompt.ask("  Distinguishing marks / tattoos / scars", default=existing.get("marks", ""))
    last_seen_wearing = Prompt.ask("  Last seen wearing", default=existing.get("last_seen_wearing", ""))
    source  = Prompt.ask("  Source", default="manual")
    notes   = Prompt.ask("  Notes (optional)", default="")

    physical = {
        "height":             height,
        "build":              build if build != "(skip)" else existing.get("build", ""),
        "hair":               hair  if hair  != "(skip)" else existing.get("hair", ""),
        "eyes":               eyes  if eyes  != "(skip)" else existing.get("eyes", ""),
        "marks":              marks,
        "last_seen_wearing":  last_seen_wearing,
        "source":             source,
        "notes":              notes,
        "updated":            now(),
    }
    # Remove empty fields
    meta["physical"] = {k: v for k, v in physical.items() if v}
    write_all_files(target_name, meta)
    console.print("[green]Physical description saved[/green]")
    return meta


def add_timeline_event(target_name: str, meta: dict) -> dict:
    console.print()
    date  = Prompt.ask("Date (YYYY-MM-DD or approximate, leave blank to go back)")
    if not date:
        return meta

    title  = Prompt.ask("Event title")
    if not title:
        return meta

    detail = Prompt.ask("Detail / description (optional)", default="")
    source = Prompt.ask("Source", default="manual")

    meta.setdefault("timeline", []).append({
        "date":   date,
        "title":  title,
        "detail": detail,
        "source": source,
        "added":  now(),
    })
    # Keep timeline sorted
    meta["timeline"].sort(key=lambda e: e.get("date", ""))
    write_all_files(target_name, meta)
    console.print("[green]Timeline event added[/green]")
    return meta


def sync_all_relationships():
    """
    Two-pass sync:
    1. Refresh person snapshots (facts/emails) from live target data
    2. Create missing back-links between targets that reference each other
    """
    from modules.meta import list_targets, load_meta
    from modules.markdown import write_all_files as _write

    targets  = list_targets()
    slug_map = {load_meta(t).get("name", t): t for t in targets}
    name_map = {t: load_meta(t).get("name", t) for t in targets}
    updated  = 0

    # ── Pass 1: refresh snapshots ────────────────────────────────────────────
    for t in targets:
        meta    = load_meta(t)
        changed = False
        for r in meta.get("relationships", []):
            p           = r.get("person", {})
            linked_name = p.get("name")
            if not linked_name:
                continue
            linked_slug = slug_map.get(linked_name)
            if not linked_slug:
                continue
            linked_meta = load_meta(linked_slug)
            new_facts   = linked_meta.get("facts",  {})
            new_emails  = linked_meta.get("emails", [])
            if p.get("facts") != new_facts or p.get("emails") != new_emails:
                p["facts"]  = new_facts
                p["emails"] = new_emails
                changed = True
        if changed:
            _write(t, meta)
            updated += 1

    # ── Pass 2: create missing back-links ────────────────────────────────────
    for t in targets:
        meta     = load_meta(t)
        my_name  = name_map[t]

        for r in meta.get("relationships", []):
            linked_name = r.get("person", {}).get("name")
            if not linked_name:
                continue
            linked_slug = slug_map.get(linked_name)
            if not linked_slug or linked_slug == t:
                continue

            # Check whether the other target already has a back-link to us
            other_meta = load_meta(linked_slug)
            already    = any(
                rel.get("person", {}).get("name") == my_name
                for rel in other_meta.get("relationships", [])
            )
            if already:
                continue

            # Create the back-link
            other_meta.setdefault("relationships", []).append({
                "type":   r.get("type", "linked-to"),
                "person": {
                    "name":         my_name,
                    "relationship": r.get("type", "linked-to"),
                    "facts":        meta.get("facts",  {}),
                    "emails":       meta.get("emails", []),
                    "social":       [],
                    "notes":        f"Auto back-link from {my_name}",
                },
                "added": now(),
            })
            _write(linked_slug, other_meta)
            updated += 1

    return updated
