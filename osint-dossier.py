#!/usr/bin/env python3
"""osint-dossier — OSINT target profiler with Obsidian graph view output

Usage:
  python osint-dossier.py            start the TUI
  python osint-dossier.py --check    show which tools are installed
  python osint-dossier.py --update   install / upgrade all dependencies and tools
  python osint-dossier.py --no-update-check   skip the startup update prompt
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _bootstrap_core_deps():
    """If rich/questionary/reportlab are missing, offer to install them, then restart."""
    import importlib.util
    missing = [m for m in ("rich", "questionary", "reportlab") if importlib.util.find_spec(m) is None]
    if not missing:
        return
    print(f"Missing Python packages: {', '.join(missing)}")
    try:
        answer = input("Install them now? [Y/n] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "n"
    if answer not in ("", "y", "yes"):
        print("Install manually with:  python osint-dossier.py --update")
        sys.exit(1)

    # deps.py only needs rich for printing, so use a minimal pip call here
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    cmd = [sys.executable, "-m", "pip", "install", "-r",
           str(Path(__file__).resolve().parent / "requirements.txt")]
    if not in_venv:
        import sysconfig
        cmd.append("--user")
        if (Path(sysconfig.get_paths()["stdlib"]) / "EXTERNALLY-MANAGED").exists():
            cmd.append("--break-system-packages")
    print("$ " + " ".join(cmd))
    if subprocess.call(cmd) != 0:
        print("Install failed — see the pip output above.")
        sys.exit(1)
    os.execv(sys.executable, [sys.executable] + sys.argv)


def main():
    _bootstrap_core_deps()

    from modules import deps

    if "--check" in sys.argv:
        deps.print_status()
        return
    if "--update" in sys.argv:
        deps.update_all()
        deps.print_status()
        return
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        return

    from modules.helpers import ensure_dirs
    from modules.menus import banner, menu_main

    ensure_dirs()
    banner()
    if "--no-update-check" not in sys.argv:
        deps.startup_check()
    menu_main()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Stay ethical. Stay legal.\n")
