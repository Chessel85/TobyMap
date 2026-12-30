"""The map region: paints the core's shape list (AD-6) and turns keys and clicks into commands.

The map is drawn in a thread of its own (P2-T14, DP140): the core's scene is
worked out and painted onto an image there, and the widget only shows the
latest image. So the window, the screen reader and the clicks of a held arrow
key never wait for a drawing. A drawing asked for while one is being made is
made next, and only the latest is kept.

The core makes each drawing in short steps (P3-T24a, DP202, mapcore/render/drawing.py).
Between steps the thread looks for a newer drawing: a young drawing is dropped for
it, and one already half a second old is finished first, so a held key still moves
the map. A drawing that takes more than 2 seconds says "Still drawing the map", once.
"""
from __future__ import annotations

import math
import sys
import threading
import time
import traceback
from contextlib import contextmanager

import numpy as np
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QAccessible, QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen,
                           QPolygonF)
from PySide6.QtWidgets import QAccessibleWidget, QWidget

from desktop.magnifier import CaretTracker



def _add_outline(path: QPainterPath, points: list, seam) -> None:
    """Outline a ring, lifting the pen over artificial edges (AD-17)."""
    if not seam.any():
        path.addPolygon(QPolygonF(points))
        path.closeSubpath()
        return
    n = len(points)
    start = int(np.argmax(seam)) + 1  # begin just after a seam, so every run is whole
    pen_down = False
    for k in range(n):
        i = (start + k) % n
        if not pen_down:
            path.moveTo(points[i])
            pen_down = True
        if seam[i]:
            pen_down = False
        else:
            path.lineTo(points[(i + 1) % n])


def _paint_lines(painter: QPainter, scene: dict, first: int, last: int | None) -> None:
    """Line features as strokes, one for each run of points, from run first to before run last (P2-T10a).
    The rivers come first, drawn under the areas' outlines (P3-T23). The core has placed every point."""
    runs = scene.get("line_runs")
    if runs is None or len(runs) <= 1:
        return
    last = len(runs) - 1 if last is None else last
    if last <= first:
        return
    xy = np.asarray(scene["line_coords"], dtype=np.float64).reshape(-1, 2).tolist()
    pens = [QPen(QColor(s["stroke"]), s["width"]) for s in scene["line_styles"]]
    for pen, s in zip(pens, scene["line_styles"]):
        if s.get("cap") == "flat":   # a bridge's lines end exactly at their last points (P6-T85)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for k in range(first, last):
        painter.setPen(pens[scene["line_style"][k]])
        painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in xy[runs[k]:runs[k + 1]]]))


def _paint_markers(painter: QPainter, scene: dict) -> None:
    """Point features as small round markers (P2-T10a)."""
    marks = scene.get("marker_style")
    if marks is not None and len(marks):
        xy = np.asarray(scene["marker_coords"], dtype=np.float64).reshape(-1, 2).tolist()
        styles = scene["marker_styles"]
        for k, (x, y) in enumerate(xy):
            s = styles[marks[k]]
            painter.setPen(QPen(QColor(s["stroke"]), 1))
            painter.setBrush(QBrush(QColor(s["fill"])))
            painter.drawEllipse(QPointF(x, y), s["radius"], s["radius"])


def _paint_names(painter: QPainter, scene: dict) -> None:
    """The areas' names, each centred where the core placed it, on a halo (P2-T12d)."""
    names = scene.get("names")
    if not names:
        return
    style = scene["name_style"]
    halo = QPen(QColor(style["halo"]), 3)
    halo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    brush = QBrush(QColor(style["colour"]))
    font = QFont()
    font.setStyleHint(QFont.StyleHint.SansSerif)
    for n in names:
        font.setPixelSize(max(1, round(n["size"])))
        metrics = QFontMetricsF(font)
        path = QPainterPath()
        path.addText(QPointF(n["x"] - metrics.horizontalAdvance(n["text"]) / 2,
                             n["y"] + (metrics.ascent() - metrics.descent()) / 2), font, n["text"])
        painter.strokePath(path, halo)
        painter.fillPath(path, brush)


