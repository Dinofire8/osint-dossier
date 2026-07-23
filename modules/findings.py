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


# ── Nav helpers (mirrors menus.py) ───────────────────────────────────────────

def _select(prompt, choices, **kw):
    try:
        return questionary.select(prompt, choices=choices, **kw).ask()
    except KeyboardInterrupt:
        return None

def _ask(prompt, default=""):
    try:
        val = Prompt.ask(prompt, default=default)
        return "" if val.strip().lower() == "q" else val
    except KeyboardInterrupt:
        return ""

def _confirm(prompt, default=True):
    try:
        return Confirm.ask(prompt, default=default)
    except KeyboardInterrupt:
        return False


def add_email(target_name: str, meta: dict) -> dict:
    console.print()
    email = _ask("Email address (leave blank to go back)")
    if not email:
        return meta

    source = _ask("Source (e.g. Google, LinkedIn, theHarvester)", default="manual")
    verified = _confirm("Verified?", default=False)
    notes = _ask("Notes (optional)", default="")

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
    domain = _ask("Domain or subdomain (leave blank to go back)")
    if not domain:
        return meta

    dtype = _select("Type:", choices=["domain", "subdomain", "ip", "Back"])
    if not dtype or dtype == "Back":
        return meta

    source = _ask("Source", default="manual")
    notes = _ask("Notes (optional)", default="")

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
    platform = _select("Platform:", choices=SOCIAL_PLATFORMS + ["Back"])
    if not platform or platform == "Back":
        return meta

    username = _ask("Username (leave blank to go back)")
    if not username:
        return meta

    url = _ask("URL (optional)", default="")
    notes = _ask("Notes (optional)", default="")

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
    name = _ask("Breach name (leave blank to go back)")
    if not name:
        return meta

    date = _ask("Breach date (optional)", default="?")
    data_types = _ask("Data types (e.g. emails, passwords, phone)", default="?")
    source = _ask("Source (e.g. HIBP, manual)", default="manual")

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
    dob = _ask(f"  Date of birth (YYYY-MM-DD)", default=current_dob)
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
            age_val = _ask("  Age", default=existing_meta.get("facts", {}).get("Age", ""))
            if age_val:
                existing_meta["facts"]["Age"] = age_val
    else:
        age_val = _ask("  Age (leave blank to skip)", default=existing_meta.get("facts", {}).get("Age", ""))
        if age_val:
            existing_meta["facts"]["Age"] = age_val

    # Core facts
    for field in ["Location", "Employer", "Phone"]:
        current = existing_meta.get("facts", {}).get(field, "")
        val = _ask(f"  {field}", default=current)
        if val:
            existing_meta["facts"][field] = val

    # Email
    email_val = _ask("  Email (leave blank to skip)", default="")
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
    if _confirm("  Add social media profiles?", default=False):
        while True:
            platform = _select(
                "  Platform:",
                choices=SOCIAL_PLATFORMS + ["Done"]
            )
            if not platform or platform == "Done":
                break
            username = _ask("  Username", default="")
            url = _ask("  URL (optional)", default="")
            if username:
                existing_meta.setdefault("social", []).append({
                    "platform": platform,
                    "username": username,
                    "url": url,
                    "notes": "",
                    "added": now()
                })

    # Notes
    note_val = _ask("  Investigation notes (optional)", default="")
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
    selection = _select("Link to existing person or add new:", choices=choices)

    if not selection or selection == "Back":
        return meta

    # ── Relationship type first ──────────────────────────────────────────────
    rel_type = _select(
        "Relationship type:",
        choices=RELATIONSHIP_TYPES + ["Back"]
    )
    if not rel_type or rel_type == "Back":
        return meta

    # ── Person details ───────────────────────────────────────────────────────
    if selection == "Add new person":
        linked_name = _ask("Full name (leave blank to go back)")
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

        dob = _ask("  Date of birth (YYYY-MM-DD)", default="")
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
                age_val = _ask("  Age", default="")
                if age_val:
                    person["facts"]["Age"] = age_val
        else:
            age_val = _ask("  Age", default="")
            if age_val:
                person["facts"]["Age"] = age_val

        for field in ["Location", "Employer", "Phone"]:
            val = _ask(f"  {field}", default="")
            if val:
                person["facts"][field] = val

        email_val = _ask("  Email", default="")
        if email_val:
            person["emails"].append({
                "email": email_val,
                "source": "manual",
                "verified": False,
                "added": now()
            })

        if _confirm("  Add social media?", default=False):
            while True:
                platform = _select(
                    "  Platform:",
                    choices=SOCIAL_PLATFORMS + ["Done"]
                )
                if not platform or platform == "Done":
                    break
                username = _ask("  Username", default="")
                url = _ask("  URL (optional)", default="")
                if username:
                    person["social"].append({
                        "platform": platform,
                        "username": username,
                        "url": url,
                        "added": now()
                    })

        person["notes"] = _ask("  Notes about this person", default="")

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
        notes = _ask("Notes about this relationship (optional)", default="")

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
    content = _ask("Note (leave blank to go back)")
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
    alias = _ask("Alias / username (leave blank to go back)")
    if not alias:
        return meta

    context = _select("Context:", choices=ALIAS_CONTEXTS)
    if not context:
        return meta

    platform = _ask("Platform or site (optional)", default="")
    url = _ask("URL or profile link (optional)", default="")
    confidence = _select("Confidence:", choices=CONFIDENCE_LEVELS)
    if not confidence:
        return meta
    source = _ask("Source", default="manual")
    notes = _ask("Notes (optional)", default="")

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
    address = _ask("Address (leave blank to go back)")
    if not address:
        return meta

    addr_type = _select("Type:", choices=ADDRESS_TYPES)
    if not addr_type:
        return meta

    date_from = _ask("Date from (YYYY-MM or approximate)", default="")
    date_to   = _ask("Date to (leave blank if current)", default="")
    confidence = _select("Confidence:", choices=CONFIDENCE_LEVELS)
    if not confidence:
        return meta
    source = _ask("Source", default="manual")
    notes  = _ask("Notes (optional)", default="")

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
    plate = _ask("Plate / registration (leave blank to go back)")
    if not plate:
        return meta

    vtype = _select("Vehicle type:", choices=VEHICLE_TYPES)
    if not vtype:
        return meta

    make  = _ask("Make (e.g. Ford)", default="")
    model = _ask("Model (e.g. Focus)", default="")
    year  = _ask("Year", default="")
    colour = _ask("Colour", default="")
    registered_to = _ask("Registered to (if known)", default="")
    confidence = _select("Confidence:", choices=CONFIDENCE_LEVELS)
    if not confidence:
        return meta
    source = _ask("Source", default="manual")
    notes  = _ask("Notes (optional)", default="")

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

    height  = _ask("  Height (e.g. 6ft 1in / 185cm)", default=existing.get("height", ""))
    build   = _select("  Build:", choices=["(skip)"] + BUILD_TYPES)
    hair    = _select("  Hair colour:", choices=["(skip)"] + HAIR_COLOURS)
    eyes    = _select("  Eye colour:", choices=["(skip)"] + EYE_COLOURS)
    marks   = _ask("  Distinguishing marks / tattoos / scars", default=existing.get("marks", ""))
    last_seen_wearing = _ask("  Last seen wearing", default=existing.get("last_seen_wearing", ""))
    source  = _ask("  Source", default="manual")
    notes   = _ask("  Notes (optional)", default="")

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
    date  = _ask("Date (YYYY-MM-DD or approximate, leave blank to go back)")
    if not date:
        return meta

    title  = _ask("Event title")
    if not title:
        return meta

    detail = _ask("Detail / description (optional)", default="")
    source = _ask("Source", default="manual")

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


