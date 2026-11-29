"""Logs tab: streams the on-disk log file, filters it and renders safely.

Heavy work runs off the GUI thread through ``mw.taskman`` and is capped at
``LOG_RENDER_CAP`` matching lines so multi-megabyte logs stay responsive.
"""

import os
import re
from collections import deque

from aqt.qt import (
    QApplication,
    QCheckBox,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
)

from ..config import get_raw_config, save_config
from ..constants import CFG_AUTO_CLEAR_LOGS, CFG_DEBUG_LOGGING
from ..logger import _log_path, clear_log_file, info, tooltip
from .widgets import NoWheelComboBox

LOG_RENDER_CAP = 4000
LEVEL_ORDER = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
HEADER_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} - "
    r"(DEBUG|INFO|WARNING|ERROR|CRITICAL) - "
)


def _linkify(line: str) -> str:
    escaped = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(
        r'(https?://[^\s<>"]+)',
        r'<a href="\1" style="color:#0d6efd;">\1</a>',
        escaped,
    )


def _line_to_html(line: str) -> str:
    escaped = _linkify(line.rstrip("\r\n"))
    color = None
    if " - DEBUG - " in escaped:
        color = "#8a8a8a"
    elif " - WARNING - " in escaped:
        color = "#fd7e14"
    elif " - ERROR - " in escaped or " - CRITICAL - " in escaped:
        color = "#d9534f"
    if color:
        return f"<span style='color:{color};'>{escaped}</span>"
    return escaped


def _matches(record: str, level: str, search: str, record_level: str) -> bool:
    if level != "ALL":
        header = HEADER_RE.match(record.split("\n", 1)[0])
        actual = record_level or (header.group(1) if header else "INFO")
        if LEVEL_ORDER.get(actual, 20) < LEVEL_ORDER.get(level, 20):
            return False
    return not search or search in record.lower()


def process_log_file(path: str, level: str, search: str) -> dict:
    """Stream the file, group multi-line records, filter, and cap the render."""
    needle = (search or "").strip().lower()
    total = matched = 0
    # "ALL" bypasses level filtering inside _matches(); do not silently turn
    # it into INFO, which hid every DEBUG record.
    level_filter = level
    kept = deque(maxlen=LOG_RENDER_CAP)

    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        current_level = ""
        current_lines = []

        def flush():
            nonlocal matched
            if not current_lines:
                return
            record = "\n".join(current_lines)
            if _matches(record, level_filter, needle, current_level):
                matched += 1
                kept.append(record + "\n")

        for line in handle:
            total += 1
            stripped = line.rstrip("\r\n")
            header = HEADER_RE.match(stripped)
            if header:
                flush()
                current_level = header.group(1)
                current_lines = [stripped]
            else:
                current_lines.append(stripped)
        flush()

    truncated = matched > len(kept)
    if not kept:
        html = "<i>No entries matching the selected filters.</i>"
        plain = "No entries matching the selected filters."
    else:
        rows = [_line_to_html(line) for line in kept]
        if truncated:
            rows.insert(
                0,
                f"<span style='color:#6c757d;'>{matched - len(kept):,} older matching "
                f"lines hidden (render cap {LOG_RENDER_CAP:,}). Narrow with filters.</span>",
            )
        html = "<pre style='margin:0; font-family:monospace; white-space:pre;'>" + "<br/>".join(rows) + "</pre>"
        plain = "".join(kept)
    return {"total": total, "matched": matched, "truncated": truncated, "html": html, "plain": plain}


