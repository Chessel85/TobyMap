"""Ctrl+Shift+M and Shift+M on the desktop (P4-T9a, P4-T17x; USR-4, R1): both keys work in the map and in the
Information panel, pressed as the PO presses them (checklist 11.1 to 11.3)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

CTRL_SHIFT = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    session = MapSession(packs=[test_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000})
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    w.map.setFocus()
    QApplication.processEvents()
    return w


def test_ctrl_shift_m_on_the_map_makes_where_you_are_the_start(window, qtbot):
    name = window.session.current_feature.name
    qtbot.keyClick(window.map, Qt.Key.Key_M, CTRL_SHIFT)
    QApplication.processEvents()
    assert window.announcer.texts[-1] == f"Measuring from {name}."
    qtbot.keyClick(window.map, Qt.Key.Key_M, CTRL_SHIFT)
    QApplication.processEvents()
    assert window.announcer.texts[-1] == "Measuring ended."


def test_both_keys_work_on_an_item_of_the_information_panel(window, qtbot):
    qtbot.keyClick(window.map, Qt.Key.Key_2, Qt.KeyboardModifier.ShiftModifier)   # Shift+2: Nearby
    QApplication.processEvents()
    assert window.region_of(QApplication.focusWidget()) == "panel"
    qtbot.keyClick(window.tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    first = window.tree.currentItem().text(0).split(",")[0]
    qtbot.keyClick(window.tree, Qt.Key.Key_M, CTRL_SHIFT)
    QApplication.processEvents()
    assert window.announcer.texts[-1] == f"Measuring from {first}."
    qtbot.keyClick(window.tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    second = window.tree.currentItem().text(0).split(",")[0]
    qtbot.keyClick(window.tree, Qt.Key.Key_M, Qt.KeyboardModifier.ShiftModifier)
    QApplication.processEvents()
    text = window.announcer.texts[-1]
    assert text.startswith(f"{second}, ") and text.endswith(f", from {first}")
