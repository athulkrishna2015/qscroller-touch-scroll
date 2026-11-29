"""Touch scrolling for Anki's Browser card/note list.

Qt's touch-to-mouse translation makes a finger drag select rows in Anki's
QTableView. This module handles touch events directly:

* single-finger drag pans the list
* a quick flick adds kinetic (inertial) scrolling
* a stationary tap still selects a single card
* two-finger gestures scroll without drag-selecting many rows
"""

from aqt import gui_hooks
from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QEasingCurve,
    QElapsedTimer,
    QEvent,
    QMouseEvent,
    QObject,
    QPointF,
    QPropertyAnimation,
    Qt,
)

from .config import get_settings
from .constants import CFG_DRAG_THRESHOLD, CFG_KINETIC, CFG_TOUCH_SCROLL
from .logger import logger

_MARK = "_qscroller_touch_scroll_enabled"


class _TouchScroller(QObject):
    def __init__(self, view, drag_threshold: float, kinetic: bool):
        super().__init__(view)
        self._view = view
        self._drag_threshold = float(drag_threshold)
        self._kinetic = kinetic
        self._touching = False
        self._moved = False
        self._multi = False
        self._last_y = None
        self._last_pos = None
        self._last_dy = 0.0
        self._anim = None
        self._cooldown = QElapsedTimer()
        self._cooldown.invalidate()

    def _scrollbar(self):
        return self._view.verticalScrollBar()

    def eventFilter(self, obj, event):
        etype = event.type()

        if etype in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd):
            points = event.points()
            y = None
            if points:
                self._last_pos = points[0].position()
                y = sum(p.position().y() for p in points) / len(points)
            if len(points) > 1:
                self._multi = True

            if etype == QEvent.Type.TouchBegin:
                if self._anim is not None:
                    self._anim.stop()
                self._touching = True
                self._moved = False
                self._last_y = y
                self._last_dy = 0.0

            elif etype == QEvent.Type.TouchUpdate and y is not None:
                if self._last_y is not None:
                    dy = y - self._last_y
                    self._last_y = y
                    if abs(dy) > 0.5:
                        self._last_dy = dy
                        if abs(dy) > self._drag_threshold:
                            self._moved = True
                        sb = self._scrollbar()
                        sb.setValue(sb.value() - int(dy))
                        self._cooldown.restart()

            elif etype == QEvent.Type.TouchEnd:
                self._touching = False
                if not self._moved and not self._multi and self._last_pos is not None:
                    viewport = self._view.viewport()
                    press = QMouseEvent(
                        QEvent.Type.MouseButtonPress,
                        QPointF(self._last_pos),
                        Qt.MouseButton.LeftButton,
                        Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.NoModifier,
                    )
                    release = QMouseEvent(
                        QEvent.Type.MouseButtonRelease,
                        QPointF(self._last_pos),
                        Qt.MouseButton.LeftButton,
                        Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier,
                    )
                    QApplication.postEvent(viewport, press)
                    QApplication.postEvent(viewport, release)
                if self._kinetic and self._moved and abs(self._last_dy) > self._drag_threshold:
                    sb = self._scrollbar()
                    target = max(
                        sb.minimum(),
                        min(sb.maximum(), sb.value() - int(self._last_dy * 8)),
                    )
                    self._anim = QPropertyAnimation(sb, b"value")
                    self._anim.setDuration(320)
                    self._anim.setEndValue(target)
                    self._anim.setEasingCurve(QEasingCurve.Type.OutQuad)
                    self._anim.start()
                self._cooldown.restart()
                return True

            # Consume touch events so Anki never sees them as mouse drags.
            return True

        if etype in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.MouseMove,
        ):
            recent = self._cooldown.isValid() and self._cooldown.elapsed() < 250
            if self._multi or self._touching or self._moved or (recent and self._moved):
                return True
            return False

        return False


def enable_browser_touch_scroll(browser) -> None:
    settings = get_settings()
    if not getattr(settings, CFG_TOUCH_SCROLL, True):
        return
    view = browser.form.tableView
    if getattr(view, _MARK, False):
        return

    view.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
    viewport = view.viewport()
    viewport.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    scroller = _TouchScroller(
        view,
        drag_threshold=getattr(settings, CFG_DRAG_THRESHOLD, 6.0),
        kinetic=bool(getattr(settings, CFG_KINETIC, True)),
    )
    view.installEventFilter(scroller)
    viewport.installEventFilter(scroller)
    setattr(view, _MARK, True)
    logger.info("Touch scrolling enabled on Browser table")


def init_hooks() -> None:
    try:
        gui_hooks.browser_will_show.append(enable_browser_touch_scroll)
    except Exception:
        logger.exception("Could not install browser touch-scroll hook")