# ── Edit / Delete ────────────────────────────────────────────────────────────

def _pick_index(items: list, label_fn) -> int | None:
    """Present a numbered list and return the chosen index, or None."""
    if not items:
        return None
    choices = [f"{i+1}.  {label_fn(item)}" for i, item in enumerate(items)]
    choices.append("Back")
    choice = _select("Select entry:", choices=choices)
    if not choice or choice == "Back":
        return None
    return int(choice.split(".")[0]) - 1


def edit_delete_findings(target_name: str, meta: dict) -> dict:
    """Top-level edit/delete menu — pick a category then an entry."""

    SECTIONS = [
        ("Emails",       "emails",        _label_email),
        ("Social",       "social",        _label_social),
        ("Aliases",      "aliases",       _label_alias),
        ("Addresses",    "addresses",     _label_address),
        ("Vehicles",     "vehicles",      _label_vehicle),
        ("Domains",      "domains",       _label_domain),
        ("Breaches",     "breaches",      _label_breach),
        ("Notes",        "notes",         _label_note),
        ("Relationships","relationships", _label_rel),
        ("Timeline",     "timeline",      _label_event),
    ]

    while True:
        console.print()
        # Build menu showing counts
        choices = []
        for label, key, _ in SECTIONS:
            count = len(meta.get(key, []))
            if count:
                choices.append(questionary.Choice(f"  {label:<16} ({count})", label))
        if not choices:
            console.print("[dim]  No findings to edit yet.[/dim]")
            return meta
        choices.append(questionary.Choice("  Back", "Back"))

        section = _select("Edit / delete which section?", choices=choices)
        if not section or section == "Back":
            return meta

        # Find the matching section
        for label, key, label_fn in SECTIONS:
            if label == section:
                meta = _edit_section(target_name, meta, key, label_fn)
                break

    return meta


