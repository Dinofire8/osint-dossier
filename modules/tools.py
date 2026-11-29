"""
tools.py — external tool runners

Every runner takes (target_name, query, meta) and returns the updated meta.
Raw output is always saved to targets/<slug>/raw/ so nothing is lost even
when parsing fails or a tool times out.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from rich.console import Console

from modules.helpers import slug, now, target_dir
from modules.runner import run_tool, run_fn, explain_failure

console = Console()

HTTP_UA = "osint-dossier/1.1"


# ── Shared helpers ───────────────────────────────────────────────────────────

def _raw_dir(target_name: str) -> Path:
    d = target_dir(target_name) / "raw"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _python_shebang(script: str) -> str | None:
    """Return the interpreter a Python console-script runs under, if any."""
    try:
        with open(script, "rb") as f:
            first = f.readline().decode("utf-8", "replace").strip()
    except OSError:
        return None
    if not first.startswith("#!") or "python" not in first:
        return None
    parts = first[2:].split()
    if Path(parts[0]).name == "env" and len(parts) > 1:
        return shutil.which(parts[1])
    return parts[0]


def _add_social(meta: dict, platform: str, username: str, url: str, notes: str) -> bool:
    """Append a social profile unless the same URL or platform+username exists."""
    social = meta.setdefault("social", [])
    url_l = (url or "").lower().rstrip("/")
    for s in social:
        if url_l and (s.get("url") or "").lower().rstrip("/") == url_l:
            return False
        if (s.get("platform", "").lower() == platform.lower()
                and (s.get("username") or "").lower() == (username or "").lower()):
            return False
    social.append({
        "platform": platform, "username": username, "url": url,
        "notes": notes, "added": now(),
    })
    return True


def _add_email(meta: dict, email: str, source: str, notes: str) -> bool:
    emails = meta.setdefault("emails", [])
    if email.lower() in {e.get("email", "").lower() for e in emails}:
        return False
    emails.append({"email": email, "source": source, "verified": False,
                   "notes": notes, "added": now()})
    return True


def _add_domain(meta: dict, domain: str, dtype: str, source: str, notes: str = "") -> bool:
    domains = meta.setdefault("domains", [])
    if domain.lower() in {d.get("domain", "").lower() for d in domains}:
        return False
    domains.append({"domain": domain, "type": dtype, "source": source,
                    "notes": notes, "added": now()})
    return True


def _add_note(meta: dict, content: str):
    notes = meta.setdefault("notes", [])
    if any(n.get("content") == content for n in notes):
        return
    notes.append({"date": now(), "content": content})


def _add_event(meta: dict, date: str, title: str, detail: str, source: str):
    events = meta.setdefault("timeline", [])
    if any(e.get("date") == date and e.get("title") == title for e in events):
        return
    events.append({"date": date, "title": title, "detail": detail,
                   "source": source, "added": now()})
    events.sort(key=lambda e: e.get("date", ""))


def _http_get(url: str, timeout: int = 30) -> tuple[int, str]:
    """GET a URL. Returns (status, body); HTTP errors return (code, "")."""
    req = urllib.request.Request(url, headers={"User-Agent": HTTP_UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def _clean_domain(domain: str) -> str:
    d = domain.strip().lower()
    d = re.sub(r"^[a-z]+://", "", d).split("/")[0].split(":")[0]
    return d.removeprefix("www.") if d.count(".") > 1 else d


def _print_added(added: list, what: str, limit: int = 6):
    if added:
        more = "..." if len(added) > limit else ""
        console.print(f"  [green]✓[/green] {len(added)} new {what}: {', '.join(added[:limit])}{more}")
    else:
        console.print(f"  [dim]No new {what}[/dim]")


# ── theHarvester ─────────────────────────────────────────────────────────────

# Sources that work without API keys (bing/dnsdumpster no longer do).
# Override with OSINT_HARVESTER_SOURCES="crtsh,otx,..."
HARVESTER_FREE_SOURCES = os.environ.get(
    "OSINT_HARVESTER_SOURCES",
    "certspotter,crtsh,duckduckgo,hackertarget,otx,rapiddns,subdomaincenter,urlscan,waybackarchive",
)


def _harvester_works(cmd: list, cwd: str | None) -> bool:
    try:
        r = subprocess.run(cmd + ["-h"], cwd=cwd, capture_output=True, text=True,
                           timeout=60, stdin=subprocess.DEVNULL)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def harvester_command() -> tuple[list, str | None] | None:
    """Find a *working* theHarvester (system installs are often broken)."""
    candidates = []
    if shutil.which("theHarvester"):
        candidates.append((["theHarvester"], None))
    for d in (Path.home() / "tools" / "theHarvester", Path.home() / "Tools" / "theHarvester",
              Path.home() / "theHarvester"):
        if d.exists() and shutil.which("uv"):
            candidates.append((["uv", "run", "theHarvester"], str(d)))
    for cmd, cwd in candidates:
        if _harvester_works(cmd, cwd):
            return cmd, cwd
    return None


def run_theharvester(target_name: str, domain: str, meta: dict) -> dict:
    """Run theHarvester against a domain and parse results into meta."""
    domain = _clean_domain(domain)
    console.print(f"\n[cyan]Running theHarvester on {domain}...[/cyan]")
    raw_dir = _raw_dir(target_name)
    out_file = raw_dir / f"harvester-{slug(domain)}"

    found = harvester_command()
    if not found:
        console.print("[red]No working theHarvester found[/red]")
        if shutil.which("theHarvester"):
            console.print("[dim]The system theHarvester is installed but fails to start "
                          "(often a missing python module). Run: theHarvester -h[/dim]")
        console.print("[dim]Install: see INSTALL.md (uv install in ~/tools/theHarvester)[/dim]")
        return meta
    base, cwd = found

    cmd = base + ["-d", domain, "-b", HARVESTER_FREE_SOURCES, "-f", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_HARVESTER_TIMEOUT", 300),
                       label=f"Harvesting {domain}...", cwd=cwd)
    except FileNotFoundError:
        console.print("[red]theHarvester not found[/red]")
        return meta

    output = res.stdout
    (raw_dir / f"harvester-{slug(domain)}.txt").write_text(output)

    emails = set(re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", output))
    hosts = {
        h.lower() for h in re.findall(r"(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}", output)
        if h.lower().endswith("." + domain)
    }

    new_emails = [e for e in sorted(emails) if _add_email(meta, e, "theHarvester", f"Found {now()}")]
    new_hosts = [h for h in sorted(hosts) if _add_domain(meta, h, "subdomain", "theHarvester", f"Found {now()}")]
    console.print(f"  [green]✓[/green] {len(new_emails)} new emails, {len(new_hosts)} new subdomains")
    if not (emails or hosts):
        explain_failure("theHarvester", res)
    return meta


# ── mosint ───────────────────────────────────────────────────────────────────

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
    raw_dir = _raw_dir(target_name)
    out_file = raw_dir / f"mosint-{slug(email)}.json"

    if not shutil.which("mosint"):
        console.print("[red]mosint not found.[/red]")
        console.print("[dim]Install: go install github.com/alpkeskin/mosint/v3/cmd/mosint@latest[/dim]")
        return meta

    cmd = ["mosint", email, "-o", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_MOSINT_TIMEOUT", 120),
                       label=f"Running mosint on {email}...")
    except FileNotFoundError:
        console.print("[red]mosint not found. Is it installed and in PATH?[/red]")
        return meta

    if res.stdout:
        (raw_dir / f"mosint-{slug(email)}.txt").write_text(res.stdout)

    if not out_file.exists():
        console.print("[yellow]No JSON output file found — check raw text output[/yellow]")
        explain_failure("mosint", res)
        return meta

    try:
        data = json.loads(out_file.read_text())
    except json.JSONDecodeError as e:
        console.print(f"[yellow]Could not parse mosint JSON: {e}[/yellow]")
        return meta

    added = []

    hibp = data.get("haveibeenpwned") or []
    if isinstance(hibp, list):
        existing = {b.get("name", "").lower() for b in meta.get("breaches", [])}
        for breach in hibp:
            is_d = isinstance(breach, dict)
            name = breach.get("Name", str(breach)) if is_d else str(breach)
            if name.lower() in existing:
                continue
            meta.setdefault("breaches", []).append({
                "name": name,
                "date": breach.get("BreachDate", "?") if is_d else "?",
                "data_types": ", ".join(breach.get("DataClasses", [])) if is_d else "?",
                "source": "HIBP via mosint",
                "added": now(),
            })
            existing.add(name.lower())
            added.append(f"breach: {name}")

    for platform, exists in {
        "Twitter": data.get("twitter_exists"),
        "Instagram": data.get("instagram_exists"),
        "Spotify": data.get("spotify_exists"),
    }.items():
        if exists and _add_social(meta, platform, "", "",
                                  f"Account exists for {email} (mosint — username unknown)"):
            added.append(f"social: {platform}")

    ipapi = data.get("ipapi") or {}
    if ipapi.get("ip"):
        _add_note(meta, (
            f"mosint IP for {email}: {ipapi.get('ip')} | "
            f"{ipapi.get('city')}, {ipapi.get('region')}, {ipapi.get('country_name')} | "
            f"Org: {ipapi.get('org')} | ASN: {ipapi.get('asn')}"
        ))
        added.append("IP/location info")

    for e in ((data.get("hunter") or {}).get("data") or {}).get("emails") or []:
        addr = e.get("value", "") if isinstance(e, dict) else str(e)
        if addr and _add_email(meta, addr, "Hunter.io via mosint", "Related email found by mosint"):
            added.append(f"related email: {addr}")

    try:
        _save_mosint_pdf(data, email, raw_dir, now())
        console.print(f"[dim]PDF report saved to {raw_dir}/mosint-{slug(email)}.pdf[/dim]")
    except Exception as pdf_err:
        console.print(f"[yellow]Could not generate PDF: {pdf_err}[/yellow]")

    if added:
        console.print(f"[green]mosint complete — added: {', '.join(added)}[/green]")
    else:
        console.print("[green]mosint complete — no new findings to add[/green]")
    return meta


# ── sherlock ─────────────────────────────────────────────────────────────────
#
# Why sherlock used to stall:
#   1. On startup it makes three HTTP requests to GitHub (version check,
#      remote data.json, exclusions list) with NO timeout — a slow/blocked
#      connection hangs forever.
#   2. Its per-site timeout defaults to 60s, so a few slow sites blew our
#      120s budget and subprocess.run() threw away *all* output.
# Fix: run sherlock through a tiny bootstrap that gives every requests call
# a default timeout, use a short per-site timeout, stream output so partial
# results survive, and fall back to the bundled site list if GitHub is down.

_REQUESTS_TIMEOUT_BOOTSTRAP = """
import sys, requests
_orig = requests.Session.request
def _request(self, method, url, **kw):
    if kw.get("timeout") is None:
        kw["timeout"] = {timeout}
    return _orig(self, method, url, **kw)
