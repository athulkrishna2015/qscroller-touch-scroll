# -*- coding: utf-8 -*-
"""Support tab: addon information, links and update-welcome opt-out."""

import os

from aqt import mw
from aqt.qt import (
    QCheckBox,
    QLabel,
    QScrollArea,
    Qt,
    QVBoxLayout,
    QWidget,
)
from . import ADDON_PACKAGE


def _version() -> str:
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "VERSION")
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    except Exception:
        return "unknown"


class SupportTabMixin:
    def _create_support_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        title = QLabel("<h2>QScroller Touch Scroll</h2>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        version = QLabel(f"<b>Version:</b> {_version()}")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)

        info = QLabel(
            "<p>Touch scrolling for Anki's Browser card list, designed for "
            "tablets used as a second display (for example via UScreen).</p>"
            "<ul>"
            "<li>Single-finger drag pans the list</li>"
            "<li>Quick flick adds kinetic scrolling</li>"
            "<li>Tap selects one card</li>"
            "<li>Two-finger swipe scrolls without multi-selecting rows</li>"
            "</ul>"
            "<p>Configure behaviour by editing the add-on's <code>config.json</code> "
            "(keys: <code>touch_scroll</code>, <code>drag_threshold</code>, "
            "<code>kinetic</code>), or via Anki's Config editor.</p>"
            '<p>Built with the <a href="https://github.com/athulkrishna2015/anki-addon-template">'
            "Anki add-on template</a>.</p>"
        )
        info.setWordWrap(True)
        info.setOpenExternalLinks(True)
        info.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(info)

        self.supporter_check = QCheckBox(
            "Do not open this tab automatically after future updates"
        )
        self.supporter_check.setToolTip(
            "Suppresses the one-time welcome shown after an add-on update."
        )
        self.supporter_check.toggled.connect(self.on_supporter_check_toggled)
        layout.addWidget(self.supporter_check, 0, Qt.AlignmentFlag.AlignCenter)

        layout.addStretch(1)
        self.support_tab = tab
        self.load_supporter_state()
        return tab

    def load_supporter_state(self):
        meta = mw.addonManager.addonMeta(ADDON_PACKAGE)
        self.supporter_check.blockSignals(True)
        self.supporter_check.setChecked(meta.get("supporter_opt_out", False))
        self.supporter_check.blockSignals(False)

    def on_supporter_check_toggled(self, checked):
        meta = mw.addonManager.addonMeta(ADDON_PACKAGE)
        meta["supporter_opt_out"] = checked
        mw.addonManager.writeAddonMeta(ADDON_PACKAGE, meta)
