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
    """Run mosint against an email address and parse results into meta."""
    console.print(f"\n[cyan]Running mosint on {email}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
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
                        "name": breach.get("Name", str(breach)) if isinstance(breach, dict) else str(breach),
                        "date": breach.get("BreachDate", "?") if isinstance(breach, dict) else "?",
                        "data_types": ", ".join(breach.get("DataClasses", [])) if isinstance(breach, dict) else "?",
                        "source": "mosint"
                    })
                console.print("[green]mosint complete — results saved[/green]")
            except json.JSONDecodeError as e:
                console.print(f"[yellow]Could not parse mosint JSON output: {e}[/yellow]")
        else:
            console.print(result.stdout)
            console.print("[green]mosint complete[/green]")

    except FileNotFoundError:
        console.print("[red]mosint not found. Is it installed and in PATH?[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]mosint timed out[/yellow]")
    except Exception as e:
        console.print(f"[red]Unexpected error running mosint: {e}[/red]")

    return meta
