"""
tools.py — external tool runners (theHarvester, mosint)
"""

import json
import re
import subprocess
import shutil
from pathlib import Path
from rich.console import Console

from modules.helpers import slug, now, target_dir

console = Console()


def run_theharvester(target_name: str, domain: str, meta: dict) -> dict:
    """Run theHarvester against a domain and parse results into meta."""
    import shutil
    console.print(f"\n[cyan]Running theHarvester on {domain}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"harvester-{slug(domain)}"

    # Support both system install and ~/tools/theHarvester uv install
    harvester_dir = Path.home() / "theHarvester"
    uv_dir        = Path.home() / "tools" / "theHarvester"

    # Use sources that work without API keys
    FREE_SOURCES = "bing,crtsh,dnsdumpster,hackertarget,rapiddns,urlscan"

    if shutil.which("theHarvester"):
        cmd      = ["theHarvester", "-d", domain, "-b", FREE_SOURCES, "-f", str(out_file)]
        cwd      = None
    elif uv_dir.exists():
        cmd      = ["uv", "run", "theHarvester", "-d", domain, "-b", FREE_SOURCES, "-f", str(out_file)]
        cwd      = str(uv_dir)
    elif harvester_dir.exists():
        cmd      = ["uv", "run", "theHarvester", "-d", domain, "-b", FREE_SOURCES, "-f", str(out_file)]
        cwd      = str(harvester_dir)
    else:
        console.print("[red]theHarvester not found[/red]")
        console.print("[dim]Install: sudo pacman -S theharvester  or  see INSTALL.md[/dim]")
        return meta

    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(
            cmd, timeout=120, label=f"Harvesting {domain}...",
            extra_kwargs={"cwd": cwd} if cwd else None
        )
        output = result.stdout

        emails_found = re.findall(
            r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", output
        )
        subdomains_found = re.findall(r"(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}", output)
        subdomains_found = [s for s in subdomains_found if s != domain and s.endswith("." + domain)]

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

    def make_table(rows, col_widths):
        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f5f5f5"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]))
        return t

    story = []
    story.append(Paragraph(f"mosint Report", title_style))
    story.append(Paragraph(f"Target: {email}", body_style))
    story.append(Paragraph(f"Run: {run_time}", body_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 0.3*cm))

    # Email verification
    story.append(Paragraph("Email Verification", h2_style))
    verified = "Yes" if data.get("verified") else "No"
    story.append(Paragraph(f"Verified: {verified}", body_style))
    story.append(Spacer(1, 0.2*cm))

    # IP / Location from ipapi
    ipapi = data.get("ipapi") or {}
    if ipapi.get("ip"):
        story.append(Paragraph("IP / Location", h2_style))
        rows = [["Field", "Value"]]
        for field, label in [
            ("ip", "IP Address"), ("city", "City"), ("region", "Region"),
            ("country_name", "Country"), ("org", "Organisation"),
            ("timezone", "Timezone"), ("asn", "ASN"),
        ]:
            val = ipapi.get(field)
            if val:
                rows.append([label, str(val)])
        story.append(make_table(rows, [4*cm, 12*cm]))
        story.append(Spacer(1, 0.3*cm))

    # Social media
    socials = {
        "Twitter": data.get("twitter_exists"),
        "Instagram": data.get("instagram_exists"),
        "Spotify": data.get("spotify_exists"),
    }
    story.append(Paragraph("Social Media", h2_style))
    rows = [["Platform", "Status"]]
    for platform, exists in socials.items():
        rows.append([platform, "Found" if exists else "Not found"])
    story.append(make_table(rows, [6*cm, 10*cm]))
    story.append(Spacer(1, 0.3*cm))

    # DNS Records
    dns_records = data.get("dns_records") or []
    if dns_records:
        story.append(Paragraph("DNS Records", h2_style))
        rows = [["Type", "Value"]]
        for record in dns_records:
            rows.append([record.get("Type", "?"), record.get("Value", "?")])
        story.append(make_table(rows, [2.5*cm, 13.5*cm]))
        story.append(Spacer(1, 0.3*cm))

    # EmailRep details
    emailrep = (data.get("emailrep") or {}).get("details") or {}
    if any(emailrep.values()):
        story.append(Paragraph("Email Reputation", h2_style))
        rows = [["Check", "Result"]]
        labels = {
            "blacklisted": "Blacklisted",
            "malicious_activity": "Malicious Activity",
            "credentials_leaked": "Credentials Leaked",
            "data_breach": "Data Breach",
            "disposable": "Disposable",
            "spam": "Spam",
            "spoofable": "Spoofable",
        }
        for key, label in labels.items():
            val = emailrep.get(key)
            if val is not None:
                rows.append([label, "Yes" if val else "No"])
        if len(rows) > 1:
            story.append(make_table(rows, [7*cm, 9*cm]))
            story.append(Spacer(1, 0.3*cm))

    # HaveIBeenPwned
    hibp = data.get("haveibeenpwned")
    if hibp:
        story.append(Paragraph("HaveIBeenPwned Breaches", h2_style))
        if isinstance(hibp, list):
            rows = [["Breach", "Date", "Data Types"]]
            for b in hibp:
                if isinstance(b, dict):
                    rows.append([
                        b.get("Name", "?"),
                        b.get("BreachDate", "?"),
                        ", ".join(b.get("DataClasses", []))
                    ])
            story.append(make_table(rows, [5*cm, 3*cm, 8*cm]))
        else:
            story.append(Paragraph(str(hibp), body_style))
        story.append(Spacer(1, 0.3*cm))

    # BreachDirectory
    bd = data.get("breachdirectory") or {}
    if bd.get("found", 0) > 0:
        story.append(Paragraph("BreachDirectory Results", h2_style))
        story.append(Paragraph(f"Found: {bd['found']} records", body_style))

    # Hunter.io
    hunter = (data.get("hunter") or {}).get("data") or {}
    hunter_emails = hunter.get("emails") or []
    if hunter_emails:
        story.append(Paragraph("Hunter.io Related Emails", h2_style))
        rows = [["Email", "Type", "Confidence"]]
        for e in hunter_emails:
            rows.append([e.get("value", "?"), e.get("type", "?"), str(e.get("confidence", "?"))])
        story.append(make_table(rows, [7*cm, 4*cm, 5*cm]))
        story.append(Spacer(1, 0.3*cm))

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
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(cmd, timeout=60, label=f"Running mosint on {email}...")

        # Always save raw stdout
        if result.stdout:
            (raw_dir / f"mosint-{slug(email)}.txt").write_text(result.stdout)

        if out_file.exists():
            try:
                data = json.loads(out_file.read_text())
                added = []

                # Breaches from HaveIBeenPwned
                hibp = data.get("haveibeenpwned") or []
                if isinstance(hibp, list):
                    for breach in hibp:
                        name = breach.get("Name", str(breach)) if isinstance(breach, dict) else str(breach)
                        existing = {b["name"] for b in meta.get("breaches", [])}
                        if name not in existing:
                            meta.setdefault("breaches", []).append({
                                "name": name,
                                "date": breach.get("BreachDate", "?") if isinstance(breach, dict) else "?",
                                "data_types": ", ".join(breach.get("DataClasses", [])) if isinstance(breach, dict) else "?",
                                "source": "HIBP via mosint"
                            })
                            added.append(f"breach: {name}")

                # Social accounts
                social_map = {
                    "Twitter": data.get("twitter_exists"),
                    "Instagram": data.get("instagram_exists"),
                    "Spotify": data.get("spotify_exists"),
                }
                for platform, exists in social_map.items():
                    if exists:
                        existing_platforms = {s["platform"].lower() for s in meta.get("social", [])}
                        if platform.lower() not in existing_platforms:
                            meta.setdefault("social", []).append({
                                "platform": platform,
                                "username": "",
                                "url": "",
                                "notes": f"Account exists for {email} (confirmed by mosint — username unknown)",
                                "added": now()
                            })
                            added.append(f"social: {platform} (account exists)")

                # IP info from ipapi — save as note
                ipapi = data.get("ipapi") or {}
                if ipapi.get("ip"):
                    ip_note = (
                        f"mosint IP for {email}: {ipapi.get('ip')} | "
                        f"{ipapi.get('city')}, {ipapi.get('region')}, {ipapi.get('country_name')} | "
                        f"Org: {ipapi.get('org')} | ASN: {ipapi.get('asn')}"
                    )
                    meta.setdefault("notes", []).append({
                        "date": now(),
                        "content": ip_note
                    })
                    added.append("IP/location info")

                # Hunter related emails
                hunter_emails = ((data.get("hunter") or {}).get("data") or {}).get("emails") or []
                for e in hunter_emails:
                    addr = e.get("value", "") if isinstance(e, dict) else str(e)
                    if addr:
                        existing = {em["email"] for em in meta.get("emails", [])}
                        if addr not in existing:
                            meta.setdefault("emails", []).append({
                                "email": addr,
                                "source": "Hunter.io via mosint",
                                "verified": False,
                                "notes": "Related email found by mosint",
                                "added": now()
                            })
                            added.append(f"related email: {addr}")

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


def run_sherlock(target_name: str, username: str, meta: dict) -> dict:
    """Run sherlock against a username and parse found profiles into social."""
    import shutil
    console.print(f"\n[cyan]Running sherlock on {username}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"sherlock-{slug(username)}.txt"

    if not shutil.which("sherlock"):
        console.print("[red]sherlock not found.[/red]")
        console.print("[dim]Install: pipx install sherlock-project[/dim]")
        return meta

    cmd = ["sherlock", username, "--output", str(out_file), "--print-found"]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(cmd, timeout=120, label=f"Hunting {username} across platforms...")
        output = result.stdout

        # Parse lines like: [+] SiteName: https://site.com/username
        found = re.findall(r"\[\+\]\s+(.+?):\s+(https?://\S+)", output)

        existing_urls = {s.get("url","") for s in meta.get("social", [])}
        existing_platforms = {s.get("platform","").lower() for s in meta.get("social", [])}
        added = []

        for site_name, url in found:
            site_name = site_name.strip()
            if url not in existing_urls and site_name.lower() not in existing_platforms:
                meta.setdefault("social", []).append({
                    "platform": site_name,
                    "username": username,
                    "url": url,
                    "notes": f"Found by sherlock",
                    "added": now(),
                })
                added.append(site_name)

        out_file.write_text(output)

        if added:
            console.print(f"  [green]✓[/green] Found {len(added)} profiles: {', '.join(added[:6])}{'...' if len(added) > 6 else ''}")
        else:
            console.print("  [dim]No new profiles found[/dim]")

    except FileNotFoundError:
        console.print("[red]sherlock not found[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]sherlock timed out after 120s[/yellow]")
    except Exception as e:
        console.print(f"[red]Error running sherlock: {e}[/red]")

    return meta


def run_h8mail(target_name: str, email: str, meta: dict) -> dict:
    """Run h8mail against an email and parse breach results into meta."""
    import shutil
    console.print(f"\n[cyan]Running h8mail on {email}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"h8mail-{slug(email)}.json"

    if not shutil.which("h8mail"):
        console.print("[red]h8mail not found.[/red]")
        console.print("[dim]Install: pipx install h8mail[/dim]")
        return meta

    cmd = ["h8mail", "-t", email, "--json", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(cmd, timeout=60, label=f"Searching breach databases for {email}...")

        if out_file.exists():
            try:
                data = json.loads(out_file.read_text())
                added = []

                # h8mail JSON structure: list of targets, each with "data" list of [source, value] pairs
                targets_data = data if isinstance(data, list) else data.get("targets", [])
                existing_breaches = {b["name"].lower() for b in meta.get("breaches", [])}

                for entry in targets_data:
                    pairs = entry.get("data", [])
                    for pair in pairs:
                        if not isinstance(pair, list) or len(pair) < 2:
                            continue
                        source, value = str(pair[0]), str(pair[1])
                        source_lower = source.lower()

                        # Skip generic entries
                        if source_lower in ("target", "email", "") or not value:
                            continue

                        if source_lower not in existing_breaches:
                            meta.setdefault("breaches", []).append({
                                "name":       source,
                                "date":       "?",
                                "data_types": value[:120],
                                "source":     "h8mail",
                                "added":      now(),
                            })
                            existing_breaches.add(source_lower)
                            added.append(source)

                if added:
                    console.print(f"  [green]✓[/green] Found {len(added)} breach records: {', '.join(added[:4])}{'...' if len(added) > 4 else ''}")
                else:
                    console.print("  [dim]No new breach records found[/dim]")

            except (json.JSONDecodeError, KeyError) as e:
                console.print(f"[yellow]Could not parse h8mail output: {e}[/yellow]")
                if result.stdout:
                    (raw_dir / f"h8mail-{slug(email)}.txt").write_text(result.stdout)
        else:
            console.print("[yellow]No JSON output — saving raw text[/yellow]")
            if result.stdout:
                (raw_dir / f"h8mail-{slug(email)}.txt").write_text(result.stdout)

    except FileNotFoundError:
        console.print("[red]h8mail not found[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]h8mail timed out after 60s[/yellow]")
    except Exception as e:
        console.print(f"[red]Error running h8mail: {e}[/red]")

    return meta


def _check_tor() -> bool:
    """Check if Tor is running on localhost:9050."""
    import socket
    try:
        s = socket.create_connection(("127.0.0.1", 9050), timeout=2)
        s.close()
        return True
    except (ConnectionRefusedError, OSError):
        return False


def _run_with_spinner(cmd: list, timeout: int, label: str, extra_kwargs: dict = None) -> subprocess.CompletedProcess:
    """Run a subprocess while showing a rich spinner. Returns CompletedProcess."""
    import threading
    from rich.live import Live
    from rich.text import Text

    result_holder = [None]
    error_holder  = [None]
    kwargs = {"capture_output": True, "text": True, "timeout": timeout}
    if extra_kwargs:
        kwargs.update(extra_kwargs)

    def _run():
        try:
            result_holder[0] = subprocess.run(cmd, **kwargs)
        except Exception as e:
            error_holder[0] = e

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    frames = ["⠋","⠙","⠹","⠸","⠼","⠴","⠦","⠧","⠇","⠏"]
    i = 0
    with Live(console=console, refresh_per_second=10) as live:
        while thread.is_alive():
            live.update(Text.assemble(
                (f"  {frames[i % len(frames)]} ", "cyan"), (label, "dim")
            ))
            thread.join(0.1)
            i += 1

    if error_holder[0]:
        raise error_holder[0]
    return result_holder[0]


def run_onionsearch(target_name: str, query: str, meta: dict) -> dict:
    """Run onionsearch via Tor and save results as dark web findings."""
    import shutil, csv, io
    console.print(f"\n[cyan]Running onionsearch for '{query}'...[/cyan]")

    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_file = raw_dir / f"onionsearch-{slug(query)}.csv"

    if not shutil.which("onionsearch"):
        console.print("[red]onionsearch not found.[/red]")
        console.print("[dim]Install: pip install onionsearch --break-system-packages[/dim]")
        return meta

    if not _check_tor():
        console.print("[red]Tor is not running on localhost:9050[/red]")
        console.print("[dim]Start Tor: sudo systemctl start tor[/dim]")
        return meta

    cmd = [
        "onionsearch", query,
        "--output", str(out_file),
        "--limit", "1",
        "--engines", "ahmia", "tor66", "haystack",
        "--fields", "name", "link", "engine",
        "--field_delimiter", ",",
    ]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        _run_with_spinner(cmd, timeout=180, label="Searching dark web via Tor (this can take a minute)...")

        # Check output AFTER process completes
        if out_file.exists() and out_file.stat().st_size > 0:
            results = []
            try:
                reader = csv.reader(io.StringIO(out_file.read_text()))
                for row in reader:
                    if len(row) >= 2:
                        name   = row[0].strip()
                        link   = row[1].strip()
                        engine = row[2].strip() if len(row) > 2 else "?"
                        if link.startswith("http"):
                            results.append({"name": name, "link": link, "engine": engine})
            except Exception:
                pass

            if results:
                hits_text = "\n".join(
                    f"  [{r['engine']}] {r['name']} — {r['link']}"
                    for r in results[:20]
                )
                meta.setdefault("notes", []).append({
                    "date":    now(),
                    "content": f"onionsearch '{query}' — {len(results)} result(s)\n{hits_text}",
                })

                existing_domains = {d["domain"] for d in meta.get("domains", [])}
                added_domains = 0
                for r in results:
                    link = r["link"]
                    if ".onion" in link and link not in existing_domains:
                        meta.setdefault("domains", []).append({
                            "domain": link,
                            "type":   "onion",
                            "source": f"onionsearch — {r['engine']}",
                            "notes":  r["name"],
                        })
                        existing_domains.add(link)
                        added_domains += 1

                console.print(f"  [green]✓[/green] {len(results)} results — {added_domains} .onion links saved")
                console.print(f"  [dim]Raw CSV: {out_file}[/dim]")
            else:
                console.print("  [dim]Search complete — no results found for this query[/dim]")
                console.print(f"  [dim]Raw output: {out_file}[/dim]")
        else:
            console.print("  [dim]Search complete — no results found for this query[/dim]")

    except FileNotFoundError:
        console.print("[red]onionsearch not found[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]onionsearch timed out after 180s[/yellow]")
    except Exception as e:
        console.print(f"[red]Error running onionsearch: {e}[/red]")

    return meta


def run_holehe(target_name: str, email: str, meta: dict) -> dict:
    """Run holehe against an email and add discovered platform accounts to social."""
    import shutil
    console.print(f"\n[cyan]Running holehe on {email}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    if not shutil.which("holehe"):
        console.print("[red]holehe not found.[/red]")
        console.print("[dim]Install: pipx install holehe[/dim]")
        return meta

    cmd = ["holehe", "--only-used", "--no-color", email]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(cmd, timeout=120, label=f"Checking platforms for {email}...")
        output = result.stdout or ""

        out_file = raw_dir / f"holehe-{slug(email)}.txt"
        out_file.write_text(output)

        # holehe --only-used prints one line per confirmed account: "[+] domain.com"
        # (the "[+] Email used" legend line is excluded by requiring a dotted domain).
        found = re.findall(r"\[\+\]\s+(\S+\.\S+)", output)

        existing_platforms = {s.get("platform", "").lower() for s in meta.get("social", [])}
        added = []
        for site in found:
            platform = site.replace(".com", "").replace(".net", "").replace(".org", "").strip()
            if platform.lower() not in existing_platforms:
                meta.setdefault("social", []).append({
                    "platform": platform.capitalize(),
                    "username": "",
                    "url": f"https://{site}",
                    "notes": f"Account exists for {email} (confirmed by holehe — username unknown)",
                    "added": now(),
                })
                existing_platforms.add(platform.lower())
                added.append(platform)

        if added:
            console.print(f"  [green]✓[/green] Found accounts on: {', '.join(added)}")
        else:
            console.print("  [dim]No accounts found[/dim]")
        console.print(f"  [dim]Raw output: {out_file}[/dim]")

    except FileNotFoundError:
        console.print("[red]holehe not found[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]holehe timed out after 120s[/yellow]")
    except Exception as e:
        console.print(f"[red]Error running holehe: {e}[/red]")

    return meta


PHONEINTEL_BIN = Path.home() / "Tools" / "phoneIntel" / ".venv" / "bin" / "phoneintel"


def run_phoneintel(target_name: str, phone: str, meta: dict) -> dict:
    """Run phoneintel --info on a phone number and save results as a note."""
    import shutil
    console.print(f"\n[cyan]Running phoneintel on {phone}...[/cyan]")
    raw_dir = target_dir(target_name) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    bin_path = str(PHONEINTEL_BIN) if PHONEINTEL_BIN.exists() else shutil.which("phoneintel")
    if not bin_path:
        console.print("[red]phoneintel not found.[/red]")
        console.print("[dim]Install: pip install phoneintel  (or see ~/Tools/phoneIntel)[/dim]")
        return meta

    # phoneintel requires E164 format (+<countrycode><number>)
    number = phone.strip()
    if number.startswith("00"):
        # "00" is the standard international dialing prefix — safe to convert to "+"
        number = "+" + number[2:]
    elif not number.startswith("+"):
        # A bare domestic number (e.g. UK "07911123456") has no country code we can
        # infer — guessing one (e.g. by stripping the trunk "0") silently queries the
        # wrong country. Require the user to supply a country code instead.
        console.print(
            "[red]Phone number must include a country code (e.g. +44 7911 123456 or "
            "00447911123456).[/red]"
        )
        return meta

    cmd = [bin_path, "--info", number]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        result = _run_with_spinner(cmd, timeout=60, label=f"Scanning {number}...")
        output = result.stdout or ""

        out_file = raw_dir / f"phoneintel-{slug(phone)}.txt"
        out_file.write_text(output)

        if not output.strip():
            console.print("  [dim]No output returned[/dim]")
            return meta

        # Parse key fields from phoneintel --info output:
        # [-] COUNTRY: United States
        # [-] AREA/STATE: Washington D.C.
        # [-] CARRIER: AT&T
        # [-] INSTAGRAM ACCOUNT REGISTERED: YES
        #     - Time Zone: America/New York
        patterns = {
            "country":   r"\[-\] COUNTRY:\s*(.+)",
            "area":      r"\[-\] AREA/STATE:\s*(.+)",
            "carrier":   r"\[-\] CARRIER:\s*(.+)",
            "instagram": r"\[-\] INSTAGRAM ACCOUNT REGISTERED:\s*(.+)",
            "timezone":  r"- Time Zone:\s*(.+)",
            "continent": r"- Continent:\s*(.+)",
        }
        parsed = {}
        for key, pattern in patterns.items():
            m = re.search(pattern, output, re.IGNORECASE)
            if m:
                val = m.group(1).strip()
                if val.lower() not in ("unknown", "unknow", ""):
                    parsed[key] = val

        if parsed:
            lines = [f"phoneintel scan — {number}"]
            label_map = [
                ("country",   "Country"),
                ("area",      "Area / State"),
                ("carrier",   "Carrier"),
                ("timezone",  "Timezone"),
                ("continent", "Continent"),
                ("instagram", "Instagram registered"),
            ]
            for key, label in label_map:
                if parsed.get(key):
                    lines.append(f"  {label}: {parsed[key]}")

            meta.setdefault("notes", []).append({
                "date":    now(),
                "content": "\n".join(lines),
            })

            facts = meta.get("facts", {})
            if parsed.get("carrier"):
                facts["Phone carrier"] = parsed["carrier"]
            if parsed.get("area") and not facts.get("Location"):
                facts["Location"] = parsed["area"]
            meta["facts"] = facts

            summary = "  ".join(filter(None, [
                parsed.get("country"), parsed.get("area"), parsed.get("carrier"),
            ]))
            console.print(f"  [green]✓[/green] {summary}")
            console.print(f"  [dim]Raw output: {out_file}[/dim]")
        else:
            meta.setdefault("notes", []).append({
                "date":    now(),
                "content": f"phoneintel scan — {number}\n{output[:500]}",
            })
            console.print(f"  [dim]Scan complete — raw output saved[/dim]")

    except FileNotFoundError:
        console.print("[red]phoneintel not found[/red]")
    except subprocess.TimeoutExpired:
        console.print("[yellow]phoneintel timed out after 60s[/yellow]")
    except Exception as e:
        console.print(f"[red]Error running phoneintel: {e}[/red]")

    return meta


def _snapshot(meta: dict) -> dict:
    """Capture counts of every finding category auto_scan can add to, for before/after diffing."""
    return {
        "emails":   len(meta.get("emails", [])),
        "breaches": len(meta.get("breaches", [])),
        "social":   len(meta.get("social", [])),
        "domains":  len(meta.get("domains", [])),
        "notes":    len(meta.get("notes", [])),
        "facts":    len(meta.get("facts", {})),
    }


def _diff_summary(before: dict, after: dict) -> str:
    """Build a one-line human summary of what changed between two _snapshot() results."""
    labels = {
        "emails":   "email",
        "breaches": "breach",
        "social":   "social profile",
        "domains":  "domain",
        "notes":    "note",
        "facts":    "fact",
    }
    parts = []
    for key, label in labels.items():
        delta = after.get(key, 0) - before.get(key, 0)
        if delta > 0:
            plural = "s" if delta != 1 else ""
            parts.append(f"{delta} new {label}{plural}")
    return ", ".join(parts) if parts else "no new findings"


def run_auto_scan(target_name: str, meta: dict,
                   extra_email: str = "", extra_username: str = "",
                   extra_phone: str = "") -> tuple:
    """
    Run mosint, h8mail, sherlock, and phoneintel against every known identifier
    on the target (plus any newly supplied ones), and onionsearch once using the
    target's name. Returns (updated_meta, results) where results is a list of
    {"tool", "identifier", "status", "message"} dicts, one per tool call attempted
    (status is "ok", "skipped", or "error"). Never raises — every tool call is
    individually guarded so one failure doesn't stop the rest of the scan.
    Saves meta to disk (write_all_files) after every attempted call, so
    interrupting the scan partway through doesn't lose already-found data.
    """
    results = []

    # ── Collect identifiers, folding in any newly supplied ones ─────────────
    emails = [e["email"] for e in meta.get("emails", [])]
    if extra_email and extra_email not in emails:
        meta.setdefault("emails", []).append({
            "email": extra_email, "source": "manual",
            "verified": False, "notes": "", "added": now(),
        })
        emails.append(extra_email)

    usernames = list({
        a["alias"] for a in meta.get("aliases", [])
        if a.get("context") in ("username", "gamertag", "forum handle")
    } | {
        s["username"] for s in meta.get("social", []) if s.get("username")
    })
    if extra_username and extra_username not in usernames:
        meta.setdefault("aliases", []).append({
            "alias": extra_username, "context": "username", "platform": "",
            "url": "", "confidence": "unconfirmed", "source": "manual",
            "notes": "", "added": now(),
        })
        usernames.append(extra_username)

    phone = meta.get("facts", {}).get("Phone") or extra_phone or None
    if extra_phone and not meta.get("facts", {}).get("Phone"):
        meta.setdefault("facts", {})["Phone"] = extra_phone

    def _call(tool_name, runner, identifier):
        from modules.markdown import write_all_files
        nonlocal meta
        before = _snapshot(meta)
        try:
            meta = runner(target_name, identifier, meta)
            results.append({"tool": tool_name, "identifier": identifier,
                             "status": "ok", "message": _diff_summary(before, _snapshot(meta))})
        except Exception as e:
            results.append({"tool": tool_name, "identifier": identifier,
                             "status": "error", "message": str(e)})
        write_all_files(target_name, meta)

    # ── mosint / h8mail — once per known/entered email ───────────────────────
    if emails:
        for email in emails:
            for tool_name, runner in (("mosint", run_mosint), ("h8mail", run_h8mail)):
                if not shutil.which(tool_name):
                    results.append({"tool": tool_name, "identifier": email,
                                     "status": "skipped", "message": "not installed"})
                    continue
                _call(tool_name, runner, email)
    else:
        results.append({"tool": "mosint", "identifier": "-", "status": "skipped",
                         "message": "no email provided"})
        results.append({"tool": "h8mail", "identifier": "-", "status": "skipped",
                         "message": "no email provided"})

    # ── sherlock — once per known/entered username ───────────────────────────
    if usernames:
        for username in usernames:
            if not shutil.which("sherlock"):
                results.append({"tool": "sherlock", "identifier": username,
                                 "status": "skipped", "message": "not installed"})
                continue
            _call("sherlock", run_sherlock, username)
    else:
        results.append({"tool": "sherlock", "identifier": "-", "status": "skipped",
                         "message": "no username/handle provided"})

    # ── phoneintel ────────────────────────────────────────────────────────────
    if phone:
        phoneintel_available = shutil.which("phoneintel") is not None or PHONEINTEL_BIN.exists()
        if not phoneintel_available:
            results.append({"tool": "phoneintel", "identifier": phone,
                             "status": "skipped", "message": "not installed"})
        else:
            _call("phoneintel", run_phoneintel, phone)
    else:
        results.append({"tool": "phoneintel", "identifier": "-", "status": "skipped",
                         "message": "no phone number provided"})

    # ── onionsearch — once, query = target's name ────────────────────────────
    query = meta.get("name", target_name)
    if not shutil.which("onionsearch"):
        results.append({"tool": "onionsearch", "identifier": query,
                         "status": "skipped", "message": "not installed"})
    elif not _check_tor():
        results.append({"tool": "onionsearch", "identifier": query,
                         "status": "skipped", "message": "Tor not running"})
    else:
        _call("onionsearch", run_onionsearch, query)

    return meta, results
