# Troubleshooting

| Symptom | What to check |
|---------|---------------|
| Add-on does not appear after symlinking | Link target must be `addon/` (contains `__init__.py`), then restart Anki |
| Config button missing | `manifest.json` present; `init_config_ui()` registered `setConfigAction` |
| Settings not applied | `setConfigUpdatedAction` must call `refresh_settings()`; save via the dialog |
| Config appears lost / defaults returned | Restore `addon/meta.json.bak` / `.bak.1` / `.bak.2`; never hand-truncate meta.json |
| Config keys disappear after a save | Writes must go through `config_io.write_pretty_config_preserve_keys` |
| Logs tab empty | Path shown in the tab; confirm `<profile>/qscroller_touch_scroll_bin/qscroller_touch_scroll.log` exists and level filter is low enough |
| Log file split across locations | File handler must be (re)bound at `profile_did_open`, not imported at module level |
| Support tab opens every restart | Check `last_seen_version` and `supporter_opt_out` in `meta.json` |
| Changes not picked up | Restart Anki / Reload; delete stale `__pycache__/` |
| Windows symlink denied | Elevated PowerShell or Developer Mode |
| AnkiWeb "Description too large" | `README.md` must be < 65 535 bytes |
| CI failed after release published | Fix on the branch and re-run Actions → Release → Run workflow with the tag |

For deeper debugging, enable **Debug logging** in the Logs tab and reproduce
the issue; paste the relevant lines from the current log (not secrets).
