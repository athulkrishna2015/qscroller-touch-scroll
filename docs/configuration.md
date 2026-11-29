# Configuration reference

## Where values live

| File | Role |
|------|------|
| `addon/config.json` | shipped defaults (committed, packaged) |
| `addon/meta.json` | Anki-managed user overrides (never commit or ship) |
| `addon/constants.py` | keys + `DEFAULTS` (single source of truth) |
| `addon/config.md` | reference shown by Anki's config editor |

`mw.addonManager.getConfig(package)` merges defaults and user overrides.
`config.py` wraps it, coerces every value and caches a frozen `Settings`.
Writes go through `config_io.write_pretty_config_preserve_keys`, which merges
onto the on-disk config so an incoming snapshot can never drop existing keys.

## Shipped defaults

```json
{
  "enabled": true,
  "greeting": "Hello from QScroller Touch Scroll",
  "max_items": 5,
  "debug_logging": false,
  "auto_clear_logs": true,
  "config_version": 1
}
```

## Keys

- `enabled` (bool, `true`) — demo hook on/off.
- `greeting` (string) — example text.
- `max_items` (int, `5`, clamped `0..50`) — example numeric option.
- `debug_logging` (bool, `false`) — set the logger to DEBUG; controlled by the
  Logs tab checkbox.
- `auto_clear_logs` (bool, `true`) — clear the current log at profile open;
  controlled by the Logs tab checkbox.
- `config_version` (int, `1`) — internal migration marker; do not expose it in
  the UI.

## Validation

Booleans accept native bools, numbers and strings (`yes`, `off`, …). Integers
are clamped; wrong types fall back to the declared default. `ensure_defaults()`
back-fills missing keys and persists once. Avoid underscore-prefixed keys —
Anki reserves them.

## Adding a key

1. Add the constant and default to `addon/constants.py`.
2. Mirror it in `config.json` and `config.md`.
3. Add a field to `Settings` and a coercion in `config.py`.
4. Add a widget to `config_ui/tab_general.py` (built from `DEFAULTS`).
5. Document it here and in `config.md`.
