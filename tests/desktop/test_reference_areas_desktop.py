"""P6-T12d: the Reference areas dialog on the desktop (DP311; ACC-7): the list smallest first, Remove, OK and
Cancel; removals held until OK; Remove unavailable on the line saying there are none."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from desktop.dialogs import ReferenceAreasDialog
from tests.desktop.test_window import click_dialog, make_window

WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}
HAMPSHIRE, ENGLAND = "osm:r172799", "osm:r58447"


def _window(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path, state=WINCHESTER)
    w.session.settings.reference_areas = [{"id": ENGLAND, "name": "England", "km2": 23382.0},
                                          {"id": HAMPSHIRE, "name": "Hampshire", "km2": 3700.0}]
    return w


def _open(w):
    w.dispatch("reference.dialog_open")
    return click_dialog(w, ReferenceAreasDialog)


def test_shift_r_on_the_map_adds_the_area_you_are_in(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path, state=WINCHESTER)
    qtbot.keyClick(w.map, Qt.Key.Key_R, Qt.KeyboardModifier.ShiftModifier)
    QApplication.processEvents()
    assert [r["name"] for r in w.session.settings.reference_areas] == ["Hampshire"]
    assert "Hampshire added to reference areas, 3,700 square kilometres." in w.announcer.texts


def test_it_lists_them_smallest_first_with_remove_ok_and_cancel(qtbot, test_pack, tmp_path):
    w = _window(qtbot, test_pack, tmp_path)
    dialog = _open(w)
    assert dialog.windowTitle() == "Reference areas"
    assert [dialog.list.item(i).text() for i in range(dialog.list.count())] == [
        "Hampshire, 3,700 square kilometres", "England, 23,400 square kilometres"]
    assert dialog.list.currentRow() == 0
    assert dialog.remove_button.text() == "Remove" and dialog.remove_button.available
    assert dialog.ok_button.text() == "OK" and dialog.cancel_button.text() == "Cancel" and dialog.ok_button.isDefault()
    dialog.cancel_button.click()


def test_remove_is_held_until_ok(qtbot, test_pack, tmp_path):
    w = _window(qtbot, test_pack, tmp_path)
    dialog = _open(w)
    dialog.remove_button.click()
    QApplication.processEvents()
    assert [dialog.list.item(i).text() for i in range(dialog.list.count())] == ["England, 23,400 square kilometres"]
    assert "Hampshire removed. OK keeps the change." in w.announcer.texts
    assert len(w.session.settings.reference_areas) == 2   # not yet
    dialog.ok_button.click()
    QApplication.processEvents()
    assert [r["name"] for r in w.session.settings.reference_areas] == ["England"]


def test_cancel_and_escape_leave_the_list_as_it_was(qtbot, test_pack, tmp_path):
    w = _window(qtbot, test_pack, tmp_path)
    dialog = _open(w)
    dialog.remove_button.click()
    dialog.cancel_button.click()
    QApplication.processEvents()
    assert len(w.session.settings.reference_areas) == 2
    dialog = _open(w)
    dialog.remove_button.click()
    qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not dialog.isVisible() and len(w.session.settings.reference_areas) == 2


def test_with_none_remove_is_unavailable_and_does_nothing(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path, state=WINCHESTER)
    dialog = _open(w)
    assert dialog.list.count() == 1 and dialog.list.item(0).text().startswith("No reference areas.")
    assert not dialog.remove_button.available
    said = list(w.announcer.texts)
    dialog.remove_button.click()
    assert w.announcer.texts == said and dialog.list.count() == 1
    dialog.cancel_button.click()
