"""
deps.py — dependency checks and updates

  python osint-dossier.py --check     show what's installed
  python osint-dossier.py --update    install / upgrade everything

On startup the app checks (cheaply, offline) for missing Python packages and
offers to install them. Once a week it offers to update everything, because
username/email tools like sherlock and holehe go stale fast as sites change.

Env vars:
  OSINT_AUTO_UPDATE=1   update weekly without asking
  OSINT_AUTO_UPDATE=0   never prompt about updates
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

from rich.console import Console

from modules.config import BASE_DIR

console = Console()

REPO_DIR = Path(__file__).resolve().parent.parent
REQUIREMENTS = REPO_DIR / "requirements.txt"
STAMP_FILE = BASE_DIR / ".deps-updated"
SNOOZE_FILE = BASE_DIR / ".deps-snoozed"
UPDATE_INTERVAL_DAYS = 7

# import name → pip name, for the app itself
CORE_MODULES = {"rich": "rich", "questionary": "questionary", "reportlab": "reportlab"}

# Tool registry: name → how to find it, how to install/upgrade it
#   kind: pip (in requirements.txt), pip-optional (upgraded only if installed),
#         go, uv-git, system (OS package manager — we only advise)
TOOLS = {
    "sherlock":     {"kind": "pip", "pkg": "sherlock-project", "purpose": "username search (400+ sites)"},
    "holehe":       {"kind": "pip", "pkg": "holehe", "purpose": "email → registered accounts"},
    "h8mail":       {"kind": "pip", "pkg": "h8mail", "purpose": "breach hunting"},
    "onionsearch":  {"kind": "pip", "pkg": "onionsearch", "purpose": "dark web search (needs Tor)"},
    "maigret":      {"kind": "pip-optional", "pkg": "maigret", "purpose": "username search (3000+ sites)"},
    "mosint":       {"kind": "go", "pkg": "github.com/alpkeskin/mosint/v3/cmd/mosint@latest",
                     "purpose": "email OSINT"},
    "theHarvester": {"kind": "uv-git", "purpose": "domain recon (emails, subdomains)"},
    "phoneintel":   {"kind": "phoneintel", "purpose": "phone number OSINT"},
    "whois":        {"kind": "system", "purpose": "domain registration lookup",
                     "hint": "pacman -S whois · apt install whois · brew install whois"},
    "exiftool":     {"kind": "system", "purpose": "image / document metadata",
                     "hint": "pacman -S perl-image-exiftool · apt install libimage-exiftool-perl · brew install exiftool"},
}

HARVESTER_DIRS = [Path.home() / "tools" / "theHarvester", Path.home() / "Tools" / "theHarvester",
                  Path.home() / "theHarvester"]


# ── Detection ────────────────────────────────────────────────────────────────

def missing_core_modules() -> list[str]:
    return [pip for mod, pip in CORE_MODULES.items() if importlib.util.find_spec(mod) is None]


def tool_found(name: str) -> bool:
    if name == "theHarvester":
        return shutil.which("theHarvester") is not None or any(d.exists() for d in HARVESTER_DIRS)
    if name == "phoneintel":
        from modules.tools import phoneintel_path
        return phoneintel_path() is not None
    return shutil.which(name) is not None


def days_since_update() -> float | None:
    try:
        return (time.time() - float(STAMP_FILE.read_text().strip())) / 86400
    except (OSError, ValueError):
        return None


def _mark_updated():
    try:
        STAMP_FILE.parent.mkdir(parents=True, exist_ok=True)
        STAMP_FILE.write_text(str(time.time()))
    except OSError:
        pass


# ── pip plumbing ─────────────────────────────────────────────────────────────

def _in_venv() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def _externally_managed() -> bool:
    stdlib = sysconfig.get_paths().get("stdlib", "")
    return bool(stdlib) and (Path(stdlib) / "EXTERNALLY-MANAGED").exists()


def pip_cmd(*args: str) -> list[str]:
    """pip install command that works in a venv, on Arch (PEP 668) and elsewhere."""
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *args]
    if not _in_venv():
        cmd.append("--user")
        if _externally_managed():
            cmd.append("--break-system-packages")
    return cmd


def _installed_pip_packages() -> set[str]:
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "list", "--format=json",
                            "--disable-pip-version-check"],
                           capture_output=True, text=True, timeout=60)
        return {p["name"].lower() for p in json.loads(r.stdout or "[]")}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return set()


def _run_step(title: str, cmd: list, cwd: str | None = None, timeout: int = 900) -> bool:
    console.print(f"\n  [cyan]▸ {title}[/cyan]")
    console.print(f"    [dim]$ {' '.join(cmd)}[/dim]")
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        console.print(f"    [red]✗ {cmd[0]} not found[/red]")
        return False
    except subprocess.TimeoutExpired:
        console.print(f"    [red]✗ timed out after {timeout}s[/red]")
        return False
    except KeyboardInterrupt:
        console.print("    [yellow]⚠ skipped[/yellow]")
        return False
    if r.returncode == 0:
        console.print("    [green]✓ done[/green]")
        return True
    console.print(f"    [red]✗ failed (exit {r.returncode})[/red]")
    for line in (r.stderr or r.stdout).strip().splitlines()[-5:]:
        console.print(f"      [dim]{line[:150]}[/dim]")
    return False


def _go_bin_dir() -> Path | None:
    if not shutil.which("go"):
        return None
    try:
        r = subprocess.run(["go", "env", "GOBIN", "GOPATH"], capture_output=True, text=True, timeout=30)
        gobin, gopath = (r.stdout.splitlines() + ["", ""])[:2]
        return Path(gobin or Path(gopath) / "bin").resolve()
    except (OSError, subprocess.TimeoutExpired):
        return None


# ── Actions ──────────────────────────────────────────────────────────────────

def install_core_modules(missing: list[str]) -> bool:
    return _run_step(f"Installing {', '.join(missing)}", pip_cmd(*missing))


def update_all(include_optional: bool = True) -> bool:
    """Install/upgrade Python deps and refresh external tools. Returns True if all steps passed."""
    console.rule("[bold cyan]Updating dependencies[/bold cyan]")
    results = []

    results.append(_run_step("Python packages (requirements.txt)",
                             pip_cmd("--upgrade", "-r", str(REQUIREMENTS))))

    if include_optional:
        installed = _installed_pip_packages()
        optional = [t["pkg"] for t in TOOLS.values()
                    if t["kind"] == "pip-optional" and t["pkg"].lower() in installed]
        if optional:
            results.append(_run_step(f"Optional tools ({', '.join(optional)})",
                                     pip_cmd("--upgrade", *optional)))

    mosint = shutil.which("mosint")
    gobin = _go_bin_dir()
    if mosint and (gobin is None or not Path(mosint).resolve().is_relative_to(gobin)):
        console.print(f"\n  [dim]▸ mosint at {mosint} is managed by your package manager — skipped[/dim]")
    elif shutil.which("go"):
        results.append(_run_step("mosint (go install)", ["go", "install", TOOLS["mosint"]["pkg"]]))
    else:
        console.print("\n  [yellow]▸ mosint skipped — Go is not installed[/yellow]")

    for d in HARVESTER_DIRS:
        if (d / ".git").exists():
            ok = _run_step(f"theHarvester (git pull in {d})", ["git", "pull", "--ff-only"], cwd=str(d))
            if ok and shutil.which("uv"):
                ok = _run_step("theHarvester (uv sync)", ["uv", "sync"], cwd=str(d))
            results.append(ok)
            break

    passed = all(results)
    if passed:
        _mark_updated()
    console.print()
    console.print("  [green]✓ All updates finished[/green]" if passed
                  else "  [yellow]⚠ Some updates failed — see above[/yellow]")
    console.print()
    return passed


def print_status():
    """Table of every tool and whether it's available."""
    from rich.table import Table
    from rich import box

    t = Table(box=box.SIMPLE_HEAD, header_style="bold cyan", show_edge=False)
    t.add_column("", width=2)
    t.add_column("Tool", style="white")
    t.add_column("Purpose", style="dim")
    t.add_column("Install", style="dim")

    for name, info in TOOLS.items():
        ok = tool_found(name)
        if info["kind"] in ("pip", "pip-optional", "go"):
            how = "--update" if info["kind"] != "pip-optional" else f"pip install {info['pkg']}"
        elif info["kind"] == "uv-git":
            how = "see INSTALL.md"
        elif info["kind"] == "phoneintel":
            how = "see INSTALL.md"
        else:
            how = info.get("hint", "")
        optional = info["kind"] in ("pip-optional", "system")
        mark = "[green]✓[/green]" if ok else ("[yellow]–[/yellow]" if optional else "[red]✗[/red]")
        t.add_row(mark, name, info["purpose"], "" if ok else how)

    console.print()
    console.print(t)

    if shutil.which("theHarvester"):
        from modules.tools import harvester_command
        if harvester_command() is None:
            console.print("  [yellow]⚠ theHarvester is installed but fails to start "
                          "(run `theHarvester -h` to see why). A uv install in ~/tools/theHarvester "
                          "is used automatically if present.[/yellow]")

    days = days_since_update()
    when = "never" if days is None else f"{days:.0f} day(s) ago"
    console.print(f"  [dim]Last dependency update: {when} · run with --update to refresh[/dim]\n")


