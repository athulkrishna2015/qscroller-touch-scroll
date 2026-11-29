"""Rotating file logger with a profile-scoped, canonical log path.

The file handler is attached when the profile opens (``rebind_file_logging``),
not at import time: the profile data directory is not known earlier. This
keeps the file, the Logs tab and "Clear Log" on the same file.
"""

import logging
import os
import threading
from logging.handlers import RotatingFileHandler

from .constants import ADDON_NAME, ADDON_PACKAGE

log_context = threading.local()
LOG_FILENAME = f"{ADDON_PACKAGE}.log"


class ContextFilter(logging.Filter):
    def filter(self, record):
        source = getattr(log_context, "source", None)
        if source and not getattr(record, "_qscroller_source", None):
            record._qscroller_source = True
            record.msg = f"[{source.upper()}] {record.msg}"
        return True


def _log_path() -> str:
    try:
        from .config_io import resolve_data_file

        return resolve_data_file(LOG_FILENAME)
    except Exception:
        return os.path.join(os.path.dirname(__file__), LOG_FILENAME)


def _build_file_handler(log_file: str) -> RotatingFileHandler:
    handler = RotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
    return handler


def _detect_initial_level() -> int:
    try:
        from aqt import mw

        if mw is not None and getattr(mw, "addonManager", None) is not None:
            config = mw.addonManager.getConfig(ADDON_PACKAGE) or {}
            if config.get("debug_logging", False):
                return logging.DEBUG
    except Exception:
        pass
    return logging.INFO


def _add_context_filter(log: logging.Logger) -> None:
    if not any(isinstance(f, ContextFilter) for f in log.filters):
        log.addFilter(ContextFilter())


def get_logger() -> logging.Logger:
    log = logging.getLogger(ADDON_NAME)
    if not log.handlers:
        log.setLevel(_detect_initial_level())
        import sys

        testing = (
            any("unittest" in m or "pytest" in m for m in sys.modules)
            or (sys.argv and any(t in sys.argv[0] for t in ("tests", "unittest", "pytest")))
        )
        if testing:
            log.addHandler(logging.NullHandler())
            _add_context_filter(log)
            return log
        _add_context_filter(log)
    return log


def rebind_file_logging() -> str:
    """(Re)attach the file handler at the current profile-scoped path."""
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            try:
                handler.close()
            except Exception:
                pass
            logger.removeHandler(handler)
    _add_context_filter(logger)
    log_file = _log_path()
    # Let failures reach the caller so __init__.py can report them instead of
    # silently leaving the add-on with no working log file.
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    handler = _build_file_handler(log_file)
    logger.addHandler(handler)
    if os.path.exists(log_file) and os.path.getsize(log_file) > 0:
        handler.doRollover()
    return log_file


def clear_log_file() -> None:
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            try:
                handler.close()
            except Exception:
                pass
            logger.removeHandler(handler)
    base = _log_path()
    try:
        if os.path.exists(base):
            os.remove(base)
    except OSError:
        pass
    logger.addHandler(_build_file_handler(base))
    logger.info("New session started. Log cleared.")


logger = get_logger()


def info(message, parent=None) -> None:
    from aqt.utils import showInfo

    logger.info("Notification: %s", message)
    showInfo(message, parent=parent)


def tooltip(message, period=3000) -> None:
    from aqt.utils import tooltip as aqt_tooltip

    logger.info("Notification: %s", message)
    aqt_tooltip(message, period=period)
