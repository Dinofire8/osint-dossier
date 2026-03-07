# osint-dossier — Installation Guide

## Python Dependencies

```bash
pip install rich questionary --break-system-packages
```

## External Tools

### mosint (email OSINT)

```bash
go install -v  github.com/alpkeskin/mosint/v3/cmd/mosint@latest
```

Add to PATH if not already:

```bash
echo 'export PATH=$PATH:$(go env GOPATH)/bin' >> ~/.zshrc
source ~/.zshrc
```

Config file required:

```bash
curl -o ~/.mosint.yaml https://raw.githubusercontent.com/alpkeskin/mosint/master/example-config.yaml
```

### theHarvester (domain/email recon)

On Arch / Omarchy:

```bash
pipx install theHarvester
```

Or via git:

```bash
git clone https://github.com/laramies/theHarvester.git
cd theHarvester
pip install -r requirements/base.txt --break-system-packages
```

### sherlock (username OSINT) — optional

```bash
pipx install sherlock-project
```

### h8mail (breach hunting) — optional

```bash
pipx install h8mail
```

## Verify Everything is Working

```bash
python osint-dossier.py --check
```

Or manually:

```bash
mosint --version
theHarvester --version
sherlock --version
h8mail --version
```

## Obsidian Setup

1. Install Obsidian from https://obsidian.md
2. Open Obsidian → File → Open Vault
3. Select `~/osint-dossier`
4. Enable Graph View from the left sidebar

## Quick Start

```bash
cd ~/osint-dossier
python osint-dossier.py
```
