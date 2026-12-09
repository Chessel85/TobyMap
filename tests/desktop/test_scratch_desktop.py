"""Scratch journeys on the desktop (P5-T2k, DP280): Shift+Up travels with Shift held, and letting go of Shift sends
network.scratch_end, at once, so the core goes back and says where you are. Shift let go with no scratch journey
open sends nothing. No window is shown on screen (offscreen) and no sound device is opened."""
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.audio.player import RecordingSpatial
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

from tests.desktop.test_window import key_event
from tests.mapcore.test_network_mode import TOWN
from tests.mapcore.test_network_travel import _at_bend_lane_dead_end

SHIFT = Qt.KeyboardModifier.ShiftModifier


@pytest.fixture
def window(qtbot, test_network_pack, tmp_path):
    session = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path,
                   spatial=RecordingSpatial())
    qtbot.addWidget(w)
    w.show()
    w.map.setFocus()
    yield w
    w.close()


def _send(w, kind, key, mods=Qt.KeyboardModifier.NoModifier):
    QApplication.sendEvent(w.map, key_event(kind, key, mods))


def test_letting_go_of_shift_goes_back_and_says_where_you_are(window):
    session = window.session
    _at_bend_lane_dead_end(session)
    start = (session.world.lat, session.world.lon, session.world.heading)
    _send(window, QEvent.Type.KeyPress, Qt.Key.Key_Shift, SHIFT)
    _send(window, QEvent.Type.KeyPress, Qt.Key.Key_Up, SHIFT)
    _send(window, QEvent.Type.KeyRelease, Qt.Key.Key_Up, SHIFT)
    assert session.scratch_open and (session.world.lat, session.world.lon) != start[:2]
    played = len(window.sounds.played)
    _send(window, QEvent.Type.KeyRelease, Qt.Key.Key_Shift)
    assert not session.scratch_open
    assert (session.world.lat, session.world.lon, session.world.heading) == start
    assert window.announcer.texts[-1] == session.last_spoken and window.announcer.spoken[-1][1] == "assertive"
    assert len(window.sounds.played) == played        # no sound


def test_shift_let_go_with_no_journey_sends_nothing(window, monkeypatch):
    _at_bend_lane_dead_end(window.session)
    sent = []
    monkeypatch.setattr(window.session, "run", lambda name, **a: sent.append(name))
    _send(window, QEvent.Type.KeyPress, Qt.Key.Key_Shift, SHIFT)
    _send(window, QEvent.Type.KeyRelease, Qt.Key.Key_Shift)
    assert sent == []
