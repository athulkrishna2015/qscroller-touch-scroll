# Architecture

## Module map

```
anki / aqt
   │  addonManager (config + meta), gui_hooks, taskman
   ▼
addon/
   __init__.py        entry point; startup on profile_did_open
   config.py          typed, cached config; delegates writes to config_io
   config_io.py       merge-safe meta.json writes, atomic sidecar writes, data dir
   logger.py          rotating file log, rebound to the profile path at startup
   reviewer_hooks.py  hook registration and demo callbacks
   config_ui/
      __init__.py     init_config_ui(): Config action + welcome/close hooks
      main_dialog.py  Settings dialog + post-update Support welcome
      tab_general.py  config keys built from DEFAULTS
      tab_logs.py     streamed, filtered log viewer (background thread)
      tab_support.py  support links + supporter opt-out
      widgets.py      NoWheelComboBox
```

## Startup sequence

1. Anki imports `addon/__init__.py` (before a profile may be open). It records
   `ADDON_PACKAGE` and only continues if `mw.addonManager` exists.
2. `gui_hooks.profile_did_open` → `on_profile_loaded`:
   - `logger.rebind_file_logging()` attaches the file handler at the current
     profile-scoped path and rolls over the previous session's log.
   - `meta.json` is rotated to `.bak` (keeping `.bak.1`/`.bak.2`).
   - `auto_clear_logs` clears the current log; `debug_logging` sets the level.
   - a delayed `QTimer.singleShot(2000, ...)` hook runs startup work.
3. `init_hooks()` registers reviewer hooks and `setConfigUpdatedAction`.
4. `init_config_ui()` registers the Config button, the update-welcome check and
   a shutdown hook that closes the dialog.
5. `gui_hooks.profile_will_close` closes the dialog and stops timers.

## Data flow

```
reviewer hook / UI
      │
      ▼
config.get_settings() ── cached Settings(enabled, greeting, ...)
      │
      ▼
logger / logger.log_context  ──► <profile>/qscroller_touch_scroll_bin/qscroller_touch_scroll.log
      │                                  │
      │                                  ▼
      │                          config_ui/tab_logs.py (stream, filter, render)
      ▼
config_io.write_pretty_config_preserve_keys → addonManager.writeConfig → meta.json
```

## Anki APIs used

| API | Purpose |
|-----|---------|
| `mw.addonManager.getConfig / writeConfig` | config read / canonical write |
| `setConfigAction` | Config button opens our dialog |
| `setConfigUpdatedAction` | refresh cache after an edit |
| `addonMeta / writeAddonMeta` | supporter opt-out, `last_seen_version` |
| `addonsFolder`, `mw.pm.profileFolder()` | add-on dir vs profile-scoped data dir |
| `mw.taskman.run_in_background` | log streaming off the GUI thread |
| `gui_hooks.profile_did_open / profile_will_close` | startup / shutdown |
| `anki.hooks.addHook` | legacy reviewer hooks |
| `aqt.qt` | dialog widgets |

## Why `__name__` matters

Anki imports the add-on under the `addons21` folder name — the numeric AnkiWeb
ID in production or a `_dev` symlink in development. Use
`__name__.split(".")[0]` (or `addonManager.addonFromModule(__name__)`) for
metadata/config calls so both environments work. See
[setup.md](setup.md#develop-locally-symlink).

## Packaging boundary

Only `addon/` is zipped, with `addon/__init__.py` at the archive root. See
[packaging.md](packaging.md) and [storage.md](storage.md).
