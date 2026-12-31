"""P4-T16: moving keeps up with the keys (NFR-1, ANN-3, NAV-1).

The Information panel and Details wait until the keys stop (P4-T16b), and a held key steps only while the
keyboard says it is down (P4-T16c)."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import PANEL_SETTLE_S, MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


def make_window(qtbot, test_pack, tmp_path):
    session = MapSession(packs=[test_pack], saved_state=dict(KENT))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    w.map.setFocus()
    QApplication.processEvents()
    return w


def count_panels(w):
    made = []
    real = w.session.panel
    w.session.panel = lambda *a, **k: (made.append(time.perf_counter()), real(*a, **k))[1]
    return made


def tap(w, key=Qt.Key.Key_Down):
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, "", False))
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyRelease, key, Qt.KeyboardModifier.NoModifier, "", False))


def test_a_step_says_the_place_at_once_and_makes_the_panel_once_the_keys_stop(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path)
    made = count_panels(w)
    spoken = len(w.announcer.spoken)
    for _ in range(4):   # quick taps: each is said, and no panel is made between them
        tap(w)
        qtbot.wait(50)
    assert len(w.announcer.spoken) > spoken
    assert made == []
    details_before = w.details.toPlainText()
    qtbot.waitUntil(lambda: len(made) == 1, timeout=int(PANEL_SETTLE_S * 1000) + 2000)
    qtbot.wait(int(PANEL_SETTLE_S * 1000) + 200)
    assert len(made) == 1, "one panel for the four taps"
    assert w.details.toPlainText() != details_before or w.details.toPlainText()


def test_the_focus_going_to_the_panel_makes_it_at_once(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path)
    made = count_panels(w)
    tap(w)
    assert made == []
    w.tree.setFocus()
    QApplication.processEvents()
    assert made, "made as the focus arrived"
    qtbot.wait(300)   # the Crossed and passed list, finished now, is shown at once in the panel too
    assert not any(w._regions_waiting.values()), "nothing left waiting"


def test_another_command_brings_the_panel_up_to_date(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path)
    made = count_panels(w)
    tap(w)
    w.handle(w.session.run("zoom.in"))   # makes the panel stale, and does not wait
    assert len(made) == 1


def test_the_panel_waits_while_a_key_is_held(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path)
    made = count_panels(w)
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", False))
    end = time.perf_counter() + PANEL_SETTLE_S + 0.6
    while time.perf_counter() < end:
        qtbot.wait(33)
        QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", True))
    assert made == []
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", False))
    qtbot.waitUntil(lambda: len(made) == 1, timeout=int(PANEL_SETTLE_S * 1000) + 2000)


def test_a_tap_whose_release_is_read_late_steps_once(qtbot, test_pack, tmp_path, monkeypatch):
    """The keyboard says the key is up, though its release has not been read: the hold's clock does not step."""
    w = make_window(qtbot, test_pack, tmp_path)
    monkeypatch.setattr(w, "key_still_down", lambda: False)
    lat = w.session.world.lat
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", False))
    stepped = w.session.world.lat
    assert stepped < lat
    qtbot.wait(w.session.settings["repeat_delay_ms"] + 400)   # the hold's first step would be due
    assert w.session.world.lat == stepped, "one step for one tap"
    assert w._held_key is None


def test_a_held_key_still_down_keeps_stepping(qtbot, test_pack, tmp_path, monkeypatch):
    w = make_window(qtbot, test_pack, tmp_path)
    monkeypatch.setattr(w, "key_still_down", lambda: True)
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", False))
    stepped = w.session.world.lat
    qtbot.wait(w.session.settings["repeat_delay_ms"] + 400)
    assert w.session.world.lat < stepped
    QApplication.sendEvent(w.map, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", False))


class _CountingDrawing:
    """A drawing that is never finished, counting its steps."""

    def __init__(self):
        self.steps = 0
        self.width = self.height = 10

    def advance(self, _seconds):
        self.steps += 1
        time.sleep(0.001)
        return None

    def still_due(self):
        return False

    def keep_over_newer(self):
        return True


class _DrawingSession:
    def __init__(self):
        self.drawing = _CountingDrawing()

    def start_drawing(self, width, height):
        return self.drawing


def test_the_drawing_waits_while_a_key_is_answered(qtbot):
    """P5-T13q: a drawing at a new place shared Python with the next key, and made a move round a county's border
    two or three times as slow. While a key is answered the drawing takes no step; after it, it goes on."""
    from desktop.map_widget import Drawer

    session = _DrawingSession()
    drawer = Drawer(session)
    try:
        drawer.request(10, 10, 1.0)
        qtbot.waitUntil(lambda: session.drawing.steps > 0, timeout=2000)
        with drawer.held():
            time.sleep(0.05)   # the step under way when the key came finishes
            before = session.drawing.steps
            time.sleep(0.1)
            assert session.drawing.steps == before
        qtbot.waitUntil(lambda: session.drawing.steps > before, timeout=2000)
    finally:
        drawer.stop()


def test_a_number_pad_corner_steps_diagonally_and_goes_on_while_held(qtbot, test_pack, tmp_path):
    """With Num Lock on, 7 on the number pad steps north-west; held, the hold's clock goes on stepping (P6-T108)."""
    w = make_window(qtbot, test_pack, tmp_path)
    lat, lon = w.session.world.lat, w.session.world.lon

    def seven(kind):
        QApplication.sendEvent(w.map, QKeyEvent(kind, Qt.Key.Key_7, Qt.KeyboardModifier.KeypadModifier, "7", False))

    seven(QEvent.Type.KeyPress)
    first = w.session.world.lat
    assert first > lat and w.session.world.lon < lon
    qtbot.waitUntil(lambda: w.session.world.lat > first, timeout=3000)
    seven(QEvent.Type.KeyRelease)
    assert w._held_key is None
