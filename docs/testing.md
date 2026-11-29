# Testing

## Unit tests (no Anki required)

`tests/anki_stubs.py` installs minimal `aqt`/`anki` stand-ins. Submodules are
loaded without executing `addon/__init__.py`, so no Anki or Qt is needed.

```bash
python3 -m unittest discover -s tests
```

The suite covers version bumping, packaging/filtering, config coercion,
merge-safe writes, profile-scoped paths, the post-update welcome helpers, and
scaffold placeholder replacement.

## Import-safety / syntax

```bash
python3 -c "import ast, pathlib; [ast.parse(p.read_text()) for p in pathlib.Path('addon').rglob('*.py')]"
```

`addon/__init__.py` guards `mw`, so the package can be imported outside Anki.
`config_io.py` and `logger.py` import Anki lazily inside functions.

## Live Anki smoke test

1. Symlink `addon/` into `addons21` (see [setup.md](setup.md)).
2. Restart Anki; open **Tools → Add-ons → QScroller Touch Scroll → Config** and check the
   General, Logs and Support tabs.
3. Edit a setting, Save, confirm it applies without restart.
4. Check the log path shown in the Logs tab and that Copy/Clear/Open Folder work.
5. Bump the version, restart, confirm the Support tab opens once, and that the
   supporter checkbox suppresses it afterwards.
6. Build the `.ankiaddon`, install from file, and repeat the basic checks.

## CI

`.github/workflows/ci.yml` runs the tests, syntax checks, a package-shape
assertion (`__init__.py` at ZIP root, no `meta.json`/logs) and the README size
check on pushes, PRs and manual runs.
