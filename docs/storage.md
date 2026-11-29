# Storage & logs

Mutable state lives in the active Anki **profile folder** so it survives add-on
updates (files inside `addon/` are wiped on reinstall). Config itself still
lives in `addon/meta.json`, managed by Anki.

## Runtime paths

| Path | Purpose |
|------|---------|
| `<profile>/qscroller_touch_scroll_bin/qscroller_touch_scroll.log` | current session log (canonical) |
| `<profile>/qscroller_touch_scroll_bin/qscroller_touch_scroll.log.1` … `.3` | three previous sessions |
| `addon/meta.json` | user config + `supporter_opt_out`, `last_seen_version` |
| `addon/meta.json.bak`, `.bak.1`, `.bak.2` | startup config backups |
| `<profile>/qscroller_touch_scroll_bin/<name>.json` | your sidecar state (use `atomic_write_json`) |

Profile folder examples: `~/.local/share/Anki2/User 1/` (Linux),
`~/Library/Application Support/Anki2/User 1/` (macOS),
`%APPDATA%\Anki2\User 1\` (Windows).

`config_io.addon_data_dir()` returns `<profile>/qscroller_touch_scroll_bin`, with a fallback
to the add-on folder when no profile is open (tests, headless import). Set the
environment variable `MY_ADDON_DATA_DIR` to redirect all state to a throwaway
directory in tests.

## Logging details

- `logger.py` uses `RotatingFileHandler` with `maxBytes=5 MB`, `backupCount=3`
  and format `%(asctime)s - %(levelname)s - %(message)s`.
- The file handler is attached in `rebind_file_logging()` at `profile_did_open`
  — not at import time — so the Logs tab, the handler and "Clear Log" all use
  one path. `doRollover()` on startup starts each Anki session with a fresh log.
- `debug_logging` selects DEBUG vs INFO; the Logs tab toggles it live.
- `auto_clear_logs` calls `clear_log_file()` on startup.
- `log_context.source` (thread-local) prefixes records via `ContextFilter`,
  e.g. `[BATCH] message`. Set it in worker threads.
- In tests, `get_logger()` attaches a `NullHandler` so nothing is written to a
  user's log.

## Logs tab

`config_ui/tab_logs.py` streams the file off the GUI thread through
`mw.taskman`, groups multi-line records, filters by level (and above) and free
text, colourises levels, hyperlinks URLs, and caps rendering at 4 000 matching
lines. Buttons: Copy Path, Open Folder, Refresh, Copy, Clear Log. A 1-second
timer refreshes only when the file/filters change.

Never log API keys, passwords or full personal data.
