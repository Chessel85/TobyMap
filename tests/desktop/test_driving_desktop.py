"""Driving on the desktop (P5-T6a, NAV-14, architecture 7.7): Ctrl+Up starts, the window's driving clock, a sleeping
thread as for a held key, sends each move when the core says, and Up stops and says the place. No window is shown on
screen (offscreen) and no sound device is opened."""
import time

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.audio.player import RecordingSpatial
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

from tests.desktop.test_window import key_event

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}
CTRL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    session = MapSession(packs=[test_pack], saved_state=dict(KENT))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path,
                   spatial=RecordingSpatial())
    qtbot.addWidget(w)
    w.show()
    w.map.setFocus()
    yield w
    w.close()


def _press(w, key, mods=Qt.KeyboardModifier.NoModifier):
    QApplication.sendEvent(w.map, key_event(QEvent.Type.KeyPress, key, mods))
    QApplication.sendEvent(w.map, key_event(QEvent.Type.KeyRelease, key, mods))


def test_the_driving_clock_moves_on_time_until_a_movement_key_stops_it(window, qtbot):
    session = window.session
    session.run("settings.set", field="drive_speed", value=10)
    start = session.world.lat
    _press(window, Qt.Key.Key_Up, CTRL)
    assert window.announcer.texts[-1] == "Driving north, 10 steps a second."
    began = time.perf_counter()
    qtbot.waitUntil(lambda: session.held_moves >= 5, timeout=5000)
    took = time.perf_counter() - began
    assert 0.4 < took < 2.0   # five moves at 10 a second: about half a second
    ticks = [e for e in window.sounds.played if e == "tick"]
    assert len(ticks) >= 5
    _press(window, Qt.Key.Key_Up)
    assert window.announcer.texts[-1].startswith("Stopped.")   # with the place, if it changed
    moved = session.world.lat
    assert moved > start
    qtbot.wait(300)   # the clock is cancelled: no move after the stop
    assert session.world.lat == moved and session.drive_due() is None


def test_driving_past_a_point_of_interest_dings_from_the_background_search(qtbot, test_network_pack, tmp_path):
    """P5-T6c: the search for points of interest runs on the window's background thread, as Passed over's does, and
    its ding is played while the drive goes on: Long Road runs east past a zebra crossing, a point of the Stops layer."""
    from tests.mapcore.test_driving_network import _enter
    from tests.mapcore.test_network_mode import TOWN

    session = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path,
                   spatial=RecordingSpatial())
    qtbot.addWidget(w)
    w.show()
    w.map.setFocus()
    try:
        _enter(session, "Long Road")
        session.run("settings.set", field="drive_speed", value=10)
        w.dispatch_key("Ctrl+Up", "map")   # the key as the window's key filter gives it
        qtbot.waitUntil(lambda: "ding" in w.sounds.played, timeout=10000)
        assert [e for e in w.sounds.played if e == "ding"] == ["ding"]
    finally:
        w.close()


def test_the_hum_loops_while_driving_changes_pitch_and_stops(window, qtbot):
    """P5-T6f: the window hands the core's hum to the sound player, and stops it with the drive, falling in pitch
    (P5-T13z)."""
    session = window.session
    session.run("settings.set", field="drive_speed", value=2)
    assert window.spatial.hum_now is None
    _press(window, Qt.Key.Key_Up, CTRL)
    assert window.spatial.hum_now["sound"] == "drive_hum" and window.spatial.hum_now["pitch"] == 0.5
    _press(window, Qt.Key.Key_PageUp, CTRL)
    assert window.spatial.hum_now["pitch"] > 0.5
    qtbot.waitUntil(lambda: session.held_moves >= 1, timeout=5000)
    assert window.spatial.hum_now is not None
    _press(window, Qt.Key.Key_Up)
    assert window.spatial.hum_now is None and window.spatial.hums[-1] is None
    pitch = session.hum_pitch(3)
    assert window.spatial.hum_stops[-1] == {"seconds": 0.5, "pitch": round(pitch * 0.5, 6)}