requests.Session.request = _request
from {module} import main
sys.argv = ["{prog}"] + sys.argv[1:]
sys.exit(main())
"""

SHERLOCK_HIT = r"^\[\+\]\s+(.+?):\s+(https?://\S+)"


def _bootstrapped_cmd(binary: str, module: str, startup_timeout: int = 15) -> list | None:
    """Wrap a Python console-script so all its HTTP calls get a timeout."""
    exe = shutil.which(binary)
    if not exe:
        return None
    interp = _python_shebang(exe)
    if interp:
        try:
            ok = subprocess.run([interp, "-c", f"import {module.split('.')[0]}, requests"],
                                capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if ok:
            code = _REQUESTS_TIMEOUT_BOOTSTRAP.format(timeout=startup_timeout, module=module, prog=binary)
            return [interp, "-c", code]
    return [exe]


def run_sherlock(target_name: str, username: str, meta: dict) -> dict:
    """Run sherlock against a username and parse found profiles into social."""
    console.print(f"\n[cyan]Running sherlock on {username}...[/cyan]")
    raw_dir = _raw_dir(target_name)
    out_file = raw_dir / f"sherlock-{slug(username)}.txt"

    base = _bootstrapped_cmd("sherlock", "sherlock_project.sherlock")
    if not base:
        console.print("[red]sherlock not found.[/red]")
        console.print("[dim]Install: python osint-dossier.py --update[/dim]")
        return meta

    site_timeout = _env_int("OSINT_SHERLOCK_SITE_TIMEOUT", 10)
    total_timeout = _env_int("OSINT_SHERLOCK_TIMEOUT", 300)
    args = [username, "--print-found", "--no-color", "--timeout", str(site_timeout),
            "--output", str(out_file)]
    console.print(f"[dim]$ sherlock {' '.join(args)}[/dim]")
    console.print("[dim]  Ctrl+C stops early and keeps what was found so far[/dim]")

    try:
        res = run_tool(base + args, timeout=total_timeout,
                       label=f"Hunting {username} across platforms...", hit_pattern=r"^\[\+\]")
        found = re.findall(SHERLOCK_HIT, res.stdout, re.MULTILINE)

        # GitHub unreachable → retry with the site list bundled in the package
        if not found and not res.partial and re.search(r"data file|data\.json", res.stdout + res.stderr):
            console.print("  [yellow]Couldn't fetch the online site list — retrying with the local copy[/yellow]")
            res = run_tool(base + args + ["--local"], timeout=total_timeout,
                           label=f"Hunting {username} (local site list)...", hit_pattern=r"^\[\+\]")
            found = re.findall(SHERLOCK_HIT, res.stdout, re.MULTILINE)
    except FileNotFoundError:
        console.print("[red]sherlock not found[/red]")
        return meta

    out_file.write_text(res.stdout)
    m = re.search(r"Update available! (\S+) --> (\S+)", res.stdout)
    if m:
        console.print(f"  [dim]sherlock {m.group(2)} is available — run: python osint-dossier.py --update[/dim]")

    added = [site.strip() for site, url in found
             if _add_social(meta, site.strip(), username, url, "Found by sherlock")]
    _print_added(added, "profiles")
    if not found:
        explain_failure("sherlock", res)
    return meta


# ── maigret ──────────────────────────────────────────────────────────────────

def run_maigret(target_name: str, username: str, meta: dict) -> dict:
    """Run maigret (sherlock fork with 3000+ sites and profile parsing)."""
    console.print(f"\n[cyan]Running maigret on {username}...[/cyan]")
    raw_dir = _raw_dir(target_name)
    out_dir = raw_dir / f"maigret-{slug(username)}"
    out_dir.mkdir(exist_ok=True)

    if not shutil.which("maigret"):
        console.print("[red]maigret not found.[/red]")
        console.print("[dim]Install (optional): pip install maigret --user --break-system-packages[/dim]")
        return meta

    top = _env_int("OSINT_MAIGRET_TOP_SITES", 500)
    cmd = ["maigret", username, "--no-color", "--no-progressbar", "--timeout", "10",
           "--top-sites", str(top), "-J", "simple", "-fo", str(out_dir)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_MAIGRET_TIMEOUT", 600),
                       label=f"maigret: checking top {top} sites for {username}...",
                       hit_pattern=r"^\[\+\]")
    except FileNotFoundError:
        console.print("[red]maigret not found[/red]")
        return meta

    (raw_dir / f"maigret-{slug(username)}.txt").write_text(res.stdout)

    found: dict[str, str] = {}
    for jf in out_dir.glob("*.json"):
        try:
            data = json.loads(jf.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        for site, info in (data.items() if isinstance(data, dict) else []):
            if not isinstance(info, dict):
                continue
            status = info.get("status")
            status = status.get("status") if isinstance(status, dict) else status
            url = info.get("url_user") or ""
            if str(status).lower() == "claimed" and url:
                found[site] = url
    for site, url in re.findall(SHERLOCK_HIT, res.stdout, re.MULTILINE):
        found.setdefault(site.strip(), url)

    added = [site for site, url in found.items()
             if _add_social(meta, site, username, url, "Found by maigret")]
    _print_added(added, "profiles")
    if not found:
        explain_failure("maigret", res)
    return meta


# ── h8mail ───────────────────────────────────────────────────────────────────

def run_h8mail(target_name: str, email: str, meta: dict) -> dict:
    """Run h8mail against an email and parse breach results into meta."""
    console.print(f"\n[cyan]Running h8mail on {email}...[/cyan]")
    raw_dir = _raw_dir(target_name)
    out_file = raw_dir / f"h8mail-{slug(email)}.json"

    if not shutil.which("h8mail"):
        console.print("[red]h8mail not found.[/red]")
        console.print("[dim]Install: python osint-dossier.py --update[/dim]")
        return meta

    out_file.unlink(missing_ok=True)  # don't parse a stale result from a previous run
    cmd = ["h8mail", "-t", email, "--json", str(out_file)]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_H8MAIL_TIMEOUT", 120),
                       label=f"Searching breach databases for {email}...")
    except FileNotFoundError:
        console.print("[red]h8mail not found[/red]")
        return meta

    if res.stdout:
        (raw_dir / f"h8mail-{slug(email)}.txt").write_text(res.stdout)

    if not out_file.exists():
        console.print("[yellow]No JSON output — raw text saved[/yellow]")
        explain_failure("h8mail", res)
        return meta

    try:
        data = json.loads(out_file.read_text())
    except json.JSONDecodeError as e:
        console.print(f"[yellow]Could not parse h8mail output: {e}[/yellow]")
        return meta

    # {"targets": [{"target": ..., "pwn_num": n, "data": [[source, value], ...]}]}
    by_source: dict[str, list[str]] = {}
    for entry in (data if isinstance(data, list) else data.get("targets", [])):
        for pair in entry.get("data", []) or []:
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                source, value = str(pair[0]).strip(), str(pair[1]).strip()
            elif isinstance(pair, str) and ":" in pair:
                source, value = (s.strip() for s in pair.split(":", 1))
            else:
                continue
            if source.lower() in ("target", "email", "") or not value:
                continue
            by_source.setdefault(source, []).append(value)

    existing = {b.get("name", "").lower() for b in meta.get("breaches", [])}
    added = []
    for source, values in by_source.items():
        if source.lower() in existing:
            continue
        meta.setdefault("breaches", []).append({
            "name": source, "date": "?",
            "data_types": ", ".join(dict.fromkeys(values))[:200],
            "source": "h8mail", "added": now(),
        })
        added.append(source)
    _print_added(added, "breach records", limit=4)
    return meta


# ── holehe ───────────────────────────────────────────────────────────────────

def run_holehe(target_name: str, email: str, meta: dict) -> dict:
    """Run holehe against an email and add platforms where it's registered."""
    console.print(f"\n[cyan]Running holehe on {email}...[/cyan]")
    raw_dir = _raw_dir(target_name)

    if not shutil.which("holehe"):
        console.print("[red]holehe not found.[/red]")
        console.print("[dim]Install: python osint-dossier.py --update[/dim]")
        return meta

    cmd = ["holehe", email, "--only-used", "--no-color", "--no-clear"]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_HOLEHE_TIMEOUT", 180),
                       label=f"Checking 120+ platforms for {email}...")
    except FileNotFoundError:
        console.print("[red]holehe not found[/red]")
        return meta

    out_file = raw_dir / f"holehe-{slug(email)}.txt"
    out_file.write_text(res.stdout)

    # Used accounts look like: "[+] instagram.com"  (legend line is skipped by the anchor)
    sites = re.findall(r"^\[\+\]\s+([a-z0-9.\-]+\.[a-z]{2,})\s*$", res.stdout, re.MULTILINE | re.IGNORECASE)
    added = []
    for site in dict.fromkeys(s.lower() for s in sites):
        name = site.removesuffix(".com")  # "twitter.com" → "twitter", "any.do" stays
        platform = name[:1].upper() + name[1:]
        if _add_social(meta, platform, "", f"https://{site}",
                       f"Account registered with {email} (holehe — username unknown)"):
            added.append(platform)
    _print_added(added, "accounts")
    if not sites:
        explain_failure("holehe", res)
    console.print(f"  [dim]Raw output: {out_file}[/dim]")
    return meta