def _paint_bookmarks(painter: QPainter, scene: dict) -> None:
    """Each bookmark as a diamond, with its name to its right on a halo, on top of everything (P4-T8f). The core
    has placed and sized each one."""
    marks = scene.get("bookmarks")
    if not marks:
        return
    st = scene["bookmark_style"]
    halo = QPen(QColor(st["halo"]), 3)
    halo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    text_brush = QBrush(QColor(st["colour"]))
    font = QFont()
    font.setStyleHint(QFont.StyleHint.SansSerif)
    for m in marks:
        x, y, h = m["x"], m["y"], m["half"]
        fill, stroke = (st["selected_fill"], st["selected_stroke"]) if m["selected"] else (st["fill"], st["stroke"])
        painter.setPen(QPen(QColor(stroke), 1.5))
        painter.setBrush(QBrush(QColor(fill)))
        painter.drawPolygon(QPolygonF([QPointF(x, y - h), QPointF(x + h, y), QPointF(x, y + h), QPointF(x - h, y)]))
        if m["text"]:
            font.setPixelSize(max(1, round(m["text_size"])))
            metrics = QFontMetricsF(font)
            path = QPainterPath()
            path.addText(QPointF(m["text_x"], m["text_y"] + (metrics.ascent() - metrics.descent()) / 2), font, m["text"])
            painter.strokePath(path, halo)
            painter.fillPath(path, text_brush)


def _paint_network(painter: QPainter, scene: dict) -> None:
    """Network mode for a sighted helper (P5-T2p, VIS-1): the chosen link drawn thick in the highlight colour on a
    halo, and the current junction marked with a ring. The core has placed both."""
    net = scene.get("network")
    if not net:
        return
    st = net["style"]
    xy = np.asarray(net["link"], dtype=np.float64).reshape(-1, 2).tolist()
    runs = net["runs"]
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for colour, width in ((st["halo"], st["width"] + 4), (st["stroke"], st["width"])):
        pen = QPen(QColor(colour), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        for k in range(len(runs) - 1):
            painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in xy[runs[k]:runs[k + 1]]]))
    if net["junction"] is not None:
        x, y = net["junction"]
        painter.setPen(QPen(QColor(st["stroke"]), 3))
        painter.setBrush(QBrush(QColor(st["fill"])))
        painter.drawEllipse(QPointF(x, y), st["radius"], st["radius"])


