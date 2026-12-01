"""P4-T17r: the program's quick start. Only what the first place needs is done before the window is shown: the
feature tables are read on threads while the window is made, the Information panel and Details are made once it is
shown (as after a move), and the spatial voice begins loading after the first place is said. What is said is the
same, and whatever needs a part not yet ready waits for it or makes it then."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import desktop.window as window_mod
from desktop.announcer import RecordingAnnouncer
from desktop.dialogs import SearchDialog
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}


class WaitingVoice:
    """A stand-in voice that, like the spatial voice at a quick start, waits to be told to load."""

    def __init__(self):
        self.begun = 0
        self.state = "loading"
        self.said: list[dict] = []

    def start_loading(self) -> None:
        self.begun += 1

    def say(self, voice, start_frame=None) -> str:
        if self.state == "ready":
            self.said.append(voice)
        return self.state

    def stop(self) -> None:
        pass

    def close(self) -> None:
        pass


def make(qtbot, test_pack, tmp_path, quick: bool, voice=None, closed_by_qtbot: bool = True) -> MainWindow:
    session = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path,
                   quick_start=quick, voice=voice)
    if closed_by_qtbot:
        qtbot.addWidget(w)
    return w


def test_a_quick_start_names_the_map_as_a_plain_start_does(qtbot, test_pack, tmp_path):
    plain = make(qtbot, test_pack, tmp_path / "a", quick=False)
    quick = make(qtbot, test_pack, tmp_path / "b", quick=True)
    assert quick.map.accessibleName() == plain.map.accessibleName()
    assert "Press F1 for keys" in quick.map.accessibleName()
    assert quick.session.areas == plain.session.areas


def test_the_panel_and_details_are_made_after_the_window_is_shown(qtbot, test_pack, tmp_path):
    plain = make(qtbot, test_pack, tmp_path / "a", quick=False)
    w = make(qtbot, test_pack, tmp_path / "b", quick=True)
    assert w._regions_waiting == {"panel": True, "details": True}
    assert w.details.toPlainText() == ""
    w.show()
    qtbot.waitExposed(w)
    qtbot.waitUntil(lambda: not any(w._regions_waiting.values()), timeout=5000)
    assert w.details.toPlainText() == plain.details.toPlainText() != ""
    assert w.tree.topLevelItemCount() == plain.tree.topLevelItemCount() > 0


def test_tab_to_the_panel_straight_after_start_makes_it_first(qtbot, test_pack, tmp_path):
    w = make(qtbot, test_pack, tmp_path, quick=True)
    w.show()
    qtbot.waitExposed(w)
    w.map.setFocus()
    QApplication.processEvents()
    assert w._regions_waiting["panel"]   # the half second has not passed
    qtbot.keyClick(w.map, Qt.Key.Key_Tab)
    QApplication.processEvents()
    assert w.region_of(QApplication.focusWidget()) == "panel"
    assert not any(w._regions_waiting.values()) and w.tree.topLevelItemCount() > 0


def test_search_straight_after_start_works(qtbot, test_pack, tmp_path):
    """Ctrl+F at once after the window is shown, while the feature table may still be read on its thread."""
    w = make(qtbot, test_pack, tmp_path, quick=True)
    w.show()
    qtbot.waitExposed(w)
    w.map.setFocus()
    QApplication.processEvents()
    qtbot.keyClick(w.map, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    (box,) = [d for d in w.findChildren(SearchDialog) if d.isVisible()]
    qtbot.keyClicks(box.field, "Sao Paulo")
    qtbot.waitUntil(lambda: box.list.count() > 0, timeout=5000)
    assert "São Paulo" in box.list.item(0).text()
    box.reject()


def test_the_voice_waits_until_the_window_has_been_shown_a_moment(qtbot, test_pack, tmp_path, monkeypatch):
    monkeypatch.setattr(window_mod, "VOICE_AFTER_SHOWN_S", 0.05)
    voice = WaitingVoice()
    w = make(qtbot, test_pack, tmp_path, quick=True, voice=voice)
    assert voice.begun == 0
    w.show()
    qtbot.waitExposed(w)
    qtbot.waitUntil(lambda: voice.begun > 0, timeout=3000)


def test_a_label_asked_for_before_then_begins_loading_the_voice_and_says_it_is_starting(qtbot, test_pack, tmp_path):
    voice = WaitingVoice()
    w = make(qtbot, test_pack, tmp_path, quick=True, voice=voice)
    told = []
    w.handle = lambda r: told.append(r)
    w._say({"text": "Hampshire", "placed": {}}, None)
    assert voice.begun == 1 and told   # "the voice is starting", as ever while it loads


def test_closing_straight_after_a_quick_start_waits_for_the_reading(qtbot, test_pack, tmp_path):
    w = make(qtbot, test_pack, tmp_path, quick=True, closed_by_qtbot=False)
    w.close()
    assert all(not t.is_alive() for t in w._warm_up)


def test_a_plain_start_begins_no_threads_and_makes_the_panel_at_once(qtbot, test_pack, tmp_path):
    w = make(qtbot, test_pack, tmp_path, quick=False)
    assert w._warm_up == [] and not any(w._regions_waiting.values())
