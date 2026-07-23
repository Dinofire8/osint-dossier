# osint-dossier

A terminal-based OSINT target profiler with structured case management, multi-tool orchestration, and PDF dossier export. Built for authorized investigations.

## Features

- **Case & target management** — create named cases and targets, track findings across sessions
- **Structured findings** — emails, domains, social accounts, breaches, aliases, addresses, vehicles, physical descriptions, timeline events, relationships
- **External tool runners** — theHarvester, mosint, sherlock, h8mail, onionsearch, phoneintel all invoked from a single TUI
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

Verify everything is working:

```bash
python osint-dossier.py --check
```

## Quick Start

```bash
python osint-dossier.py
```

Navigate with arrow keys, `Ctrl+C` to go back at any menu, `q` to cancel a text prompt.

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
│   ├── helpers.py          # Shared utilities
│   └── config.py           # Path config
├── targets/                # Target data (gitignored)
├── cases/                  # Case data (gitignored)
├── requirements.txt
└── INSTALL.md
```

## External Tools

| Tool | Purpose | Install |
|------|---------|---------|
| [mosint](https://github.com/alpkeskin/mosint) | Email OSINT | `go install github.com/alpkeskin/mosint/v3/cmd/mosint@latest` |
| [theHarvester](https://github.com/laramies/theHarvester) | Domain / email recon | `git clone` + `uv sync` |
| [sherlock](https://github.com/sherlock-project/sherlock) | Username search | included in `requirements.txt` |
| [h8mail](https://github.com/khast3x/h8mail) | Breach hunting | included in `requirements.txt` |
| [holhe](https://github.com/megadose/holehe) | Platform account checker (email) | included in `requirements.txt` |
| [onionsearch](https://github.com/megadose/OnionSearch) | Dark web search | included in `requirements.txt` |
| [phoneintel](https://github.com/rdegges/phoneintel) | Phone OSINT | `pip install phoneintel` |

## Usage Notes

- All target and case data is stored locally and gitignored — never committed
- Use `--check` flag to diagnose missing tools: `python osint-dossier.py --check`
- onionsearch requires Tor: `sudo systemctl start tor`
- Stay ethical. Stay legal. Only run against targets you have authorisation to investigate.

## Contributing

1. Fork the repo and create a branch from `main`
2. Make your changes with clear commit messages
3. Open a pull request — all PRs require review before merging to `main`
