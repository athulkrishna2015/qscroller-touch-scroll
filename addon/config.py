"""Read, validate and cache the add-on config.

Writes go through ``config_io.write_pretty_config_preserve_keys`` so an
incomplete snapshot can never drop keys that already exist on disk.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import config_io
from .constants import (
    ADDON_PACKAGE,
    CFG_AUTO_CLEAR_LOGS,
    CFG_CONFIG_VERSION,
    CFG_DEBUG_LOGGING,
    CFG_DRAG_THRESHOLD,
    CFG_ENABLED,
    CFG_GREETING,
    CFG_KINETIC,
    CFG_MAX_ITEMS,
    CFG_TOUCH_SCROLL,
    DEFAULTS,
)

_cache: "Settings | None" = None


def _manager():
    from aqt import mw

    return mw.addonManager


def get_raw_config() -> dict[str, Any]:
    try:
        config = _manager().getConfig(ADDON_PACKAGE)
    except Exception:
        config = None
    if isinstance(config, dict) and config:
        return dict(config)
    return dict(config_io.read_meta_config() or DEFAULTS)


def save_config(config: dict[str, Any]) -> None:
    config_io.write_pretty_config_preserve_keys(ADDON_PACKAGE, config)
    # Our own config UI writes through here instead of Anki's config editor,
    # so configUpdatedAction never fires. Drop the cached snapshot ourselves.
    global _cache
    _cache = None


def ensure_defaults() -> dict[str, Any]:
    config = get_raw_config()
    missing = {key: value for key, value in DEFAULTS.items() if key not in config}
    if missing:
        config.update(missing)
        save_config(config)
    return config


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return default


def _as_int(value: Any, default: int, low: int = 0, high: int = 50) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_float(value: Any, default: float, low: float = 0.0, high: float = 50.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_str(value: Any, default: str) -> str:
    return value if isinstance(value, str) else default


@dataclass(frozen=True)
class Settings:
    enabled: bool
    touch_scroll: bool
    drag_threshold: float
    kinetic: bool
    greeting: str
    max_items: int
    debug_logging: bool
    auto_clear_logs: bool
    config_version: int


def get_settings() -> Settings:
    global _cache
    if _cache is None:
        config = ensure_defaults()
        _cache = Settings(
            enabled=_as_bool(config.get(CFG_ENABLED), DEFAULTS[CFG_ENABLED]),
            touch_scroll=_as_bool(
                config.get(CFG_TOUCH_SCROLL), DEFAULTS[CFG_TOUCH_SCROLL]
            ),
            drag_threshold=_as_float(
                config.get(CFG_DRAG_THRESHOLD), DEFAULTS[CFG_DRAG_THRESHOLD], 1.0, 50.0
            ),
            kinetic=_as_bool(config.get(CFG_KINETIC), DEFAULTS[CFG_KINETIC]),
            greeting=_as_str(config.get(CFG_GREETING), DEFAULTS[CFG_GREETING]),
            max_items=_as_int(config.get(CFG_MAX_ITEMS), DEFAULTS[CFG_MAX_ITEMS]),
            debug_logging=_as_bool(config.get(CFG_DEBUG_LOGGING), DEFAULTS[CFG_DEBUG_LOGGING]),
            auto_clear_logs=_as_bool(
                config.get(CFG_AUTO_CLEAR_LOGS), DEFAULTS[CFG_AUTO_CLEAR_LOGS]
            ),
            config_version=_as_int(
                config.get(CFG_CONFIG_VERSION), DEFAULTS[CFG_CONFIG_VERSION], 0, 999
            ),
        )
    return _cache


def refresh_settings() -> Settings:
    global _cache
    _cache = None
    return get_settings()
