# osint-dossier

A terminal-based OSINT target profiler with structured case management, multi-tool orchestration, and PDF dossier export. Built for authorized investigations.

## Features

- **Case & target management** — create named cases and targets, track findings across sessions
- **Structured findings** — emails, domains, social accounts, breaches, aliases, addresses, vehicles, physical descriptions, timeline events, relationships
- **External tool runners** — sherlock, maigret, holehe, mosint, h8mail, theHarvester, whois, crt.sh, Wayback Machine, Gravatar, exiftool, onionsearch and phoneintel, all from one TUI, with "run all" per category
- **Self-updating** — `--update` upgrades every tool; the app offers a weekly update on startup
- **PDF export** — full dossier reports via ReportLab
- **Obsidian graph view** — findings written as linked Markdown, visualisable in Obsidian
- **Network canvas** — relationship graph export (`.canvas`)

## Requirements

- Python 3.10+
- Go (for mosint)
- Optional: Tor daemon running on `localhost:9050` (for onionsearch)

## Installation

Install Python dependencies:

```bash
# Arch / Omarchy
pip install -r requirements.txt --break-system-packages

# Debian / Ubuntu / macOS
pip install -r requirements.txt
```

For external tools (mosint, theHarvester, phoneintel), see [INSTALL.md](INSTALL.md).

Or let the app do it — missing Python packages are offered for install on first run, and

```bash
python osint-dossier.py --update   # install / upgrade all Python deps and tools
python osint-dossier.py --check    # show what's installed
```

## Quick Start

```bash
python osint-dossier.py
```

Navigation:

| Key | Action |
|-----|--------|
| ↑ ↓ Enter | move / select |
| Esc, ←, Ctrl+C | back (at the main menu: quit) |
| `q` | cancel a text prompt |
| Enter (when editing) | keep the current value · `-` clears it |
| Ctrl+C (while a tool runs) | stop the tool and keep partial results |

Section menus loop until you choose Back, so you can add several findings or run several tools in a row.

## Project Structure

```
osint-dossier/
├── osint-dossier.py        # Entry point
├── modules/
│   ├── menus.py            # TUI menus
│   ├── findings.py         # Add / edit / delete findings
│   ├── tools.py            # External tool runners
│   ├── report.py           # PDF export
│   ├── markdown.py         # Obsidian markdown writer
│   ├── canvas_gen.py       # Network graph canvas
│   ├── cases.py            # Case management
│   ├── meta.py             # Target metadata CRUD
│   ├── deps.py             # Dependency checks / --update
│   ├── runner.py           # Streaming tool runner (spinner, timeouts, Ctrl+C)
│   ├── ui.py               # Shared prompts & navigation keys
│   ├── helpers.py          # Shared utilities
│   └── config.py           # Path config
├── targets/                # Target data (gitignored)
├── cases/                  # Case data (gitignored)
├── requirements.txt
└── INSTALL.md
```

## External Tools

| Category | Tool | Purpose | Install |
|----------|------|---------|---------|
| Username | [sherlock](https://github.com/sherlock-project/sherlock) | 400+ sites | `--update` |
| Username | [maigret](https://github.com/soxoj/maigret) | 3000+ sites (optional, large) | `pip install maigret` or Setup menu |
| Email | [holehe](https://github.com/megadose/holehe) | sites the email is registered on | `--update` |
| Email | [mosint](https://github.com/alpkeskin/mosint) | breaches, socials, DNS | `go install github.com/alpkeskin/mosint/v3/cmd/mosint@latest` |
| Email | [h8mail](https://github.com/khast3x/h8mail) | breach hunting | `--update` |
| Email | Gravatar | public profile & linked accounts | built in |
| Domain | [theHarvester](https://github.com/laramies/theHarvester) | emails, subdomains | see INSTALL.md |
| Domain | whois | registrar, dates, contacts | OS package `whois` |
| Domain | crt.sh | subdomains from certificate logs | built in |
| Domain | Wayback Machine | archive history, old URLs | built in |
| Files | [exiftool](https://exiftool.org) | photo/document metadata incl. GPS | OS package |
| Phone | phoneintel | carrier, location | see INSTALL.md |
| Dark web | [onionsearch](https://github.com/megadose/OnionSearch) | dark web engines | `--update` (needs Tor) |

### Environment variables

| Variable | Default | Effect |
|----------|---------|--------|
| `OSINT_DOSSIER_HOME` | `~/osint-dossier` | vault location |
| `OSINT_AUTO_UPDATE` | unset | `1` = update weekly without asking, `0` = never prompt |
| `OSINT_SHERLOCK_SITE_TIMEOUT` | `10` | per-site timeout (s) |
| `OSINT_SHERLOCK_TIMEOUT` | `300` | whole-run timeout (s) |
| `OSINT_HARVESTER_SOURCES` | keyless sources | theHarvester `-b` list |

## Usage Notes

- All target and case data is stored locally and gitignored — never committed
- Use `--check` flag to diagnose missing tools: `python osint-dossier.py --check`
- onionsearch requires Tor: `sudo systemctl start tor`
- Stay ethical. Stay legal. Only run against targets you have authorisation to investigate.

## Contributing

1. Fork the repo and create a branch from `main`
2. Make your changes with clear commit messages
3. Open a pull request — all PRs require review before merging to `main`
