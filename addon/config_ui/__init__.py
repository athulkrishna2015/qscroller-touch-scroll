ADDON_PACKAGE = __name__.split(".")[0]


def init_config_ui():
    from aqt import gui_hooks, mw

    from .main_dialog import check_support_on_update, close_config_dialog

    gui_hooks.profile_did_open.append(check_support_on_update)
    gui_hooks.profile_will_close.append(close_config_dialog)
    mw.addonManager.setConfigAction(ADDON_PACKAGE, on_config_dialog)


def on_config_dialog(*args, **kwargs):
    from .main_dialog import on_config_dialog as actual

    return actual(*args, **kwargs)


__all__ = ["ADDON_PACKAGE", "init_config_ui", "on_config_dialog"]
