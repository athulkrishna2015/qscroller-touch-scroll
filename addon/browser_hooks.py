"""Touch scrolling for Anki's Browser card/note list.

Qt's touch-to-mouse translation makes a finger drag select rows in Anki's
QTableView. This module handles touch events directly:

* single-finger drag pans the list
* a quick flick adds kinetic (inertial) scrolling
* a stationary tap still selects a single card
* two-finger gestures scroll without drag-selecting many rows
* tapping a column header still sorts, and swiping it pans horizontally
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
    QTimer,
    Qt,
)

from .config import get_settings
from .constants import ADDON_PACKAGE, CFG_DRAG_THRESHOLD, CFG_KINETIC, CFG_TOUCH_SCROLL
from .logger import logger

_MARK = "_qscroller_touch_scroll_enabled"

# A flick has to exceed this speed (pixels per millisecond) to start kinetic
# scrolling. Unlike a distance threshold, this is independent of touch-panel
# polling rate.
_FLING_VELOCITY = 0.25  # px/ms (~250 px/s)
_FLING_DURATION_MS = 320
_FLING_MAX_PX = 400
# If a TouchEnd/Cancel is lost (finger leaves the panel, compositor steals the
# gesture), do not let the filter swallow mouse events forever.
_GESTURE_WATCHDOG_MS = 1000


class _TouchScroller(QObject):
    def __init__(self, view, drag_threshold: float, kinetic: bool):
        super().__init__(view)
        self._view = view
        self._header = None
        self._enabled = True
        self._drag_threshold = float(drag_threshold)
        self._kinetic = bool(kinetic)
        self._touching = False
        self._moved = False
        self._multi = False
        self._points_key = None
        self._header_touch = False
        self._header_start_pos = None
        self._header_last_pos = None
        self._header_moved = False
        self._header_accum_x = 0.0
        self._last_x = None
        self._last_y = None
        self._start_x = None
        self._start_y = None
        self._last_pos = None
        self._accum_x = 0.0
        self._accum_y = 0.0
        self._velocity_x = 0.0
        self._velocity_y = 0.0
        self._axis = None
        self._anim = None
        self._touch_clock = QElapsedTimer()
        self._prev_ms = 0
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._on_watchdog)

    # -- helpers ---------------------------------------------------------
    def _scrollbar(self, axis: str):
        if axis == "x":
            return self._view.horizontalScrollBar()
        return self._view.verticalScrollBar()

    def _can_scroll(self, axis: str) -> bool:
        try:
            scrollbar = self._scrollbar(axis)
            return scrollbar.maximum() > scrollbar.minimum()
        except Exception:
            return False

    def _stop_anim(self) -> None:
        if self._anim is not None:
            try:
                self._anim.stop()
                self._anim.deleteLater()
            except Exception:
                pass
            self._anim = None

    def _reset_gesture(self) -> None:
        self._touching = False
        self._moved = False
        self._multi = False
        self._points_key = None
        self._axis = None
        self._last_x = self._last_y = None
        self._start_x = self._start_y = None
        self._last_pos = None
        self._accum_x = self._accum_y = 0.0
        self._velocity_x = self._velocity_y = 0.0
        self._header_touch = False
        self._header_start_pos = self._header_last_pos = None
        self._header_moved = False
        self._header_accum_x = 0.0
        self._prev_ms = 0
        self._watchdog.stop()

    def _on_watchdog(self) -> None:
        if self._touching:
            self._reset_gesture()

    def apply_settings(self, settings) -> None:
        """Update live scrollers when config changes without restarting Anki."""
        self._drag_threshold = float(
            getattr(settings, CFG_DRAG_THRESHOLD, self._drag_threshold)
        )
        self._kinetic = bool(getattr(settings, CFG_KINETIC, self._kinetic))
        self._enabled = bool(
            getattr(settings, "enabled", True)
            and getattr(settings, CFG_TOUCH_SCROLL, True)
        )
        if not self._enabled:
            self._stop_anim()
            self._reset_gesture()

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

    @staticmethod
    def _centroid(points):
        if not points:
            return None
        x = sum(p.position().x() for p in points) / len(points)
        y = sum(p.position().y() for p in points) / len(points)
        return x, y

    @staticmethod
    def _points_key_for(points):
        # Qt sends TouchUpdate (not TouchEnd) when one of several fingers is
        # lifted. A changed contact set must re-baseline the centroid instead
        # of being treated as a large movement.
        try:
            return tuple(sorted(int(p.id()) for p in points))
        except Exception:
            return len(points)

    def eventFilter(self, obj, event):
        if not self._enabled:
            return False
        if sip is not None and hasattr(sip, "isdeleted"):
            try:
                if sip.isdeleted(self._view) or sip.isdeleted(obj):
                    return False
            except Exception:
                pass
        etype = event.type()

        if etype == QEvent.Type.TouchCancel:
            self._stop_anim()
            self._reset_gesture()
            return True

        # The column header is a separate widget above the viewport. A tap
        # there must reach QHeaderView as a click; a drag pans horizontally.
        if self._header is not None and obj is self._header and etype in (
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
        ):
            points = event.points()
            if etype == QEvent.Type.TouchBegin:
                self._stop_anim()
                self._header_touch = True
                self._header_moved = False
                self._header_accum_x = 0.0
                pos = points[0].position() if points else None
                self._header_start_pos = self._header_last_pos = pos
            elif etype == QEvent.Type.TouchUpdate:
                pos = points[0].position() if points else None
                if pos is not None and self._header_start_pos is not None:
                    delta = pos - self._header_start_pos
                    if delta.manhattanLength() > self._drag_threshold:
                        self._header_moved = True
                    if self._header_moved and self._header_last_pos is not None:
                        self._header_accum_x += pos.x() - self._header_last_pos.x()
                        steps = int(self._header_accum_x)
                        if steps:
                            self._header_accum_x -= steps
                            scrollbar = self._scrollbar("x")
                            if scrollbar.maximum() > scrollbar.minimum():
                                scrollbar.setValue(scrollbar.value() - steps)
                    self._header_last_pos = pos
            elif etype == QEvent.Type.TouchEnd:
                pos = points[0].position() if points else self._header_last_pos
                if self._header_touch and not self._header_moved and pos is not None:
                    self._post_click(obj, pos)
                self._header_touch = False
                self._header_start_pos = self._header_last_pos = None
                self._header_moved = False
                self._header_accum_x = 0.0
            return True

        if obj is not self._view.viewport():
            return False

        if etype in (
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
        ):
            points = event.points()
            self._watchdog.start(_GESTURE_WATCHDOG_MS)
            center = self._centroid(points)
            key = self._points_key_for(points)
            if points:
                self._last_pos = points[0].position()
            self._multi = len(points) > 1

            if etype == QEvent.Type.TouchBegin:
                self._stop_anim()
                self._touching = True
                self._moved = False
                self._axis = None
                self._points_key = key
                self._start_x = self._last_x = center[0] if center else None
                self._start_y = self._last_y = center[1] if center else None
                self._accum_x = self._accum_y = 0.0
                self._velocity_x = self._velocity_y = 0.0
                self._touch_clock.restart()
                self._prev_ms = 0
                return True

            if etype == QEvent.Type.TouchUpdate:
                if center is None or self._last_x is None or self._last_y is None:
                    return True
                dx = center[0] - self._last_x
                dy = center[1] - self._last_y
                self._last_x, self._last_y = center
                if key != self._points_key:
                    # A finger joined or left: re-baseline, do not fling on
                    # the artificial centroid jump.
                    self._points_key = key
                    return True
                try:
                    now = int(self._touch_clock.elapsed())
                    dt = now - self._prev_ms
                except (TypeError, ValueError):
                    now, dt = None, 0
                if now is not None:
                    self._prev_ms = now

                if self._axis is None and self._start_x is not None:
                    total_x = abs(center[0] - self._start_x)
                    total_y = abs(center[1] - self._start_y)
                    if max(total_x, total_y) > self._drag_threshold:
                        axis = "x" if total_x >= total_y else "y"
                        if not self._can_scroll(axis):
                            other = "y" if axis == "x" else "x"
                            if self._can_scroll(other):
                                axis = other
                        self._axis = axis
                        self._moved = True

                if dt > 0:
                    vx, vy = dx / dt, dy / dt
                    # Smooth over recent frames so one jittery sample cannot
                    # launch an oversized fling.
                    self._velocity_x = 0.6 * self._velocity_x + 0.4 * vx
                    self._velocity_y = 0.6 * self._velocity_y + 0.4 * vy

                # Ignore movement before axis lock (tap-vs-drag deadzone), but
                # once dragging starts, carry the fractional remainder so slow
                # sub-pixel swipes still scroll smoothly.
                if self._axis == "x" and self._moved:
                    self._accum_x += dx
                    steps = int(self._accum_x)
                    if steps:
                        self._accum_x -= steps
                        scrollbar = self._scrollbar("x")
                        if scrollbar.maximum() > scrollbar.minimum():
                            scrollbar.setValue(scrollbar.value() - steps)
                elif self._axis == "y" and self._moved:
                    self._accum_y += dy
                    steps = int(self._accum_y)
                    if steps:
                        self._accum_y -= steps
                        scrollbar = self._scrollbar("y")
                        if scrollbar.maximum() > scrollbar.minimum():
                            scrollbar.setValue(scrollbar.value() - steps)
                return True

            # TouchEnd
            self._touching = False
            if not self._moved and not self._multi and self._last_pos is not None:
                self._post_click(self._view.viewport(), self._last_pos)
            if self._kinetic and self._moved and self._axis is not None:
                velocity = (
                    self._velocity_x if self._axis == "x" else self._velocity_y
                )
                if abs(velocity) > _FLING_VELOCITY:
                    scrollbar = self._scrollbar(self._axis)
                    distance = max(
                        -_FLING_MAX_PX,
                        min(_FLING_MAX_PX, int(velocity * _FLING_DURATION_MS)),
                    )
                    target = max(
                        scrollbar.minimum(),
                        min(scrollbar.maximum(), scrollbar.value() - distance),
                    )
                    self._anim = QPropertyAnimation(scrollbar, b"value")
                    self._anim.setDuration(_FLING_DURATION_MS)
                    self._anim.setEndValue(target)
                    self._anim.setEasingCurve(QEasingCurve.Type.OutQuad)
                    self._anim.start()
            self._reset_gesture()
            return True

        if etype in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.MouseMove,
        ):
            if self._touching or self._moved or self._multi:
                return True
            return False

        return False


_scrollers = []


def _enable_view_touch_scroll(view, header=None) -> None:
    settings = get_settings()
    if view is None:
        return
    existing = getattr(view, _MARK, None)
    if not settings.enabled or not settings.touch_scroll:
        if existing is not None:
            existing.apply_settings(settings)
        return
    if existing is not None:
        existing.apply_settings(settings)
        return

    view.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
    viewport = view.viewport()
    viewport.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
    try:
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    except Exception:
        pass

    scroller = _TouchScroller(
        view,
        drag_threshold=getattr(settings, CFG_DRAG_THRESHOLD, 6.0),
        kinetic=bool(getattr(settings, CFG_KINETIC, True)),
    )
    if header is None:
        try:
            header = view.horizontalHeader()
        except Exception:
            header = None
    scroller._header = header
    if header is not None:
        try:
            header.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
            header.installEventFilter(scroller)
        except Exception:
            pass
    view.installEventFilter(scroller)
    viewport.installEventFilter(scroller)
    setattr(view, _MARK, scroller)
    _scrollers.append(scroller)
    logger.info("Touch scrolling enabled on %s", type(view).__name__)


def enable_browser_touch_scroll(browser) -> None:
    form = getattr(browser, "form", None)
    view = getattr(form, "tableView", None) if form is not None else None
    _enable_view_touch_scroll(view)

    sidebar = getattr(browser, "sidebar", None)
    if sidebar is None:
        sidebar = getattr(browser, "sidebarTree", None)
    _enable_view_touch_scroll(sidebar)


def reapply_settings(settings=None) -> None:
    """Push current config to every live Browser scroller."""
    if settings is None:
        settings = get_settings()
    for scroller in list(_scrollers):
        if sip is not None and hasattr(sip, "isdeleted"):
            try:
                if sip.isdeleted(scroller) or sip.isdeleted(scroller._view):
                    _scrollers.remove(scroller)
                    continue
            except Exception:
                pass
        scroller.apply_settings(settings)


def on_config_updated(*args, **kwargs) -> None:
    reapply_settings()


def init_hooks() -> None:
    try:
        gui_hooks.browser_will_show.append(enable_browser_touch_scroll)
    except Exception:
        logger.exception("Could not install browser touch-scroll hook")
    try:
        from aqt import mw

        mw.addonManager.setConfigUpdatedAction(ADDON_PACKAGE, on_config_updated)
    except Exception:
        logger.exception("Could not register config-update callback")
