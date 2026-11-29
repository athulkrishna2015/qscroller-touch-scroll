"""QScroller Touch Scroll entry point.

Startup mirrors the AI-Hints pattern: bind the profile-scoped log file when
the profile opens, rotate meta.json backups, apply the configured log level,
then wire hooks and the config UI. Import-safe outside Anki (``mw`` may be
None), so tests can import submodules without a running Anki.
"""

ADDON_PACKAGE = __name__.split(".")[0]

try:
    from aqt import mw
except Exception:
    mw = None

if mw is not None and getattr(mw, "addonManager", None) is not None:
    import logging
    import os
    import shutil

    from aqt import gui_hooks
    from aqt.qt import QTimer

    from .browser_hooks import init_hooks
    from .config_ui import init_config_ui

    def on_profile_loaded():
        from .config_io import _meta_path, _rotate_meta_backups
        from .logger import clear_log_file, logger, rebind_file_logging

        try:
            rebind_file_logging()
        except Exception as exc:
            logger.error("Could not bind log file: %s", exc)

        try:
            meta_path = _meta_path()
            if os.path.exists(meta_path):
                _rotate_meta_backups()
                shutil.copyfile(meta_path, meta_path + ".bak")
        except Exception as exc:
            logger.error("Could not back up meta.json: %s", exc)

        config = mw.addonManager.getConfig(ADDON_PACKAGE) or {}
        if config.get("auto_clear_logs", True):
            clear_log_file()
        logger.setLevel(logging.DEBUG if config.get("debug_logging", False) else logging.INFO)

        def delayed_startup():
            if getattr(mw, "col", None) is None:
                return
            logger.info("Startup complete")

        QTimer.singleShot(2000, delayed_startup)

    def on_profile_will_close():
        from .config_ui.main_dialog import close_config_dialog

        close_config_dialog()

    gui_hooks.profile_did_open.append(on_profile_loaded)
    gui_hooks.profile_will_close.append(on_profile_will_close)
    init_hooks()
    init_config_ui()