def _edit_section(target_name: str, meta: dict, key: str, label_fn) -> dict:
    """Pick an item within a section, then edit or delete it."""
    items = meta.get(key, [])
    if not items:
        console.print("[dim]  Nothing here yet.[/dim]")
        return meta

    idx = _pick_index(items, label_fn)
    if idx is None:
        return meta

    action = _select(
        f"Action:",
        choices=["  Edit", "  Delete", "  Back"]
    )
    if not action or "Back" in action:
        return meta

    if "Delete" in action:
        entry = items[idx]
        console.print(f"\n  [dim]{label_fn(entry)}[/dim]")
        if _confirm("  Delete this entry?", default=False):
            items.pop(idx)
            meta[key] = items
            write_all_files(target_name, meta)
            console.print("  [green]✓[/green] Deleted")

    elif "Edit" in action:
        entry = items[idx]
        edited = _edit_entry(key, entry)
        if edited is not None:
            items[idx] = edited
            meta[key] = items
            write_all_files(target_name, meta)
            console.print("  [green]✓[/green] Saved")

    return meta


def _edit_entry(key: str, entry: dict) -> dict | None:
    """Edit fields of an entry inline, returning updated dict."""
    console.print()

    if key == "emails":
        entry["email"]    = _ask("Email",    default=entry.get("email",""))       or entry["email"]
        entry["source"]   = _ask("Source",   default=entry.get("source",""))
        entry["verified"] = _confirm("Verified?", default=entry.get("verified", False))
        entry["notes"]    = _ask("Notes",    default=entry.get("notes",""))

    elif key == "social":
        entry["platform"] = _ask("Platform", default=entry.get("platform",""))   or entry["platform"]
        entry["username"] = _ask("Username", default=entry.get("username",""))
        entry["url"]      = _ask("URL",      default=entry.get("url",""))
        entry["notes"]    = _ask("Notes",    default=entry.get("notes",""))

    elif key == "aliases":
        entry["alias"]      = _ask("Alias",    default=entry.get("alias",""))    or entry["alias"]
        entry["context"]    = _select("Context:", choices=ALIAS_CONTEXTS) or entry.get("context","")
        entry["platform"]   = _ask("Platform", default=entry.get("platform",""))
        entry["url"]        = _ask("URL",      default=entry.get("url",""))
        entry["confidence"] = _select("Confidence:", choices=CONFIDENCE_LEVELS) or entry.get("confidence","")
        entry["source"]     = _ask("Source",   default=entry.get("source",""))
        entry["notes"]      = _ask("Notes",    default=entry.get("notes",""))

    elif key == "addresses":
        entry["address"]    = _ask("Address",   default=entry.get("address","")) or entry["address"]
        entry["type"]       = _select("Type:",  choices=ADDRESS_TYPES)           or entry.get("type","")
        entry["date_from"]  = _ask("Date from", default=entry.get("date_from",""))
        entry["date_to"]    = _ask("Date to",   default=entry.get("date_to",""))
        entry["confidence"] = _select("Confidence:", choices=CONFIDENCE_LEVELS)  or entry.get("confidence","")
        entry["source"]     = _ask("Source",    default=entry.get("source",""))
        entry["notes"]      = _ask("Notes",     default=entry.get("notes",""))

    elif key == "vehicles":
        entry["plate"]    = _ask("Plate",  default=entry.get("plate",""))        or entry["plate"]
        entry["type"]     = _select("Type:", choices=VEHICLE_TYPES)              or entry.get("type","")
        entry["make"]     = _ask("Make",   default=entry.get("make",""))
        entry["model"]    = _ask("Model",  default=entry.get("model",""))
        entry["year"]     = _ask("Year",   default=entry.get("year",""))
        entry["colour"]   = _ask("Colour", default=entry.get("colour",""))
        entry["confidence"] = _select("Confidence:", choices=CONFIDENCE_LEVELS)  or entry.get("confidence","")
        entry["source"]   = _ask("Source", default=entry.get("source",""))
        entry["notes"]    = _ask("Notes",  default=entry.get("notes",""))

    elif key == "domains":
        entry["domain"]  = _ask("Domain", default=entry.get("domain",""))        or entry["domain"]
        new_dtype = _select("Type:", choices=["domain","subdomain","ip","onion","Back"])
        if new_dtype and new_dtype != "Back":
            entry["type"] = new_dtype
        entry["source"]  = _ask("Source", default=entry.get("source",""))
        entry["notes"]   = _ask("Notes",  default=entry.get("notes",""))

    elif key == "breaches":
        entry["name"]       = _ask("Breach name",  default=entry.get("name",""))  or entry["name"]
        entry["date"]       = _ask("Date",         default=entry.get("date",""))
        entry["data_types"] = _ask("Data types",   default=entry.get("data_types",""))
        entry["source"]     = _ask("Source",       default=entry.get("source",""))

    elif key == "notes":
        entry["content"] = _ask("Note", default=entry.get("content",""))         or entry["content"]

    elif key == "timeline":
        entry["date"]   = _ask("Date",   default=entry.get("date",""))            or entry["date"]
        entry["title"]  = _ask("Title",  default=entry.get("title",""))           or entry["title"]
        entry["detail"] = _ask("Detail", default=entry.get("detail",""))
        entry["source"] = _ask("Source", default=entry.get("source",""))

    elif key == "relationships":
        p = entry.get("person", {})
        console.print(f"  [dim]Editing relationship with {p.get('name','?')}[/dim]")
        entry["type"]          = _select("Relationship type:", choices=RELATIONSHIP_TYPES) or entry.get("type","")
        p["notes"]             = _ask("Notes", default=p.get("notes",""))
        entry["person"]        = p

    return entry