# Backwards-compatible alias for the old misspelt name
run_holhe = run_holehe


# ── onionsearch ──────────────────────────────────────────────────────────────

def _check_tor() -> bool:
    """Check if Tor is running on localhost:9050."""
    import socket
    try:
        socket.create_connection(("127.0.0.1", 9050), timeout=2).close()
        return True
    except OSError:
        return False


def run_onionsearch(target_name: str, query: str, meta: dict) -> dict:
    """Run onionsearch via Tor and save results as dark web findings."""
    import csv, io
    console.print(f"\n[cyan]Running onionsearch for '{query}'...[/cyan]")
    raw_dir = _raw_dir(target_name)
    out_file = raw_dir / f"onionsearch-{slug(query)}.csv"

    if not shutil.which("onionsearch"):
        console.print("[red]onionsearch not found.[/red]")
        console.print("[dim]Install: python osint-dossier.py --update[/dim]")
        return meta

    if not _check_tor():
        console.print("[red]Tor is not running on localhost:9050[/red]")
        console.print("[dim]Start Tor: sudo systemctl start tor[/dim]")
        return meta

    out_file.unlink(missing_ok=True)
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
        res = run_tool(cmd, timeout=_env_int("OSINT_ONIONSEARCH_TIMEOUT", 240),
                       label="Searching dark web via Tor (this can take a few minutes)...")
    except FileNotFoundError:
        console.print("[red]onionsearch not found[/red]")
        return meta

    results = []
    if out_file.exists() and out_file.stat().st_size > 0:
        try:
            for row in csv.reader(io.StringIO(out_file.read_text(errors="replace"))):
                if len(row) >= 2 and row[1].strip().startswith("http"):
                    results.append({"name": row[0].strip(), "link": row[1].strip(),
                                    "engine": row[2].strip() if len(row) > 2 else "?"})
        except csv.Error:
            pass

    if not results:
        console.print("  [dim]Search complete — no results found for this query[/dim]")
        explain_failure("onionsearch", res)
        return meta

    hits_text = "\n".join(f"  [{r['engine']}] {r['name']} — {r['link']}" for r in results[:20])
    _add_note(meta, f"onionsearch '{query}' — {len(results)} result(s)\n{hits_text}")

    added = 0
    for r in results:
        if ".onion" in r["link"] and _add_domain(meta, r["link"], "onion",
                                                 f"onionsearch — {r['engine']}", r["name"]):
            added += 1
    console.print(f"  [green]✓[/green] {len(results)} results — {added} new .onion links saved")
    console.print(f"  [dim]Raw CSV: {out_file}[/dim]")
    return meta


