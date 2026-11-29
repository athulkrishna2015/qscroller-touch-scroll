# QScroller Touch Scroll — Configuration

Anki shows this file in **Tools → Add-ons → QScroller Touch Scroll → Config**. The values
are the shipped defaults; your edits live in Anki's `meta.json` and are merged
on top of these defaults automatically.

- `enabled` (bool, default `true`) — turn the add-on on/off without disabling it.
- `touch_scroll` (bool, default `true`) — install touch scrolling on the Browser list.
- `drag_threshold` (float, default `6.0`) — touch movement (px) before a drag counts
  as scrolling instead of a tap; taps still select one card.
- `kinetic` (bool, default `true`) — add inertial scrolling after a quick flick.
- `greeting` (string) — unused showcase value kept from the template.
- `max_items` (int, default `5`) — unused showcase value from the template.
- `debug_logging` (bool, default `false`) — DEBUG log level; also the Logs tab
  checkbox.
- `auto_clear_logs` (bool, default `true`) — clear the session log on startup;
  also the Logs tab checkbox.
- `config_version` (int, default `1`) — internal migration marker; do not edit.

Prefer the **Config** dialog (General tab) over editing raw JSON. See
[`docs/configuration.md`](../docs/configuration.md) in the repository for the
full reference and validation rules.
