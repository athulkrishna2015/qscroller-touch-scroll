# Build & packaging

| Script | Purpose |
|--------|---------|
| `bump.py` | increment/set version in `addon/VERSION` and `addon/manifest.json` |
| `make_ankiaddon.py` | bump patch, then ZIP `addon/` into a `.ankiaddon` |

## Versioning

`major.minor` or `major.minor.patch`; `bump.py` keeps `VERSION` and both
`version` / `human_version` in the manifest in sync.

```bash
python3 bump.py                 # patch
python3 bump.py minor
python3 bump.py major
python3 bump.py 2.3.4           # explicit
python3 bump.py --addon-dir addon patch
```

## Building

```bash
python3 make_ankiaddon.py                 # bump + package
python3 make_ankiaddon.py 1.0.0           # explicit version
python3 make_ankiaddon.py --clean         # remove older packages first
```

Output: `<package>_v<version>_<YYYYMMDDHHMM>.ankiaddon` in the repo root. The
name comes from `manifest.json`; older packages are kept unless `--clean`.

## Included / excluded

Only `addon/` is zipped, with `__init__.py` at the **archive root**.

- **Included:** `*.py` (including `config_ui/`), `config.json`, `config.md`,
  `manifest.json`, `VERSION`, `Support/` and other runtime assets.
- **Excluded:** `meta.json` and `meta.json.bak*`, `*.log*`, `user_files/`,
  `.tmp-*.json`, `__pycache__/`, `*.py[cod]`, `.git/`, anything matched by
  `.gitignore`, and all repository-level files.

## Smoke-test

1. `python3 make_ankiaddon.py`.
2. Anki → **Tools → Add-ons → Install from file…**.
3. Restart; check the Config dialog, Logs tab and Support tab.
4. Uninstall any `_dev` symlink copy using the same package id first.

Verify the ZIP shape without Anki:

```bash
python3 - <<'PY'
import glob, zipfile
names = set(zipfile.ZipFile(glob.glob('*.ankiaddon')[0]).namelist())
assert '__init__.py' in names and 'meta.json' not in names
PY
```