# ── phoneintel ───────────────────────────────────────────────────────────────

PHONEINTEL_BIN = Path.home() / "Tools" / "phoneIntel" / ".venv" / "bin" / "phoneintel"


def phoneintel_path() -> str | None:
    return str(PHONEINTEL_BIN) if PHONEINTEL_BIN.exists() else shutil.which("phoneintel")


def normalise_phone(phone: str) -> str | None:
    """Return E.164-ish '+<digits>' or None if no country code can be inferred."""
    p = phone.strip()
    plus = p.startswith("+") or p.startswith("00")
    digits = re.sub(r"\D", "", p)
    if p.startswith("00"):
        digits = digits[2:]
    if not digits:
        return None
    if not plus and digits.startswith("0"):
        return None  # national format — country code unknown
    return "+" + digits


def run_phoneintel(target_name: str, phone: str, meta: dict) -> dict:
    """Run phoneintel --info on a phone number and save results as a note."""
    console.print(f"\n[cyan]Running phoneintel on {phone}...[/cyan]")
    raw_dir = _raw_dir(target_name)

    bin_path = phoneintel_path()
    if not bin_path:
        console.print("[red]phoneintel not found.[/red]")
        console.print("[dim]Install: see INSTALL.md (phoneintel)[/dim]")
        return meta

    number = normalise_phone(phone)
    if not number:
        console.print("[yellow]That looks like a national-format number. Include the country code, "
                      "e.g. +447700900123 rather than 07700900123.[/yellow]")
        return meta

    cmd = [bin_path, "--info", number]
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")

    try:
        res = run_tool(cmd, timeout=_env_int("OSINT_PHONEINTEL_TIMEOUT", 90), label=f"Scanning {number}...")
    except FileNotFoundError:
        console.print("[red]phoneintel not found[/red]")
        return meta

    output = res.stdout
    out_file = raw_dir / f"phoneintel-{slug(number)}.txt"
    out_file.write_text(output)

    if not output.strip():
        console.print("  [dim]No output returned[/dim]")
        explain_failure("phoneintel", res)
        return meta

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

    if not parsed:
        _add_note(meta, f"phoneintel scan — {number}\n{output[:500]}")
        console.print("  [dim]Scan complete — raw output saved[/dim]")
        return meta

    lines = [f"phoneintel scan — {number}"]
    for key, label in [("country", "Country"), ("area", "Area / State"), ("carrier", "Carrier"),
                       ("timezone", "Timezone"), ("continent", "Continent"),
                       ("instagram", "Instagram registered")]:
        if parsed.get(key):
            lines.append(f"  {label}: {parsed[key]}")
    _add_note(meta, "\n".join(lines))

    facts = meta.setdefault("facts", {})
    if parsed.get("carrier"):
        facts["Phone carrier"] = parsed["carrier"]
    if parsed.get("area") and not facts.get("Location"):
        facts["Location"] = parsed["area"]

    console.print("  [green]✓[/green] " + "  ".join(filter(None, [
        parsed.get("country"), parsed.get("area"), parsed.get("carrier")])))
    console.print(f"  [dim]Raw output: {out_file}[/dim]")
    return meta


