"""P4-T17ba2: the report dialog on the desktop (INF-10, DP227, ACC-7)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import mapcore.report as report_mod
import mapcore.session as session_mod
from desktop.announcer import RecordingAnnouncer
from desktop.dialogs import ReportDialog
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore import panel as panel_table
from mapcore.report import is_report_line
from mapcore.session import MapSession

ATLANTIC = "vliz:goas:north-atlantic-ocean"
AZORES = {"lat": 38.5, "lon": -28.0, "zoom_m": 1000000, "step_m": 25000}


@pytest.fixture
def window(qtbot, test_pack, tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "PANEL_FIRST", 5)
    monkeypatch.setattr(report_mod, "PANEL_FIRST", 5)
    session = MapSession(packs=[test_pack], saved_state=dict(AZORES))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    session.set_current_feature(ATLANTIC)
    return w


def open_box(window, qtbot) -> ReportDialog:
    s = window.session
    group = next(g for g in s.panel(open={"bordering"}) if g["id"] == "bordering")
    countries = next(i for i in group["items"] if i["id"] == panel_table.HEADING_PREFIX + "shores:countries")
    last = countries["children"][-1]
    assert is_report_line(last["id"])
    window.handle(s.run("panel.go", item=last["id"]))
    QApplication.processEvents()
    (box,) = [d for d in window.findChildren(ReportDialog) if d.isVisible()]
    return box


def test_it_opens_with_the_rows_in_view_and_the_place(window, qtbot):
    box = open_box(window, qtbot)
    assert box.list.hasFocus() and box.close_button.text() == "Close"
    assert box.model.rowCount() > 5
    assert box.place.text() == f"1 of {box.model.rowCount():,}"
    assert " of " in box.shown.text() and box.model.index(0).data()


def test_only_the_rows_in_view_are_asked_for(window, qtbot):
    box = open_box(window, qtbot)
    asked = []
    inner = box.model._rows
    box.model._rows = lambda start, count: asked.append((start, count)) or inner(start, count)
    box.model.reset(box.model.rowCount())
    box.model.index(30).data()
    assert asked == [(25, 25)]


def test_the_place_follows_the_chosen_row(window, qtbot):
    box = open_box(window, qtbot)
    qtbot.keyClick(box.list, Qt.Key.Key_Down)
    assert box.place.text().startswith("2 of ")


def test_the_filter_narrows_the_list_and_the_sort_changes_it(window, qtbot):
    box = open_box(window, qtbot)
    before = box.model.rowCount()
    qtbot.keyClicks(box.filter, "zzzz")
    qtbot.waitUntil(lambda: box.model.rowCount() < before, timeout=5000)
    assert box.model.rowCount() == 0 and box.place.text() == ""
    box.filter.clear()
    qtbot.waitUntil(lambda: box.model.rowCount() == before, timeout=5000)
    box.sort.setCurrentIndex(box.sort.findData("bearing"))
    assert window.session._reports.report.sort == "bearing"


def test_enter_goes_to_the_row_and_closes(window, qtbot):
    box = open_box(window, qtbot)
    qtbot.keyClick(box.list, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert not box.isVisible() and window.session._reports.report is None


def test_close_lets_the_report_go(window, qtbot):
    box = open_box(window, qtbot)
    qtbot.mouseClick(box.close_button, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert not box.isVisible() and window.session._reports.report is None
