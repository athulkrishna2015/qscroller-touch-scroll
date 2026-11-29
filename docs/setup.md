# Setup & installation

Targets **Anki 2.1.50+** (Qt6 / PyQt6, Python 3.10+). No third-party runtime
dependencies.

## Install the packaged add-on

1. `python3 make_ankiaddon.py` (builds a `.ankiaddon`).
2. In Anki: **Tools → Add-ons → Get Add-ons… → Install from file…**.
3. Select the package and restart Anki.
4. **Tools → Add-ons → QScroller Touch Scroll → Config** opens Settings (General / Logs /
   Support tabs).

## Develop locally (symlink)

Symlink the **`addon/` folder** — not the repo root — so Anki loads live code
on every restart (or **Tools → Add-ons → Reload**).

```bash
git clone <your-repo> qscroller-touch-scroll && cd qscroller-touch-scroll
```

**Linux / macOS:**

```bash
ln -s "$(pwd)/addon" "$HOME/.local/share/Anki2/addons21/qscroller_touch_scroll_dev"
```

**macOS:**

```bash
ln -s "$(pwd)/addon" "$HOME/Library/Application Support/Anki2/addons21/qscroller_touch_scroll_dev"
```

**Windows (Admin PowerShell or Developer Mode):**

```powershell
New-Item -ItemType SymbolicLink `
  -Path "$env:APPDATA\Anki2\addons21\qscroller_touch_scroll_dev" `
  -Target "$pwd\addon"
```

Use a `_dev` suffix if the published add-on is already installed under its
numeric AnkiWeb ID. Metadata/config calls use `__name__.split(".")[0]`, so the
same code works under either folder name. You can also name the link after the
numeric ID to mimic production exactly.

## Repository layout

```
qscroller-touch-scroll/
├── addon/                     # Anki payload (symlinked + zipped)
│   ├── __init__.py            # startup: log binding, config migration, hooks, UI
│   ├── constants.py           # names, config keys, DEFAULTS
│   ├── config.py              # typed, cached config access
│   ├── config_io.py           # merge-safe meta.json writes, data-dir helpers
│   ├── logger.py              # rotating file log, profile-scoped path
│   ├── reviewer_hooks.py      # hook registration + demo callbacks
│   ├── config_ui/            # dialog: main_dialog.py, tab_*.py, widgets.py
│   ├── config.json            # shipped defaults
│   ├── config.md              # Anki config-editor reference
│   ├── manifest.json          # name / package / version
│   ├── VERSION
│   └── Support/               # your optional QR images (none included)
├── docs/
├── tests/
├── .github/workflows/         # ci.yml, release.yml
├── .agents/AGENTS.md
├── bump.py
├── make_ankiaddon.py
├── scaffold.py
├── changelog.md
├── README.md
└── LICENSE.md
```

## Commands

```bash
python3 -m unittest discover -s tests
python3 bump.py patch                     # 0.1.0 -> 0.1.1
python3 make_ankiaddon.py                 # bump + build
python3 make_ankiaddon.py 1.0.0           # explicit version
python3 make_ankiaddon.py --clean         # remove older packages
```

## Syntax check without Anki

```bash
python3 -c "import ast, pathlib; [ast.parse(p.read_text()) for p in pathlib.Path('addon').rglob('*.py')]"
```
