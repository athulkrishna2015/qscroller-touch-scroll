# AGENTS.md

Guidance for contributors and AI assistants. This template mirrors the
**AI-Hints** add-on's structure and conventions; keep them when adapting it.

## Project layout

```
addon/                      # payload, zipped into .ankiaddon
  __init__.py               # startup on profile_did_open, meta backups, hooks
  constants.py              # ADDON_NAME/PACKAGE, config keys, DEFAULTS
  config.py                 # typed cached config; delegates writes to config_io
  config_io.py              # merge-safe meta.json writes, atomic sidecars, data dir
  logger.py                 # rotating file log, rebound at profile open
  reviewer_hooks.py         # hook registration and callbacks
  config_ui/                # main_dialog.py, tab_*.py, widgets.py
  config.json / config.md   # shipped defaults + config-editor reference
  manifest.json / VERSION   # package metadata
  Support/                  # your own QR images (no payment data shipped)
docs/                       # index, setup, development, configuration,
                            # architecture, storage, troubleshooting, packaging,
                            # ankiweb, testing
tests/                      # unittest suite with aqt/anki stubs
.github/workflows/          # ci.yml, release.yml
.agents/AGENTS.md
bump.py / make_ankiaddon.py / scaffold.py
```

## Runtime files

Config lives in `addon/meta.json`; mutable state and logs live in the profile
folder `<profile>/qscroller_touch_scroll_bin/`. `resolve_data_file()` / `logger._log_path()`
resolve the paths; `MY_ADDON_DATA_DIR` redirects them in tests. The canonical
log is `<profile>/qscroller_touch_scroll_bin/qscroller_touch_scroll.log`, rotated to `.1`–`.3` at profile
open. `meta.json` is backed up to `.bak`, `.bak.1`, `.bak.2` at startup.
See [../docs/storage.md](../docs/storage.md).

## Conventions

- `__init__.py` is import-safe when `mw` is absent; no Anki work at import time.
- One tab per file under `config_ui/`; `main_dialog.py` wires tabs.
- Config writes go through `addonManager.writeConfig` or
  `config_io.write_pretty_config_preserve_keys`. Never `open("meta.json", "w")`.
- Sidecar JSON uses `atomic_write_json` (temp file + `os.replace`).
- Log thread identity with `logger.log_context.source`.
- Wrap optional Anki APIs; support `gui_hooks` and legacy `addHook`; defer UI
  with `QTimer.singleShot`.
- Comment-light code; clear names and docstrings preferred.
- Never commit or ship `meta.json*`, logs, `user_files/`, `.tmp-*`, caches,
  `*.ankiaddon`, or payment/QR assets from other projects.

## Testing

```bash
python3 -m unittest discover -s tests
```

Stubs live in `tests/anki_stubs.py`. Submodules are loaded without executing
`addon/__init__.py`, so tests need no Anki installation.

## Release

Draft a GitHub release first; publishing it fires `.github/workflows/release.yml`,
which rebuilds from the tag, attaches the package and uploads to AnkiWeb.
AnkiWeb secrets: `ANKIWEB_USERNAME` / `ANKIWEB_PASSWORD`; add-on ID variable:
`ANKIWEB_ADDON_ID` (unset for the first publish). `README.md` must stay under
65 535 bytes. Use the `dry_run` input to rehearse. Never publish from a branch.
