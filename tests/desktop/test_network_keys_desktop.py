"""Network mode on the desktop (P5-T2q, NAV-5): the N key, the arrow keys at a junction and the turn's timing go to
the core and nothing else; the shell adds no logic of its own. No window is shown on screen and no sound device is
opened."""
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.audio.player import RecordingSpatial
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

from tests.desktop.test_window import key_event
from tests.mapcore.test_network_mode import TOWN, _link, _on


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


def _tap(w, key):
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(w.map, key_event(kind, key))


def test_n_enters_and_leaves_network_mode_and_the_core_speaks(window):
    s = window.session
    k = _link(s, "Beech Road")
    _on(s, k, 0)
    _tap(window, Qt.Key.Key_N)
    assert s.world.network is not None
    assert window.announcer.texts[-1] == s.last_spoken
    _tap(window, Qt.Key.Key_N)
    assert s.world.network is None


def test_the_right_key_at_a_junction_hands_the_turn_to_the_player(window):
    """The key, not a command name: the shell gives the core's turn to the sound player and times nothing itself."""
    from tests.mapcore.test_network_choices import _at_ash_beech_cedar

    window.dispatch("beacon.toggle")
    _at_ash_beech_cedar(window.session)
    _tap(window, Qt.Key.Key_Right)
    assert len(window.spatial.turns) == 1
