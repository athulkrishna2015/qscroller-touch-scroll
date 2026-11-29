"""Reviewer integration. Replace the demo callbacks with your own logic."""

from aqt import gui_hooks, mw
from anki.hooks import addHook

from .config import get_settings, refresh_settings
from .logger import logger


def on_show_question() -> None:
    settings = get_settings()
    if not settings.enabled:
        return
    logger.debug("showQuestion: %s (max_items=%s)", settings.greeting, settings.max_items)


def on_profile_loaded_log() -> None:
    logger.info("Profile loaded")


def on_config_updated() -> None:
    refresh_settings()


def init_hooks() -> None:
    gui_hooks.profile_did_open.append(on_profile_loaded_log)
    addHook("showQuestion", on_show_question)
    try:
        mw.addonManager.setConfigUpdatedAction(__name__, on_config_updated)
    except Exception:
        logger.exception("Could not register config-update callback")
