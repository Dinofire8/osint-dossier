"""
tools.py — external tool runners (theHarvester, mosint)
"""

import json
import re
import subprocess
from pathlib import Path
from rich.console import Console

from modules.helpers import slug, now, target_dir

console = Console()


def run_theharvester(target_name: str, domain: str, meta: dict) -> dict:
    """Run theHarvester against a domain and parse results into meta."""
    console.print(f"\n[cyan]Running theHarvester on {domain}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"harvester-{slug(domain)}"

    harvester_dir = Path.home() / "tools" / "theHarvester"
    if not harvester_dir.exists():
        console.print("[red]theHarvester not found at ~/tools/theHarvester[/red]")
        console.print("[dim]See INSTALL.md for setup instructions[/dim]")
        return meta

    cmd = ["uv", "run", "theHarvester", "-d", domain, "-b", "all", "-f", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]\n")

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, cwd=str(harvester_dir)
        )
        output = result.stdout

        emails_found = re.findall(
            r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", output
        )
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

        new_emails = len(set(emails_found) - existing_emails)
        new_domains = len(set(subdomains_found) - existing_domains)
        console.print(f"[green]Found {new_emails} new emails, {new_domains} new subdomains[/green]")
        (raw_dir / f"harvester-{slug(domain)}.txt").write_text(output)

    except FileNotFoundError:
        console.print("[red]theHarvester not found. Is it installed and in PATH?[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]theHarvester timed out after 120s[/yellow]")
    except Exception as e:
        console.print(f"[red]Unexpected error running theHarvester: {e}[/red]")

    return meta


def run_mosint(target_name: str, email: str, meta: dict) -> dict:
    """Run mosint against an email address and parse all results into meta."""
    console.print(f"\n[cyan]Running mosint on {email}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"mosint-{slug(email)}.json"

    # Run without -s so we capture stdout too, then save manually
    cmd = ["mosint", email, "-o", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]\n")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        # Always save raw stdout
        if result.stdout:
            (raw_dir / f"mosint-{slug(email)}.txt").write_text(result.stdout)

        if out_file.exists():
            try:
                data = json.loads(out_file.read_text())
                added = []

                # Breaches
                for breach in data.get("breaches", []) or []:
                    name = breach.get("Name", str(breach)) if isinstance(breach, dict) else str(breach)
                    existing = {b["name"] for b in meta.get("breaches", [])}
                    if name not in existing:
                        meta.setdefault("breaches", []).append({
                            "name": name,
                            "date": breach.get("BreachDate", "?") if isinstance(breach, dict) else "?",
                            "data_types": ", ".join(breach.get("DataClasses", [])) if isinstance(breach, dict) else "?",
                            "source": "mosint"
                        })
                        added.append(f"breach: {name}")

                # Related emails
                for related in data.get("related_emails", []) or []:
                    related_email = related if isinstance(related, str) else related.get("email", "")
                    if related_email:
                        existing = {e["email"] for e in meta.get("emails", [])}
                        if related_email not in existing:
                            meta.setdefault("emails", []).append({
                                "email": related_email,
                                "source": "mosint (related)",
                                "verified": False,
                                "notes": f"Related to {email}",
                                "added": now()
                            })
                            added.append(f"related email: {related_email}")

                # Social accounts
                socials = data.get("social_media", {}) or {}
                for platform, exists in socials.items():
                    if exists:
                        existing_platforms = {s["platform"].lower() for s in meta.get("social", [])}
                        if platform.lower() not in existing_platforms:
                            meta.setdefault("social", []).append({
                                "platform": platform,
                                "username": email.split("@")[0],
                                "url": "",
                                "notes": "Found via mosint",
                                "added": now()
                            })
                            added.append(f"social: {platform}")

                # DNS / IP info — save as a note
                dns_info = []
                if data.get("ip"):
                    dns_info.append(f"IP: {data['ip']}")
                if data.get("dns"):
                    for record_type, records in (data["dns"] or {}).items():
                        if records:
                            dns_info.append(f"{record_type}: {', '.join(str(r) for r in records)}")

                if dns_info:
                    meta.setdefault("notes", []).append({
                        "date": now(),
                        "content": f"mosint DNS/IP for {email}: " + " | ".join(dns_info)
                    })
                    added.append("DNS/IP info")

                # Save human-readable markdown version of raw output
                md_lines = [
                    f"# mosint — {email}",
                    f"> Run date: {now()}",
                    "",
                ]

                if data.get("ip"):
                    md_lines += ["## IP / Location", ""]
                    md_lines.append(f"- IP: `{data.get('ip')}`")
                    if data.get("city"):
                        md_lines.append(f"- Location: {data.get('city')}, {data.get('country')}")
                    if data.get("org"):
                        md_lines.append(f"- Organisation: {data.get('org')}")
                    md_lines.append("")

                if data.get("dns"):
                    md_lines += ["## DNS Records", ""]
                    for record_type, records in (data["dns"] or {}).items():
                        if records:
                            for r in records:
                                md_lines.append(f"- {record_type}: `{r}`")
                    md_lines.append("")

                socials = data.get("social_media", {}) or {}
                if any(socials.values()):
                    md_lines += ["## Social Media", ""]
                    for platform, exists in socials.items():
                        status = "exists" if exists else "not found"
                        md_lines.append(f"- {platform}: {status}")
                    md_lines.append("")

                if data.get("breaches"):
                    md_lines += ["## Breaches", ""]
                    for b in data["breaches"]:
                        name = b.get("Name", str(b)) if isinstance(b, dict) else str(b)
                        md_lines.append(f"- {name}")
                    md_lines.append("")

                if data.get("related_emails"):
                    md_lines += ["## Related Emails", ""]
                    for r in data["related_emails"]:
                        md_lines.append(f"- `{r}`")
                    md_lines.append("")

                md_path = raw_dir / f"mosint-{slug(email)}.md"
                md_path.write_text("\n".join(md_lines))
                console.print(f"[dim]Markdown report saved to {md_path}[/dim]")

                if added:
                    console.print(f"[green]mosint complete — added: {', '.join(added)}[/green]")
                else:
                    console.print("[green]mosint complete — no new findings to add[/green]")

            except json.JSONDecodeError as e:
                console.print(f"[yellow]Could not parse mosint JSON: {e}[/yellow]")
        else:
            console.print("[yellow]No JSON output file found — check raw text output[/yellow]")
            if result.stdout:
                console.print(result.stdout)

    except FileNotFoundError:
        console.print("[red]mosint not found. Is it installed and in PATH?[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]mosint timed out[/yellow]")
    except Exception as e:
        console.print(f"[red]Unexpected error running mosint: {e}[/red]")

    return meta
