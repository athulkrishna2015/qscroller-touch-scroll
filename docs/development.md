# Development workflow

## Iteration loop

1. Edit a file in `addon/`.
2. **Tools → Add-ons → Reload** (or restart Anki).
3. `python3 -m unittest discover -s tests`.
4. Before release: build and install the `.ankiaddon` in a clean profile.

## Conventions (mirroring AI-Hints)

- **Separate source from payload.** Only `addon/` is shipped; docs/tests/scripts live outside.
- **Import-safe entry point.** `addon/__init__.py` guards `mw` so submodules
  can be imported in tests without Anki. Anki-only imports belong in modules
  loaded from that guard.
- **One tab per file** under `config_ui/`; `main_dialog.py` wires tabs.
- **Config writes are merge-safe.** Use `addonManager.writeConfig` (default) or
  `config_io.write_pretty_config_preserve_keys`. Never hand-write `meta.json`
  with `open(..., "w")` — a truncation race can destroy the user's config.
- **Atomic sidecar writes.** Mutable JSON state uses `atomic_write_json`
  (temp file + `os.replace`). State lives in the profile, not in the add-on.
- **Log context.** Set `logger.log_context.source` in worker threads; the
  `ContextFilter` prefixes records so the Logs tab can tell them apart.
- **Comment-light code.** Prefer clear names and docstrings over inline noise.
- **Defensive APIs.** Wrap optional Anki APIs in `try/except`; support both
  `gui_hooks` and legacy `addHook`. Defer UI work with `QTimer.singleShot`.
- **Never ship state.** `meta.json`, logs, `user_files/`, `__pycache__` and
  `.tmp-*` are gitignored and excluded from the package.

## Hooks cheat sheet

```python
from aqt import gui_hooks
from anki.hooks import addHook

gui_hooks.profile_did_open.append(on_profile_loaded)
addHook("showQuestion", on_show_question)
```

| Hook | Fires |
|------|-------|
| `gui_hooks.profile_did_open` | profile loaded |
| `gui_hooks.profile_will_close` | profile closing |
| `showQuestion` / `showAnswer` | card shown (legacy) |
| `gui_hooks.reviewer_will_show` | reviewer built |
| `gui_hooks.browser_menus_did_init` | browser menu ready |
| `gui_hooks.editor_did_init` | editor created |

## Config migration

Increment `config_version` in `constants.DEFAULTS` and add a step to
`on_profile_loaded` in `addon/__init__.py` for existing users, then write the
config back with `mw.addonManager.writeConfig`. Log the migration.

## Release flow

Commits go on the default branch. Bump and build locally to sanity-check, add a
changelog entry, then:

```bash
git add . && git commit -m "Release v0.1.1"
git tag -a v0.1.1 -m "QScroller Touch Scroll v0.1.1"
git push origin main --tags
gh release create v0.1.1 --title "QScroller Touch Scroll v0.1.1" --notes "..." --draft
gh release edit v0.1.1 --draft=false     # this fires the workflow
```

Draft first: publishing is the only gate before an irreversible AnkiWeb upload.
CI derives the version from the tag and attaches the built package — do not
attach an asset yourself. See [ankiweb.md](ankiweb.md).