def startup_check():
    """Cheap startup check: offer missing installs and a weekly update."""
    from modules.ui import confirm

    missing = [n for n, i in TOOLS.items() if i["kind"] == "pip" and not tool_found(n)]
    pref = os.environ.get("OSINT_AUTO_UPDATE", "").strip()
    days = days_since_update()

    try:
        snoozed = time.time() - float(SNOOZE_FILE.read_text().strip()) < 86400
    except (OSError, ValueError):
        snoozed = False

    def _snooze():
        # Don't nag every launch — ask again tomorrow
        try:
            SNOOZE_FILE.parent.mkdir(parents=True, exist_ok=True)
            SNOOZE_FILE.write_text(str(time.time()))
        except OSError:
            pass

    if missing and not snoozed:
        console.print(f"  [yellow]Missing tools:[/yellow] {', '.join(missing)}")
        if confirm("  Install missing tools now?", default=True):
            update_all()
        else:
            _snooze()
        return

    if pref == "0":
        return
    if (days is None or days >= UPDATE_INTERVAL_DAYS) and (pref == "1" or not snoozed):
        if pref == "1":
            update_all()
            return
        age = "have never been updated" if days is None else f"were last updated {days:.0f} days ago"
        console.print(f"  [dim]Tools {age}. Sites change often, so stale tools miss accounts.[/dim]")
        if confirm("  Update tools now?", default=False):
            update_all()
        else:
            _snooze()