def paint_scene(painter: QPainter, scene: dict) -> None:
    """Paint one scene. Used by the widget and by the tests on an image."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.fillRect(QRectF(0, 0, scene["width"], scene["height"]), QColor(scene["background"]))
    g = scene["globe"]
    disc = QRectF(g["cx"] - g["r"], g["cy"] - g["r"], 2 * g["r"], 2 * g["r"])
    painter.setPen(QPen(QColor(g["edge"]), 2))
    painter.setBrush(QBrush(QColor(g["fill"])))
    painter.drawEllipse(disc)

    clip = QPainterPath()
    clip.addEllipse(disc)
    painter.setClipPath(clip)

    # A plain list first: making Qt points from NumPy numbers one by one is
    # twice as slow (measured in spike S5).
    coords = np.asarray(scene["coords"], dtype=np.float64).reshape(-1, 2).tolist()
    seam = np.asarray(scene["seam"])
    rings, shapes = scene["rings"], scene["shapes"]
    styles = [(QBrush(QColor(s["fill"])), QPen(QColor(s["stroke"]), s["width"])) for s in scene["styles"]]
    outlines, fills = [], []
    for si in range(len(shapes) - 1):
        fill = QPainterPath()
        fill.setFillRule(Qt.FillRule.OddEvenFill)
        outline = QPainterPath()
        for ri in range(shapes[si], shapes[si + 1]):
            a, b = rings[ri], rings[ri + 1]
            points = [QPointF(x, y) for x, y in coords[a:b]]
            fill.addPolygon(QPolygonF(points))
            fill.closeSubpath()
            _add_outline(outline, points, seam[a:b])
        brush, pen = styles[scene["shape_style"][si]]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(brush)
        painter.drawPath(fill)
        if pen.widthF() > 0:   # only the item selected in the panel has a stroke of its own
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(pen)
            painter.drawPath(outline)
        outlines.append(outline)
        fills.append(fill)

    # The drawing order (P3-T23, DP198): the rivers, then every area's outline over what is painted, the
    # country borders last, then the roads and railways and the places, then the current feature, tinted.
    under = int(scene.get("lines_under", 0))
    _paint_lines(painter, scene, 0, under)
    pens = [QPen(QColor(s["stroke"]), s["width"]) for s in scene.get("outline_styles", [])]
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for si, k in zip(scene.get("outline_shapes", []), scene.get("outline_style", [])):
        if pens[k].widthF() > 0:
            painter.setPen(pens[k])
            painter.drawPath(outlines[si])
    _paint_lines(painter, scene, under, None)
    _paint_markers(painter, scene)
    cs = scene["current_style"]
    tint = QColor(cs.get("tint", cs["stroke"]))
    tint.setAlphaF(float(cs.get("tint_alpha", 0.0)))
    for si in scene["current"]:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(tint))
        painter.drawPath(fills[si])
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(cs["stroke"]), cs["width"]))
    for si in scene["current"]:
        painter.drawPath(outlines[si])
    _paint_names(painter, scene)
    _paint_network(painter, scene)   # network mode's junction and chosen link (P5-T2p)
    _paint_bookmarks(painter, scene)   # bookmarks on top of everything (P4-T8f)
    painter.setClipping(False)

    c = scene.get("cross")
    if c:
        for colour, width in ((c["halo"], 4), (c["colour"], 2)):
            painter.setPen(QPen(QColor(colour), width))
            painter.drawLine(QPointF(c["x"] - c["size"], c["y"]), QPointF(c["x"] + c["size"], c["y"]))
            painter.drawLine(QPointF(c["x"], c["y"] - c["size"]), QPointF(c["x"], c["y"] + c["size"]))
    h = scene.get("heading")
    if h:   # the heading arrow at the centre (LOC-7)
        angle = math.radians(h["degrees"])
        tip = QPointF(h["x"] + h["length"] * math.sin(angle), h["y"] - h["length"] * math.cos(angle))
        left = QPointF(h["x"] + 9 * math.sin(angle - 2.5), h["y"] - 9 * math.cos(angle - 2.5))
        right = QPointF(h["x"] + 9 * math.sin(angle + 2.5), h["y"] - 9 * math.cos(angle + 2.5))
        arrow = QPolygonF([tip, left, QPointF(h["x"], h["y"]), right])
        painter.setPen(QPen(QColor(h["halo"]), 3))
        painter.setBrush(QBrush(QColor(h["colour"])))
        painter.drawPolygon(arrow)


_qt_classes_made = False


def make_qt_classes() -> None:
    """Make every class of QtCore and QtGui now, in the window's thread, before the drawing thread starts
    (P3-T32n). PySide6 makes a class, and its enums, only when it is first used. Two threads making
    classes at once stopped the program with "access violation": the drawing thread's first paint
    made one while the window's first paintEvent made another. Once all are made, the drawing thread
    only uses them. About 0.1 seconds, once."""
    global _qt_classes_made
    if _qt_classes_made:
        return
    from PySide6 import QtCore, QtGui

    for module in (QtCore, QtGui):
        for name in dir(module):
            getattr(module, name)
    _qt_classes_made = True


class Drawer(QObject):
    """Draws the map in its own thread. request() never waits; drawn is sent,
    in the window's thread, with each finished image."""

    drawn = Signal(QImage)
    slow = Signal()   # a drawing has taken more than 2 seconds (P3-T24a)

    def __init__(self, session):
        super().__init__()
        self._session = session
        self._wake = threading.Condition()
        self._wanted: tuple | None = None
        self._busy = False
        self._in_progress = False   # a drawing begun and not finished, between its steps
        self._stopped = False
        self._held = 0   # keys being answered: the drawing waits between its steps (P5-T13q)
        self.made = 0
        # The window's timer and the drawing share Python: let them take turns
        # often, so a held key's step is never kept waiting more than a moment.
        sys.setswitchinterval(min(sys.getswitchinterval(), 0.0002))
        make_qt_classes()   # before the thread starts, so it never makes a class itself
        self._thread = threading.Thread(target=self._run, name="map drawing", daemon=True)
        self._thread.start()

    def request(self, width: int, height: int, ratio: float) -> None:
        with self._wake:
            self._wanted = (max(1, width), max(1, height), ratio)
            self._wake.notify()

    def idle(self) -> bool:
        with self._wake:
            return self._wanted is None and not self._busy and not self._in_progress

    @contextmanager
    def held(self):
        """While a key is answered, the drawing waits after its current step, so the key's work has Python to itself
        (P5-T13q). A drawing at a new place can take longer than the time between two presses of Up, and sharing
        Python with it made each move two or three times as slow: a move round a county's border, which jumps
        tens of kilometres, took up to half a second instead of a sixth. The drawing goes on after the key, or is
        dropped for the newer one the key asks for."""
        with self._wake:
            self._held += 1
        try:
            yield
        finally:
            with self._wake:
                self._held -= 1
                self._wake.notify()

    def stop(self) -> None:
        with self._wake:
            self._stopped = True
            self._wake.notify()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        from mapcore.render.drawing import STEP_S

        drawing, ratio = None, 1.0
        while True:
            with self._wake:
                while (self._wanted is None and drawing is None or self._held) and not self._stopped:
                    self._wake.wait()
                if self._stopped:
                    return
                if self._wanted is not None and (drawing is None or not drawing.keep_over_newer()):
                    width, height, ratio = self._wanted   # a young drawing no longer needed is dropped
                    self._wanted = None
                    drawing = self._session.start_drawing(width, height)
                self._busy = True
            image = None
            try:
                frame = drawing.advance(STEP_S)
                if frame is None and drawing.still_due():
                    self.slow.emit()
                if frame is not None:
                    with self._wake:   # painting is one long step: it too waits for a key being answered
                        while self._held and not self._stopped:
                            self._wake.wait()
                    image = self._paint(frame, drawing.width, drawing.height, ratio)
                    drawing = None
            except Exception:   # a fault in one drawing never stops the map being drawn again
                traceback.print_exc()
                drawing = None
            with self._wake:
                self._busy = False
                self._in_progress = drawing is not None
                stopped = self._stopped
            if image is not None and not stopped:
                self.made += 1
                self.drawn.emit(image)

    def _paint(self, scene: dict, width: int, height: int, ratio: float) -> QImage:
        start = time.perf_counter()
        image = QImage(round(width * ratio), round(height * ratio), QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        painter = QPainter(image)
        try:
            paint_scene(painter, scene)
        finally:
            painter.end()
        self._session.frame_painted((time.perf_counter() - start) * 1000)
        return image


def _accessible_factory(_key, obj):
    """The map is a pane to screen readers. NVDA says nothing for the pane role
    when focus arrives, so it says only the map's name, which is the place
    under the centre. A plain widget is a "grouping", which NVDA announced
    (PO feedback on spike S5)."""
    if isinstance(obj, MapWidget):
        return QAccessibleWidget(obj, QAccessible.Role.Pane)
    return None


_factory_installed = False


def install_accessible_factory() -> None:
    global _factory_installed
    if not _factory_installed:
        QAccessible.installFactory(_accessible_factory)
        _factory_installed = True


class MapWidget(QWidget):
    def __init__(self, window, session):
        install_accessible_factory()
        super().__init__()
        self._window = window
        self._session = session
        self.setObjectName("map")
        self.setAccessibleName(session.map_label())
        self._named_at_start = False
        self._named_on_return = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(300, 300)
        self.last_paint_ms: float | None = None
        self.setMouseTracking(True)
        self.grabGesture(Qt.GestureType.PinchGesture)
        self._last = None
        self._image: QImage | None = None
        self._drawer = Drawer(session)
        self._drawer.drawn.connect(self._show)
        self._drawer.slow.connect(self._still_drawing)
        self.caret = CaretTracker(self)   # where a magnifier looks: the map centre (ACC-8)

    def redraw(self) -> None:
        """Ask for the map to be drawn again, at the place as it is now. Never waits.
        Every move redraws, so the magnifier is told the centre again too."""
        self._drawer.request(self.width(), self.height(), self.devicePixelRatioF())
        self.follow_centre()

    def follow_centre(self) -> None:
        """Tell a magnifier where the map centre is, the core's square (ACC-8, DP146)."""
        self.caret.place(self._session.focus_rect(self.width(), self.height()))

    def drawing_held(self):
        """A context in which the drawing waits, while a key is answered (P5-T13q)."""
        return self._drawer.held()

    def drawing_done(self) -> bool:
        """Nothing waiting to be drawn or shown (for the tests)."""
        return self._drawer.idle()

    @property
    def drawings_made(self) -> int:
        return self._drawer.made

    def stop_drawing(self) -> None:
        self._drawer.stop()

    def _show(self, image: QImage) -> None:
        self._image = image
        self.last_paint_ms = self._session.paint_ms
        self.update()
        self._window.drawing_shown()   # the status line says if the drawing's limit left some out (P3-T24a)

    def _still_drawing(self) -> None:
        self._window.handle(self._session.still_drawing())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._window.map_resized(self.width(), self.height())   # Nearby lists from the window shown (DP230)
        self.redraw()

    def paintEvent(self, _event):
        painter = QPainter(self)
        try:
            if self._image is not None:
                painter.drawImage(QPointF(0, 0), self._image)   # until the new size is drawn, the last image
            else:
                painter.fillRect(self.rect(), QColor(self._session.scene_background()))
            if self.hasFocus():
                painter.setPen(QPen(QColor("#ffffff"), 3, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(self.rect().adjusted(2, 2, -3, -3))
        finally:
            painter.end()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.follow_centre()
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._named_at_start = False
        self._named_on_return = False
        self.caret.release()
        self.refresh_name()
        self.update()

    def refresh_name(self) -> None:
        """Name the map after the place under the centre, but only while it
        does not have focus, so NVDA never reads a name change during turning."""
        if not self.hasFocus() and not self._named_at_start and not self._named_on_return:
            self.setAccessibleName(self._session.map_label())

    def name_at_start(self) -> None:
        """Before the window is first shown: the name NVDA reads after the window's title as the
        window appears, the place and "Press F1 for keys" (P2-T17d). Until the window is shown,
        the map does not have focus, so the name is kept until the focus first leaves the map."""
        self._named_at_start = True
        self.setAccessibleName(self._session.start_label())

    def name_on_return(self, said: str | None) -> None:
        """Just before the focus comes back from a dialog: the name NVDA will read as it arrives.
        It is what the dialog's answer said, if anything, or the place as it is now (P2-T17c).
        Leaving the map again names it after the place, as ever. The window can take a moment to give the map
        the focus, and the panel made after a move would name the map after the place in that moment and lose
        the answer's words, such as Go to's "Near Carlisle" (P4-T17m): so what the answer said is kept
        until the focus has come and gone."""
        self._named_on_return = bool(said)
        self.setAccessibleName(said or self._session.map_label())

    def event(self, event):
        if event.type() == QEvent.Type.Gesture:
            pinch = event.gesture(Qt.GestureType.PinchGesture)
            if pinch is not None and pinch.state() == Qt.GestureState.GestureFinished:
                scale = pinch.totalScaleFactor()
                if scale > 1.2 or scale < 0.83:  # a pinch changes the zoom to the next in the list (NAV-13)
                    self._window.dispatch("map.zoom_to", direction=-1 if scale > 1 else 1)
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        # Keys are handled once, for the whole window, by MainWindow's key filter (AD-3).
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._press = event.position()
            self._last = event.position()
            self._dragged = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton and getattr(self, "_last", None) is not None:
            p = event.position()
            dx, dy = p.x() - self._last.x(), p.y() - self._last.y()
            if self._dragged or abs(p.x() - self._press.x()) + abs(p.y() - self._press.y()) > 4:
                self._dragged = True
                self._last = p
                self._window.dispatch("map.drag", dx=dx, dy=dy, width=self.width(), height=self.height())
            event.accept()
            return
        if self._session.settings["hover_announce"]:
            p = event.position()
            self._window.dispatch("map.hover", x=p.x(), y=p.y(), width=self.width(), height=self.height())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and getattr(self, "_last", None) is not None:
            if self._dragged:
                self._window.release_held()
            else:
                p = event.position()
                self._window.dispatch("map.click", x=p.x(), y=p.y(), width=self.width(), height=self.height())
            self._last = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            self._window.dispatch("map.zoom_to", direction=-1 if delta > 0 else 1)  # wheel up zooms in
            event.accept()
            return
        super().wheelEvent(event)
