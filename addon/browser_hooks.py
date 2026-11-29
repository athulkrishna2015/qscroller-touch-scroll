"""Touch scrolling for Anki's Browser card/note list.

Qt's touch-to-mouse translation makes a finger drag select rows in Anki's
QTableView. This module handles touch events directly:

* single-finger drag pans the list
* a quick flick adds kinetic (inertial) scrolling
* a stationary tap still selects a single card
* two-finger gestures scroll without drag-selecting many rows
"""

from aqt import gui_hooks

try:
    from aqt.qt import sip
except Exception:  # pragma: no cover - stubbed in tests
    sip = None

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
        self._header = None
        self._drag_threshold = float(drag_threshold)
        self._kinetic = kinetic
        self._touching = False
        self._moved = False
        self._multi = False
        self._header_touch = False
        self._header_start_pos = None
        self._header_last_pos = None
        self._header_moved = False
        self._last_x = None
        self._last_y = None
        self._start_x = None
        self._start_y = None
        self._last_pos = None
        self._last_dx = 0.0
        self._last_dy = 0.0
        self._axis = None
        self._anim = None
        self._cooldown = QElapsedTimer()
        self._cooldown.invalidate()

    def _scrollbar(self, axis: str):
        if axis == "x":
            return self._view.horizontalScrollBar()
        return self._view.verticalScrollBar()

    def _reset_gesture(self):
        self._touching = False
        self._moved = False
        self._multi = False
        self._axis = None
        self._last_x = self._last_y = None
        self._start_x = self._start_y = None
        self._last_pos = None
        self._last_dx = self._last_dy = 0.0
        self._header_touch = False
        self._header_start_pos = self._header_last_pos = None
        self._header_moved = False
        self._cooldown.invalidate()

    @staticmethod
    def _post_click(widget, pos) -> None:
        press = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(pos),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(pos),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.postEvent(widget, press)
        QApplication.postEvent(widget, release)

    def eventFilter(self, obj, event):
        if sip is not None and hasattr(sip, "isdeleted"):
            try:
                if sip.isdeleted(self._view) or sip.isdeleted(obj):
                    return False
            except Exception:
                pass
        etype = event.type()

        if etype == QEvent.Type.TouchCancel:
            self._reset_gesture()
            return True

        # The column header is a separate widget above the viewport. A tap
        # there must reach QHeaderView as a click, not be swallowed by the
        # table scroller.
        if self._header is not None and obj is self._header and etype in (
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
        ):
            if etype == QEvent.Type.TouchBegin:
                self._header_touch = True
                self._header_moved = False
                points = event.points()
                self._header_start_pos = points[0].position() if points else None
                self._header_last_pos = self._header_start_pos
            elif etype == QEvent.Type.TouchUpdate:
                points = event.points()
                if self._header_start_pos is not None and points:
                    pos = points[0].position()
                    delta = pos - self._header_start_pos
                    if delta.manhattanLength() > self._drag_threshold:
                        self._header_moved = True
                    if self._header_moved and self._header_last_pos is not None:
                        dx = pos.x() - self._header_last_pos.x()
                        scrollbar = self._scrollbar("x")
                        if scrollbar.maximum() > scrollbar.minimum():
                            scrollbar.setValue(scrollbar.value() - int(dx))
                    self._header_last_pos = pos
            elif etype == QEvent.Type.TouchEnd:
                points = event.points()
                pos = points[0].position() if points else self._header_last_pos
                if self._header_touch and not self._header_moved and pos is not None:
                    self._post_click(obj, pos)
                self._header_touch = False
                self._header_start_pos = None
                self._header_last_pos = None
                self._header_moved = False
            return True

        if obj is not self._view.viewport():
            return False

        if etype in (
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
        ):
            points = event.points()
            x = y = None
            if points:
                self._last_pos = points[0].position()
                x = sum(p.position().x() for p in points) / len(points)
                y = sum(p.position().y() for p in points) / len(points)
            if len(points) > 1:
                self._multi = True

            if etype == QEvent.Type.TouchBegin:
                if self._anim is not None:
                    self._anim.stop()
                self._touching = True
                self._moved = False
                self._axis = None
                self._start_x = self._last_x = x
                self._start_y = self._last_y = y
                self._last_dx = self._last_dy = 0.0

            elif etype == QEvent.Type.TouchUpdate and x is not None and y is not None:
                if self._last_x is not None and self._last_y is not None:
                    dx = x - self._last_x
                    dy = y - self._last_y
                    self._last_x, self._last_y = x, y
                    if abs(dx) > 0.5 or abs(dy) > 0.5:
                        self._last_dx, self._last_dy = dx, dy
                        if self._axis is None and self._start_x is not None:
                            total_x = abs(x - self._start_x)
                            total_y = abs(y - self._start_y)
                            if max(total_x, total_y) > self._drag_threshold:
                                self._axis = "x" if total_x >= total_y else "y"
                                self._moved = True
                        if self._axis == "x":
                            sb = self._scrollbar("x")
                            if sb.maximum() > sb.minimum():
                                sb.setValue(sb.value() - int(dx))
                        elif self._axis == "y":
                            sb = self._scrollbar("y")
                            if sb.maximum() > sb.minimum():
                                sb.setValue(sb.value() - int(dy))
                        self._cooldown.restart()

            elif etype == QEvent.Type.TouchEnd:
                self._touching = False
                if not self._moved and not self._multi and self._last_pos is not None:
                    self._post_click(self._view.viewport(), self._last_pos)
                delta = self._last_dx if self._axis == "x" else self._last_dy
                if self._kinetic and self._moved and abs(delta) > self._drag_threshold:
                    sb = self._scrollbar(self._axis or "y")
                    target = max(
                        sb.minimum(),
                        min(sb.maximum(), sb.value() - int(delta * 8)),
                    )
                    self._anim = QPropertyAnimation(sb, b"value")
                    self._anim.setDuration(320)
                    self._anim.setEndValue(target)
                    self._anim.setEasingCurve(QEasingCurve.Type.OutQuad)
                    self._anim.start()
                # The gesture is finished. Without this reset, mouse clicks
                # would be suppressed forever after the first swipe.
                self._cooldown.invalidate()
                self._moved = False
                self._multi = False
                self._axis = None
                self._last_x = self._last_y = None
                self._start_x = self._start_y = None
                self._last_dx = self._last_dy = 0.0
                self._last_pos = None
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
    if not settings.enabled or not settings.touch_scroll:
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
    header = view.horizontalHeader()
    scroller._header = header
    header.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
    view.installEventFilter(scroller)
    viewport.installEventFilter(scroller)
    header.installEventFilter(scroller)
    setattr(view, _MARK, True)
    logger.info("Touch scrolling enabled on Browser table")


def init_hooks() -> None:
    try:
        gui_hooks.browser_will_show.append(enable_browser_touch_scroll)
    except Exception:
        logger.exception("Could not install browser touch-scroll hook")
