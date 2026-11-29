"""Settings dialog: Logs / Support tabs and the post-update welcome."""

import os

from aqt.qt import QDialog, QPushButton, QTabWidget, QTimer, QVBoxLayout

from . import ADDON_PACKAGE
from .tab_logs import LogTabMixin
from .tab_support import SupportTabMixin

_active_dialog = None


def _current_version() -> str:
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "VERSION")
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    except Exception:
        return "0"


def _meta() -> dict:
    try:
        from aqt import mw

        return dict(mw.addonManager.addonMeta(ADDON_PACKAGE) or {})
    except Exception:
        return {}


class ConfigDialog(QDialog, LogTabMixin, SupportTabMixin):
    def __init__(self, initial_tab: str = "") -> None:
        super().__init__()
        self.setWindowTitle("QScroller Touch Scroll — Settings")
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_log_tab(), "Logs")
        self.tabs.addTab(self._create_support_tab(), "Support")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        if initial_tab:
            self._select_tab(initial_tab)

        close = QPushButton("Close")
        close.clicked.connect(self.save)
        buttons = QVBoxLayout()
        buttons.addWidget(close)

        layout = QVBoxLayout()
        layout.addWidget(self.tabs)
        layout.addLayout(buttons)
        self.setLayout(layout)

    def _select_tab(self, title: str) -> None:
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == title:
                self.tabs.setCurrentIndex(index)
                return

    def _on_tab_changed(self, index: int) -> None:
        if self.tabs.tabText(index) == "Logs":
            QTimer.singleShot(0, self.load_log)

    def save(self) -> None:
        self.accept()

    def closeEvent(self, event):
        # AnkiWebView registers global hooks on construction; without cleanup
        # those handlers outlive the dialog and log warnings.
        webview = getattr(self, "support_webview", None)
        if webview is not None:
            try:
                webview.cleanup()
            except Exception:
                pass
        super().closeEvent(event)


def _mark_version_seen() -> None:
    meta = _meta()
    mark_welcome_seen(meta)
    try:
        from aqt import mw

        mw.addonManager.writeAddonMeta(ADDON_PACKAGE, meta)
    except Exception:
        pass


def on_config_dialog(*args, **kwargs):
    global _active_dialog
    if _active_dialog is not None:
        try:
            _active_dialog.raise_()
            _active_dialog.activateWindow()
            return _active_dialog
        except Exception:
            _active_dialog = None
    initial_tab = kwargs.get("initial_tab", "")
    dialog = ConfigDialog(initial_tab=initial_tab)
    _active_dialog = dialog
    try:
        # Only record "seen" once the dialog really exists; otherwise a failed
        # open would suppress the welcome for this version forever.
        if kwargs.get("mark_seen", False):
            _mark_version_seen()
        if hasattr(dialog, "exec"):
            dialog.exec()
        else:
            dialog.exec_()
    finally:
        _active_dialog = None


def welcome_needed(meta: dict) -> bool:
    return (
        not bool(meta.get("supporter_opt_out", False))
        and str(meta.get("last_seen_version", "")) != _current_version()
    )


def mark_welcome_seen(meta: dict) -> None:
    meta["last_seen_version"] = _current_version()


def check_support_on_update() -> None:
    if not welcome_needed(_meta()):
        return
    QTimer.singleShot(
        1200,
        lambda: on_config_dialog(initial_tab="Support", mark_seen=True),
    )


def close_config_dialog() -> None:
    global _active_dialog
    if _active_dialog is not None:
        try:
            _active_dialog.close()
        except Exception:
            pass
        _active_dialog = None