# ── WHOIS ────────────────────────────────────────────────────────────────────

_PRIVACY_WORDS = ("abuse", "privacy", "proxy", "redacted", "whois", "protect",
                  "anonymi", "domainsbyproxy", "contact", "registrar", "withheld")


def run_whois(target_name: str, domain: str, meta: dict) -> dict:
    """WHOIS lookup: registrar, dates, registrant details and contact emails."""
    domain = _clean_domain(domain)
    console.print(f"\n[cyan]Running whois on {domain}...[/cyan]")
    raw_dir = _raw_dir(target_name)

    if not shutil.which("whois"):
        console.print("[red]whois not found.[/red]")
        console.print("[dim]Install: sudo pacman -S whois  ·  sudo apt install whois  ·  brew install whois[/dim]")
        return meta

    try:
        res = run_tool(["whois", domain], timeout=60, label=f"WHOIS {domain}...")
    except FileNotFoundError:
        console.print("[red]whois not found[/red]")
        return meta

    out = res.stdout
    (raw_dir / f"whois-{slug(domain)}.txt").write_text(out)
    if not out.strip():
        explain_failure("whois", res)
        return meta

    def field(*names):
        for n in names:
            m = re.search(rf"^\s*{n}\s*:\s*(.+)$", out, re.IGNORECASE | re.MULTILINE)
            if m and m.group(1).strip():
                return m.group(1).strip()
        return ""

    info = {
        "Registrar":    field("Registrar", "registrar"),
        "Created":      field("Creation Date", "Created On", "created", "Registered on"),
        "Expires":      field("Registry Expiry Date", "Registrar Registration Expiration Date",
                              "Expiry date", "Expiration Date", "paid-till"),
        "Updated":      field("Updated Date", "Last updated", "changed"),
        "Registrant":   field("Registrant Name", "Registrant"),
        "Organisation": field("Registrant Organization", "Registrant Organisation", "org"),
        "Country":      field("Registrant Country", "country"),
    }
    nameservers = sorted({m.lower().rstrip(".") for m in
                          re.findall(r"^\s*Name Server\s*:\s*(\S+)", out, re.IGNORECASE | re.MULTILINE)})

    emails = {e.lower() for e in re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", out)}
    personal = [e for e in sorted(emails) if not any(w in e for w in _PRIVACY_WORDS)]

    _add_domain(meta, domain, "domain", "whois")
    lines = [f"WHOIS — {domain}"] + [f"  {k}: {v}" for k, v in info.items() if v]
    if nameservers:
        lines.append(f"  Name servers: {', '.join(nameservers[:6])}")
    if len(lines) > 1:
        _add_note(meta, "\n".join(lines))
    if info["Created"]:
        _add_event(meta, info["Created"][:10], f"Domain registered: {domain}",
                   info["Registrar"], "whois")
    new_emails = [e for e in personal if _add_email(meta, e, "whois", f"WHOIS contact for {domain} — verify")]

    for k, v in info.items():
        if v:
            console.print(f"  [dim]{k:<13}[/dim] {v}")
    _print_added(new_emails, "contact emails")
    return meta


# ── crt.sh (certificate transparency) ────────────────────────────────────────

def run_crtsh(target_name: str, domain: str, meta: dict) -> dict:
    """Enumerate subdomains from public TLS certificate logs (no API key)."""
    domain = _clean_domain(domain)
    console.print(f"\n[cyan]Querying crt.sh for {domain}...[/cyan]")
    raw_dir = _raw_dir(target_name)
    url = "https://crt.sh/?" + urllib.parse.urlencode({"q": f"%.{domain}", "output": "json"})

    try:
        result = run_fn(_http_get, f"Searching certificate logs for {domain} (crt.sh can be slow)...",
                        url, 90)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        console.print(f"[red]crt.sh request failed: {e}[/red]")
        return meta
    if result is None:
        return meta
    status, body = result
    if status != 200 or not body.strip():
        console.print(f"[yellow]crt.sh returned HTTP {status} — it is often overloaded, try again shortly[/yellow]")
        return meta

    try:
        certs = json.loads(body)
    except json.JSONDecodeError:
        console.print("[yellow]crt.sh returned invalid JSON — try again shortly[/yellow]")
        return meta

    hosts = set()
    for c in certs:
        for name in str(c.get("name_value", "")).splitlines():
            name = name.strip().lower().removeprefix("*.")
            if name.endswith("." + domain) and "@" not in name:
                hosts.add(name)

    (raw_dir / f"crtsh-{slug(domain)}.txt").write_text("\n".join(sorted(hosts)))
    added = [h for h in sorted(hosts) if _add_domain(meta, h, "subdomain", "crt.sh")]
    console.print(f"  [dim]{len(certs)} certificates · {len(hosts)} unique hostnames[/dim]")
    _print_added(added, "subdomains")
    return meta


# ── Wayback Machine ──────────────────────────────────────────────────────────

def _wayback_query(domain: str) -> dict:
    base = "https://web.archive.org/cdx/search/cdx?"

    def cdx(**params):
        status, body = _http_get(base + urllib.parse.urlencode({"output": "json", **params}), timeout=60)
        if status != 200 or not body.strip():
            return []
        rows = json.loads(body)
        return rows[1:] if rows and rows[0] and rows[0][0] == "timestamp" else rows

    first = cdx(url=domain, fl="timestamp,original", limit="1")
    last = cdx(url=domain, fl="timestamp,original", limit="-1")
    urls = cdx(url=f"{domain}/*", fl="timestamp,original", collapse="urlkey", limit="1000")
    return {"first": first, "last": last, "urls": urls}


def run_wayback(target_name: str, domain: str, meta: dict) -> dict:
    """Wayback Machine: first/last archive dates and archived URL list."""
    domain = _clean_domain(domain)
    console.print(f"\n[cyan]Checking the Wayback Machine for {domain}...[/cyan]")
    raw_dir = _raw_dir(target_name)

    try:
        data = run_fn(_wayback_query, f"Querying archive.org for {domain}...", domain)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
        console.print(f"[red]Wayback request failed: {e}[/red]")
        return meta
    if data is None:
        return meta

    def fmt(ts: str) -> str:
        return f"{ts[0:4]}-{ts[4:6]}-{ts[6:8]}" if len(ts) >= 8 else ts

    if not data["first"]:
        console.print("  [dim]No archived snapshots found[/dim]")
        return meta

    first_ts = data["first"][0][0]
    last_ts = data["last"][0][0] if data["last"] else first_ts
    urls = sorted({row[1] for row in data["urls"] if len(row) > 1})
    (raw_dir / f"wayback-{slug(domain)}.txt").write_text("\n".join(urls))

    interesting = [u for u in urls if re.search(
        r"(admin|login|staff|team|about|contact|cv|resume|\.pdf|\.docx?|\.xlsx?|backup|\.bak|\.sql|\.env)",
        u, re.IGNORECASE)]

    lines = [f"Wayback Machine — {domain}",
             f"  First archived: {fmt(first_ts)}",
             f"  Last archived:  {fmt(last_ts)}",
             f"  Unique URLs (sampled): {len(urls)}",
             f"  Browse: https://web.archive.org/web/*/{domain}/*"]
    if interesting:
        lines.append("  Interesting paths:")
        lines += [f"    {u}" for u in interesting[:15]]
    _add_note(meta, "\n".join(lines))
    _add_event(meta, fmt(first_ts), f"First archived on Wayback: {domain}",
               f"https://web.archive.org/web/{first_ts}/{domain}", "wayback")

    console.print(f"  [green]✓[/green] First {fmt(first_ts)} · last {fmt(last_ts)} · "
                  f"{len(urls)} URLs · {len(interesting)} interesting")
    console.print(f"  [dim]URL list: {raw_dir / f'wayback-{slug(domain)}.txt'}[/dim]")
    return meta


# ── Gravatar ─────────────────────────────────────────────────────────────────

def _gravatar_lookup(email: str) -> dict | None:
    e = email.strip().lower().encode()
    sha, md5 = hashlib.sha256(e).hexdigest(), hashlib.md5(e).hexdigest()

    status, body = _http_get(f"https://api.gravatar.com/v3/profiles/{sha}", timeout=20)
    if status == 200 and body:
        p = json.loads(body)
        accounts = [{"platform": a.get("service_label") or a.get("service_type") or "Other",
                     "url": a.get("url", "")} for a in p.get("verified_accounts", []) or []]
        links = [l.get("url", "") for l in p.get("links", []) or []]
        return {"name": p.get("display_name", ""), "profile": p.get("profile_url", ""),
                "location": p.get("location", ""), "about": p.get("description", ""),
                "job": " @ ".join(filter(None, [p.get("job_title"), p.get("company")])),
                "accounts": accounts, "links": links}

    status, body = _http_get(f"https://en.gravatar.com/{md5}.json", timeout=20)
    if status == 200 and body:
        entry = (json.loads(body).get("entry") or [{}])[0]
        accounts = [{"platform": (a.get("shortname") or "Other").capitalize(), "url": a.get("url", ""),
                     "username": a.get("username", "")} for a in entry.get("accounts", []) or []]
        return {"name": entry.get("displayName", ""), "profile": entry.get("profileUrl", ""),
                "location": entry.get("currentLocation", ""), "about": entry.get("aboutMe", ""),
                "job": "", "accounts": accounts,
                "links": [u.get("value", "") for u in entry.get("urls", []) or []]}

    status, _ = _http_get(f"https://gravatar.com/avatar/{sha}?d=404", timeout=20)
    if status == 200:
        return {"name": "", "profile": "", "location": "", "about": "", "job": "",
                "accounts": [], "links": [], "avatar_only": f"https://gravatar.com/avatar/{sha}?s=400"}
    return None


def run_gravatar(target_name: str, email: str, meta: dict) -> dict:
    """Check for a public Gravatar profile and linked accounts."""
    console.print(f"\n[cyan]Checking Gravatar for {email}...[/cyan]")
    try:
        prof = run_fn(_gravatar_lookup, f"Looking up Gravatar for {email}...", email)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
        console.print(f"[red]Gravatar request failed: {e}[/red]")
        return meta
    if not prof:
        console.print("  [dim]No Gravatar profile for this email[/dim]")
        return meta

    if prof.get("avatar_only"):
        _add_note(meta, f"Gravatar avatar exists for {email} (no public profile): {prof['avatar_only']}")
        console.print(f"  [green]✓[/green] Avatar found (no public profile): {prof['avatar_only']}")
        return meta

    lines = [f"Gravatar — {email}"] + [f"  {k}: {prof[k]}" for k in
                                       ("name", "location", "job", "about", "profile") if prof.get(k)]
    lines += [f"  link: {l}" for l in prof["links"] if l]
    _add_note(meta, "\n".join(lines))

    added = []
    if prof.get("profile") and _add_social(meta, "Gravatar", "", prof["profile"], f"Gravatar for {email}"):
        added.append("Gravatar")
    for a in prof["accounts"]:
        if a.get("url") and _add_social(meta, a["platform"], a.get("username", ""), a["url"],
                                        f"Linked from Gravatar of {email}"):
            added.append(a["platform"])

    console.print(f"  [green]✓[/green] Profile: {prof.get('name') or '(no name)'}  {prof.get('location', '')}")
    _print_added(added, "linked accounts")
    return meta


# ── exiftool (file / image metadata) ─────────────────────────────────────────

EXIF_FIELDS = [
    "FileName", "Make", "Model", "LensModel", "SerialNumber", "BodySerialNumber",
    "CameraSerialNumber", "Software", "CreatorTool", "Producer",
    "Artist", "Author", "Creator", "XPAuthor", "OwnerName", "LastModifiedBy", "Company", "Copyright",
    "Title", "DateTimeOriginal", "CreateDate", "ModifyDate",
    "GPSLatitude", "GPSLongitude", "GPSAltitude",
]


def run_exiftool(target_name: str, path: str, meta: dict) -> dict:
    """Extract metadata (camera, author, GPS, dates) from images/documents."""
    p = Path(path.strip().strip("'\"")).expanduser()
    console.print(f"\n[cyan]Running exiftool on {p}...[/cyan]")
    raw_dir = _raw_dir(target_name)

    if not shutil.which("exiftool"):
        console.print("[red]exiftool not found.[/red]")
        console.print("[dim]Install: sudo pacman -S perl-image-exiftool  ·  sudo apt install libimage-exiftool-perl  ·  brew install exiftool[/dim]")
        return meta
    if not p.exists():
        console.print(f"[red]No such file or folder: {p}[/red]")
        return meta

    cmd = ["exiftool", "-json", "-n", "-r", str(p)] if p.is_dir() else ["exiftool", "-json", "-n", str(p)]
    try:
        res = run_tool(cmd, timeout=120, label=f"Reading metadata from {p.name}...")
        records = json.loads(res.stdout or "[]")
    except FileNotFoundError:
        console.print("[red]exiftool not found[/red]")
        return meta
    except json.JSONDecodeError:
        explain_failure("exiftool", res)
        return meta

    (raw_dir / f"exif-{slug(p.name)}.json").write_text(json.dumps(records, indent=2))

    gps_hits = 0
    for rec in records:
        found = {k: rec[k] for k in EXIF_FIELDS if rec.get(k) not in (None, "", 0)}
        if len(found) <= 1:  # only FileName
            continue
        lines = [f"exiftool — {found.get('FileName', p.name)}"]
        lines += [f"  {k}: {v}" for k, v in found.items() if k != "FileName"]
        lat, lon = rec.get("GPSLatitude"), rec.get("GPSLongitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and (lat or lon):
            gps_hits += 1
            lines.append(f"  Map: https://www.google.com/maps?q={lat},{lon}")
        _add_note(meta, "\n".join(lines))

        taken = str(found.get("DateTimeOriginal") or found.get("CreateDate") or "")
        if re.match(r"\d{4}:\d{2}:\d{2}", taken):
            date = taken[:10].replace(":", "-")
            _add_event(meta, date, f"File created: {found.get('FileName', p.name)}",
                       " ".join(str(found.get(k, "")) for k in ("Make", "Model")).strip(), "exiftool")

        for k, v in found.items():
            if k != "FileName":
                console.print(f"  [dim]{k:<18}[/dim] {v}")

    with_meta = sum(1 for r in records if len([k for k in EXIF_FIELDS if r.get(k)]) > 1)
    console.print(f"  [green]✓[/green] {len(records)} file(s) read · {with_meta} with useful metadata"
                  + (f" · [bold yellow]{gps_hits} with GPS[/bold yellow]" if gps_hits else ""))
    return meta


# ── Auto scan (run every applicable tool) ────────────────────────────────────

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
