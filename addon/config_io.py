"""Safe config and state-file I/O.

Mutable state lives in the active Anki profile so it survives add-on updates.
meta.json backups are rotated on startup, and config writes always go through
Anki's ``addonManager.writeConfig`` with a preserve-merge so a stale snapshot
can never drop on-disk keys.
"""

import json
import os
import shutil
import tempfile
import threading

from .constants import ADDON_NAME, ADDON_PACKAGE

try:
    from .logger import logger
except Exception:
    import logging

    logger = logging.getLogger(ADDON_NAME)

_ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
# RLock because write_pretty_config_preserve_keys holds the lock while
# calling read_meta_config().
_write_lock = threading.RLock()


def _meta_path() -> str:
    return os.path.join(_ADDON_DIR, "meta.json")


def _rotate_meta_backups() -> None:
    base = _meta_path()
    bak, bak1, bak2 = base + ".bak", base + ".bak.1", base + ".bak.2"
    try:
        if os.path.exists(bak2):
            os.remove(bak2)
        if os.path.exists(bak1):
            shutil.move(bak1, bak2)
        if os.path.exists(bak):
            shutil.move(bak, bak1)
    except Exception as exc:
        logger.error("Could not rotate meta backups: %s", exc)


def addon_data_dir() -> str:
    override = os.environ.get(f"{ADDON_PACKAGE.upper()}_DATA_DIR")
    if override:
        path = os.path.join(override, f"{ADDON_PACKAGE}_bin")
        os.makedirs(path, exist_ok=True)
        return path
    try:
        from aqt import mw

        if mw is not None and getattr(mw, "pm", None) is not None:
            profile_dir = mw.pm.profileFolder()
            if profile_dir:
                path = os.path.join(profile_dir, f"{ADDON_PACKAGE}_bin")
                os.makedirs(path, exist_ok=True)
                return path
    except Exception:
        pass
    return _ADDON_DIR


def resolve_data_file(filename: str) -> str:
    """Profile-scoped path for a mutable file, migrating a legacy copy once."""
    data_dir = addon_data_dir()
    new_path = os.path.join(data_dir, filename)
    old_path = os.path.join(_ADDON_DIR, filename)
    if old_path != new_path and os.path.exists(old_path) and not os.path.exists(new_path):
        try:
            shutil.move(old_path, new_path)
            logger.info("Migrated %s to %s", filename, data_dir)
        except Exception as exc:
            logger.error("Could not migrate %s: %s", filename, exc)
            # Never fall back to the addon folder: Anki wipes it on update.
    return new_path


def read_meta_config() -> dict | None:
    """Read config straight from meta.json (bypasses package-name lookup).

    Anki rewrites meta.json non-atomically, so a read can land mid-write. Retry
    a parse failure once instead of treating a torn read as missing config.
    """
    with _write_lock:
        for attempt in range(2):
            try:
                with open(_meta_path(), encoding="utf-8") as handle:
                    meta = json.load(handle)
                config = meta.get("config") if isinstance(meta, dict) else None
                return config if isinstance(config, dict) else None
            except (OSError, ValueError) as exc:
                if attempt:
                    logger.error("Could not read %s: %s", _meta_path(), exc)
                    return None
    return None


def atomic_write_json(path: str, data) -> None:
    folder = os.path.dirname(path) or "."
    descriptor, temporary = tempfile.mkstemp(dir=folder, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_json_file(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default


def _canonical(value) -> str:
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    except Exception:
        return ""


def write_pretty_config(addon_package: str, config: dict) -> None:
    from aqt import mw

    try:
        mw.addonManager.writeConfig(addon_package, dict(config or {}))
    except Exception as exc:
        logger.error("writeConfig failed: %s", exc)


def write_pretty_config_preserve_keys(addon_package: str, config: dict) -> bool:
    """Merge ``config`` onto the on-disk config; never drop existing keys."""
    with _write_lock:
        on_disk = read_meta_config() or {}
        incoming = dict(config or {})
        merged = dict(on_disk)
        merged.update(incoming)
        if _canonical(merged) == _canonical(on_disk):
            logger.debug("Config write skipped (no change).")
            return True
        try:
            from aqt import mw

            mw.addonManager.writeConfig(addon_package, merged)
            logger.info("meta.json written (changed=%s)", sorted(set(merged) - set(on_disk))[:8])
            return True
        except Exception as exc:
            logger.error("Preserve-merge config write failed: %s", exc)
            return False