class LogTabMixin:
    def _current_log_path(self) -> str:
        return _log_path()

    def _create_log_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Level:"))
        self.log_level_cb = NoWheelComboBox()
        self.log_level_cb.addItems(["ALL", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        self.log_level_cb.setCurrentText("INFO")
        self.log_level_cb.currentIndexChanged.connect(self.load_log)
        filters.addWidget(self.log_level_cb)

        filters.addWidget(QLabel(" Search:"))
        self.log_search_edit = QLineEdit()
        self.log_search_edit.setPlaceholderText("Filter text...")
        self.log_search_edit.setClearButtonEnabled(True)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self.load_log)
        self.log_search_edit.textChanged.connect(lambda: self._search_timer.start(300))
        filters.addWidget(self.log_search_edit)

        self.match_count_label = QLabel("")
        filters.addWidget(self.match_count_label)
        filters.addStretch(1)

        config = get_raw_config()
        self.debug_cb = QCheckBox("Debug logging")
        self.debug_cb.setChecked(bool(config.get(CFG_DEBUG_LOGGING, False)))
        self.debug_cb.toggled.connect(self._on_debug_toggled)
        filters.addWidget(self.debug_cb)
        self.auto_clear_cb = QCheckBox("Clear on startup")
        self.auto_clear_cb.setChecked(bool(config.get(CFG_AUTO_CLEAR_LOGS, True)))
        self.auto_clear_cb.toggled.connect(self._on_auto_clear_toggled)
        filters.addWidget(self.auto_clear_cb)
        layout.addLayout(filters)

        path_row = QHBoxLayout()
        self.log_path_edit = QLineEdit()
        self.log_path_edit.setReadOnly(True)
        path_row.addWidget(self.log_path_edit, 1)
        for label, handler in (
            ("Copy Path", self.copy_log_path),
            ("Open Folder", self.open_log_folder),
            ("Refresh", self.load_log),
            ("Copy", self._copy_log),
            ("Clear Log", self.clear_log),
        ):
            button = QPushButton(label)
            button.clicked.connect(handler)
            path_row.addWidget(button)
        layout.addLayout(path_row)

        self.log_view = QTextBrowser()
        self.log_view.setReadOnly(True)
        self.log_view.setOpenExternalLinks(True)
        try:
            no_wrap = getattr(QTextBrowser.LineWrapMode, "NoWrap", None)
        except AttributeError:
            no_wrap = getattr(QTextBrowser, "NoWrap", None)
        if no_wrap is not None:
            self.log_view.setLineWrapMode(no_wrap)
        try:
            self.log_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        except Exception:
            self.log_view.setFont(QFont("monospace"))
        layout.addWidget(self.log_view)

        self.log_timer = QTimer(self)
        self.log_timer.timeout.connect(self.load_log)
        self.log_timer.start(1000)
        self._log_fingerprint = None
        return tab

    def _on_debug_toggled(self, checked):
        config = get_raw_config()
        config[CFG_DEBUG_LOGGING] = bool(checked)
        save_config(config)
        from ..logger import logger
        import logging
        logger.setLevel(logging.DEBUG if checked else logging.INFO)

    def _on_auto_clear_toggled(self, checked):
        config = get_raw_config()
        config[CFG_AUTO_CLEAR_LOGS] = bool(checked)
        save_config(config)

    def _copy_log(self):
        QApplication.clipboard().setText(self.log_view.toPlainText())
        tooltip("Log copied to clipboard")

    def copy_log_path(self):
        path = os.path.abspath(self._current_log_path())
        QApplication.clipboard().setText(path)
        tooltip("Log path copied to clipboard")

    def open_log_folder(self):
        folder = os.path.dirname(os.path.abspath(self._current_log_path()))
        if os.path.isdir(folder):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        else:
            info("Log folder does not exist yet.")

    def clear_log(self):
        clear_log_file()
        self._log_fingerprint = None
        self.load_log()

    def load_log(self):
        path = self._current_log_path()
        self.log_path_edit.setText(os.path.abspath(path))
        if not os.path.exists(path):
            self.log_view.setPlainText("No log file yet. Entries appear here after using the add-on.")
            return
        level = self.log_level_cb.currentText()
        search = self.log_search_edit.text().strip()
        try:
            stamp = os.stat(path)
            fingerprint = (stamp.st_mtime_ns, stamp.st_size, level, search.lower())
        except OSError:
            fingerprint = None
        if fingerprint is not None and fingerprint == self._log_fingerprint:
            return
        self._log_gen = getattr(self, "_log_gen", 0) + 1
        generation = self._log_gen

        def worker():
            return process_log_file(path, level, search)

        # Record the in-flight fingerprint now. A slow read must not be
        # dispatched again by the 1 s poll timer.
        self._log_fingerprint = fingerprint

        def apply(result):
            if generation != getattr(self, "_log_gen", 0):
                return
            try:
                result = result.result() if hasattr(result, "result") else result
                self.match_count_label.setText(
                    f"{result['matched']:,} / {result['total']:,} lines match"
                    + (" (capped)" if result["truncated"] else "")
                )
                if not self.log_view.textCursor().hasSelection():
                    self.log_view.setHtml(result["html"])
                else:
                    # Keep the selection, but retry once it is cleared instead
                    # of staying stale until the file changes again.
                    self._log_fingerprint = None
            except RuntimeError:
                # Dialog was closed while the worker was running.
                return
            except Exception as exc:
                try:
                    self.log_view.setPlainText(f"Error reading log: {exc}")
                except RuntimeError:
                    pass

        try:
            from aqt import mw

            mw.taskman.run_in_background(worker, on_done=apply)
        except Exception:
            apply(worker())
