# osint-dossier — Installation Guide

## Python Dependencies

The quickest route — installs/upgrades every Python dependency and pip-based tool
(sherlock, holehe, h8mail, onionsearch) and refreshes mosint / theHarvester:

```bash
python osint-dossier.py --update
```

Or install manually:

### Arch / Omarchy
```bash
pip install -r requirements.txt --break-system-packages
```

### Debian / Ubuntu
```bash
pip install -r requirements.txt
```

### macOS
```bash
pip3 install -r requirements.txt
```

---

## External Tools

### mosint (email OSINT)

mosint is a Go binary. Install Go first if you don't have it.

#### Arch / Omarchy
```bash
sudo pacman -S go
```

#### Debian / Ubuntu
```bash
sudo apt install golang-go
```

#### macOS
```bash
brew install go
```

#### Install mosint (all platforms)
```bash
go install -v github.com/alpkeskin/mosint/v3/cmd/mosint@latest
```

Add Go binaries to PATH:

```bash
# zsh
echo 'export PATH=$PATH:$(go env GOPATH)/bin' >> ~/.zshrc
source ~/.zshrc

# bash
echo 'export PATH=$PATH:$(go env GOPATH)/bin' >> ~/.bashrc
source ~/.bashrc
```

Set up config file:
```bash
curl -o ~/.mosint.yaml https://raw.githubusercontent.com/alpkeskin/mosint/master/example-config.yaml
```

Verify:
```bash
mosint --version
```

---

### theHarvester (domain/email recon)

theHarvester uses `uv` for dependency management. Clone it somewhere outside
the osint-dossier directory — recommended: `~/tools/theHarvester`

#### Install uv (all platforms)
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.zshrc  # or ~/.bashrc
```

#### Arch / Omarchy
```bash
mkdir -p ~/tools
cd ~/tools
git clone https://github.com/laramies/theHarvester
cd theHarvester
uv sync
```

#### Debian / Ubuntu
```bash
sudo apt install git
mkdir -p ~/tools
cd ~/tools
git clone https://github.com/laramies/theHarvester
cd theHarvester
uv sync
```

#### macOS
```bash
brew install git
mkdir -p ~/tools
cd ~/tools
git clone https://github.com/laramies/theHarvester
cd theHarvester
uv sync
```

#### Verify
```bash
cd ~/tools/theHarvester
uv run theHarvester -h
```

> Note: theHarvester must be run as `uv run theHarvester` from its directory.
> osint-dossier handles this automatically via tools.py.

---

### sherlock (username OSINT)

#### Arch / Omarchy
```bash
pip install sherlock-project --break-system-packages
```

#### Debian / Ubuntu
```bash
pip install sherlock-project
```

#### macOS
```bash
pip3 install sherlock-project
```

---

### h8mail, holehe, onionsearch

Installed by `requirements.txt` / `--update`.

### maigret (optional — bigger sherlock)

```bash
pip install maigret --user --break-system-packages   # Arch
pip install maigret                                   # venv / others
```

### whois and exiftool (system packages)

```bash
sudo pacman -S whois perl-image-exiftool              # Arch / Omarchy
sudo apt install whois libimage-exiftool-perl         # Debian / Ubuntu
brew install whois exiftool                           # macOS
```

> Note (Arch): the `theharvester` system package can break when a Python
> dependency is missing (e.g. `No module named 'aiohttp_socks'`). osint-dossier
> detects that and falls back to a uv install in `~/tools/theHarvester`.

---

## Verify Everything is Working

```bash
python osint-dossier.py --check
```

---

## Obsidian Setup

1. Install Obsidian from https://obsidian.md
2. Open Obsidian → File → Open Vault
3. Select `~/osint-dossier`
4. Enable Graph View from the left sidebar

---

## Quick Start

```bash
cd ~/osint-dossier
python osint-dossier.py
```
