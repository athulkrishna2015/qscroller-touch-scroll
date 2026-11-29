from aqt.qt import QComboBox


class NoWheelComboBox(QComboBox):
    """Combo box that ignores the wheel while its popup is closed."""

    def wheelEvent(self, event):
        event.ignore()
