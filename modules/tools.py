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


def _save_mosint_pdf(data: dict, email: str, raw_dir: Path, run_time: str):
    """Generate a PDF report from mosint JSON data using reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

    pdf_path = raw_dir / f"mosint-{slug(email)}.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=18, spaceAfter=6)
    h2_style = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, spaceBefore=14, spaceAfter=4)
    body_style = ParagraphStyle("body", parent=styles["Normal"], fontSize=10, spaceAfter=3)
    mono_style = ParagraphStyle("mono", parent=styles["Code"], fontSize=9, spaceAfter=3)

    story = []

    story.append(Paragraph(f"mosint Report — {email}", title_style))
    story.append(Paragraph(f"Run: {run_time}", body_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 0.3*cm))

    # IP / Location
    if data.get("ip"):
        story.append(Paragraph("IP / Location", h2_style))
        rows = [["Field", "Value"]]
        for field in ["ip", "city", "region", "country", "org", "timezone"]:
            val = data.get(field)
            if val:
                rows.append([field.title(), str(val)])
        t = Table(rows, colWidths=[4*cm, 12*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f5f5f5"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3*cm))

    # DNS Records
    if data.get("dns"):
        story.append(Paragraph("DNS Records", h2_style))
        rows = [["Type", "Value"]]
        for record_type, records in (data["dns"] or {}).items():
            if records:
                for r in records:
                    rows.append([record_type, str(r)])
        if len(rows) > 1:
            t = Table(rows, colWidths=[3*cm, 13*cm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f5f5f5"), colors.white]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.3*cm))

    # Social Media
    socials = data.get("social_media", {}) or {}
    if socials:
        story.append(Paragraph("Social Media", h2_style))
        rows = [["Platform", "Status"]]
        for platform, exists in socials.items():
            rows.append([platform, "Found" if exists else "Not found"])
        t = Table(rows, colWidths=[6*cm, 10*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f5f5f5"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3*cm))

    # Breaches
    if data.get("breaches"):
        story.append(Paragraph("Data Breaches", h2_style))
        rows = [["Breach", "Date", "Data Types"]]
        for b in data["breaches"]:
            if isinstance(b, dict):
                rows.append([
                    b.get("Name", "?"),
                    b.get("BreachDate", "?"),
                    ", ".join(b.get("DataClasses", []))
                ])
            else:
                rows.append([str(b), "?", "?"])
        t = Table(rows, colWidths=[5*cm, 3*cm, 8*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#fff0f0"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3*cm))

    # Related Emails
    if data.get("related_emails"):
        story.append(Paragraph("Related Emails", h2_style))
        for r in data["related_emails"]:
            story.append(Paragraph(str(r), mono_style))

    doc.build(story)
    return pdf_path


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

                # Save as PDF report
                try:
                    _save_mosint_pdf(data, email, raw_dir, now())
                    console.print(f"[dim]PDF report saved to {raw_dir}/mosint-{slug(email)}.pdf[/dim]")
                except Exception as pdf_err:
                    console.print(f"[yellow]Could not generate PDF: {pdf_err}[/yellow]")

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
