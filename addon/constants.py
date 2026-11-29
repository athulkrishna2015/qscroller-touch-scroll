"""Single source of truth for names, config keys and defaults."""

ADDON_NAME = "QScroller Touch Scroll"


def _detect_package() -> str:
    """Return the folder name Anki uses for this add-on.

    Anki imports add-ons by their install-folder name. AnkiWeb installs use
    the numeric add-on ID, so a literal package name makes config/meta writes
    target a folder that does not exist. The test harness loads submodules as
    ``addon.<name>``, so fall back to the manifest package there.
    """
    name = globals().get("__name__", "").split(".", maxsplit=1)[0]
    if name in ("", "addon", "constants"):
        return "qscroller_touch_scroll"
    return name


ADDON_PACKAGE = _detect_package()

CFG_ENABLED = "enabled"
CFG_TOUCH_SCROLL = "touch_scroll"
CFG_DRAG_THRESHOLD = "drag_threshold"
CFG_KINETIC = "kinetic"
CFG_GREETING = "greeting"
CFG_MAX_ITEMS = "max_items"
CFG_DEBUG_LOGGING = "debug_logging"
CFG_AUTO_CLEAR_LOGS = "auto_clear_logs"
CFG_CONFIG_VERSION = "config_version"

DEFAULTS = {
    CFG_ENABLED: True,
    CFG_TOUCH_SCROLL: True,
    CFG_DRAG_THRESHOLD: 6.0,
    CFG_KINETIC: True,
    CFG_GREETING: "Hello from QScroller Touch Scroll",
    CFG_MAX_ITEMS: 5,
    CFG_DEBUG_LOGGING: False,
    CFG_AUTO_CLEAR_LOGS: True,
    CFG_CONFIG_VERSION: 1,
}