# ── Label helpers ─────────────────────────────────────────────────────────────

def _label_email(e):
    v = "✓" if e.get("verified") else "—"
    return f"{e.get('email','?')}  [{v}]  {e.get('source','')}"

def _label_social(e):
    u = e.get("username") or "no username"
    return f"{e.get('platform','?')}  {u}  {e.get('url','')}"

def _label_alias(e):
    return f"{e.get('alias','?')}  [{e.get('context','?')}]  {e.get('platform','')}"

def _label_address(e):
    return f"{e.get('address','?')}  [{e.get('type','?')}]  {e.get('date_from','')}→{e.get('date_to','')}"

def _label_vehicle(e):
    desc = " ".join(filter(None,[e.get("year"),e.get("colour"),e.get("make"),e.get("model")]))
    return f"{e.get('plate','?')}  {desc}"

def _label_domain(e):
    return f"{e.get('domain','?')}  [{e.get('type','?')}]"

def _label_breach(e):
    return f"{e.get('name','?')}  {e.get('date','?')}"

def _label_note(e):
    content = e.get("content","")
    return f"{e.get('date','?')}  {content[:60]}{'...' if len(content)>60 else ''}"

def _label_rel(e):
    p = e.get("person",{})
    return f"{p.get('name','?')}  [{e.get('type','?')}]"

def _label_event(e):
    return f"{e.get('date','?')}  {e.get('title','?')}"
