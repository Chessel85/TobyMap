"""P6-T26c: shape mode on the desktop (TCH-5, ACC-7): Ctrl+I on the map enters it, its Close button shows and
leaves it, its keys reach the core in place of the map's, the hide key hides the Information panel, and the
measures worked out in the background fill the panel."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from tests.desktop.test_window import make_window

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}


def _settle(qtbot, w, until):
    qtbot.waitUntil(lambda: (QApplication.processEvents(), until())[1], timeout=20000)


def test_ctrl_i_fills_the_screen_with_shape_mode_and_leaves_it(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    w.map.setMinimumSize(300, 300)   # the helper fixes its size; here it is to grow and shrink with the window
    w.map.setMaximumSize(16777215, 16777215)
    QApplication.processEvents()
    title, size = w.windowTitle(), (w.map.width(), w.map.height())
    assert w.menuBar().isVisible() and w.controls.isVisible() and not w.isFullScreen()
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    assert w.session.shape is not None
    # No title bar, menu bar, status line or buttons, over the taskbar (P6-T67).
    assert w.isFullScreen() and w.windowTitle() == "Shape mode: " + w.session.shape.area.name
    assert not w.menuBar().isVisible() and not w.controls.isVisible() and w.tree.isVisible()
    said = next(t for t in w.announcer.texts if t.startswith("Shape mode: "))
    assert f"view {w.session._shape_view_said()}." in said   # the view said is the one at the full size
    assert tuple(w.session.map_size) == (w.map.width(), w.map.height()) != size
    assert any(t.startswith("Shape mode: ") for t in w.announcer.texts)
    w.focus_region("panel")   # the panel starts with the Show group
    assert w.tree.currentItem() is w.tree.topLevelItem(0)
    assert w.tree.currentItem().text(0) == "Showing " + w.session.shape.area.name
    w.dispatch("shape.toggle")
    QApplication.processEvents()
    assert w.session.shape is None and not w.isFullScreen() and w.windowTitle() == title
    assert w.menuBar().isVisible() and w.controls.isVisible()
    assert "Left shape mode." in w.announcer.texts


def test_shape_modes_keys_and_the_hide_key(qtbot, test_pack, tmp_path):
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    qtbot.keyClick(w.map, Qt.Key.Key_PageDown)
    QApplication.processEvents()
    assert w.announcer.texts[-1].startswith("View ")
    qtbot.keyClick(w.map, Qt.Key.Key_H)
    QApplication.processEvents()
    assert not w.tree.isVisible() and not w.details.isVisible()
    assert w.announcer.texts[-1] == "Information panel hidden."
    qtbot.keyClick(w.map, Qt.Key.Key_H)
    QApplication.processEvents()
    assert w.tree.isVisible()
    # Up does not step the world in shape mode.
    lat = w.session.world.lat
    qtbot.keyClick(w.map, Qt.Key.Key_M)
    QApplication.processEvents()
    assert w.session.world.lat == lat


def test_details_is_not_there_in_shape_mode(qtbot, test_pack, tmp_path):
    # P6-T66: entered from Details, the focus goes to the map; Tab goes between the map and the panel alone.
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    w.focus_region("details")
    w.dispatch("shape.toggle")
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    assert not w.details.isVisible() and w.tree.isVisible()
    assert w.region_of(w.focusWidget()) == "map"
    w.focusNextPrevChild(True)
    assert w.region_of(w.focusWidget()) == "panel"
    w.focusNextPrevChild(True)
    assert w.region_of(w.focusWidget()) == "map"
    w.focusNextPrevChild(False)
    assert w.region_of(w.focusWidget()) == "panel"
    w.dispatch("shape.toggle")
    QApplication.processEvents()
    assert w.details.isVisible() and w.details.toPlainText() == w.session.details()


def test_measures_worked_out_in_the_background_fill_the_panel(qtbot, test_pack, tmp_path, monkeypatch):
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    assert any("Working out its shape." in t for t in w.announcer.texts)
    _settle(qtbot, w, lambda: not w.session.shape.working)
    _settle(qtbot, w, lambda: any(t.startswith("The shape of ") for t in w.announcer.texts))
    w.refresh_panel() if hasattr(w, "refresh_panel") else None
    _settle(qtbot, w, lambda: w.tree.topLevelItemCount() == 4   # Show, then Listen (P6-T67)
            and w.tree.topLevelItem(2).text(0).startswith("Measures of "))


def test_the_scan_reaches_the_sound_player(qtbot, test_pack, tmp_path):
    # P6-T27c: Down plays a row's sweep, all its notes at once for the player to start at their times; another key
    # stops it.
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    qtbot.keyClick(w.map, Qt.Key.Key_Down)
    QApplication.processEvents()
    notes = w.spatial.sweeps[-1]
    assert len(notes) >= 32 and all("at_s" in n for n in notes)
    qtbot.keyClick(w.map, Qt.Key.Key_1)
    QApplication.processEvents()
    assert w.spatial.sweeps[-1] == []


def test_the_colours_dialog_holds_changes_until_ok(qtbot, test_pack, tmp_path):
    # P6-T28 (VIS-2): T opens shape mode's colours in a box with OK and Cancel; Cancel changes nothing, and OK
    # keeps them, however close together (P6-T77).
    from desktop.dialogs import FieldsDialog

    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)

    def open_box(by_key=True):
        # The first time by T; after a dialog has closed, the offscreen test window has no focus, so by the command.
        if by_key:
            qtbot.keyClick(w.map, Qt.Key.Key_T)
        else:
            w.dispatch("shape.colours")
        QApplication.processEvents()
        _settle(qtbot, w, lambda: bool(w.findChildren(FieldsDialog)) and w.findChildren(FieldsDialog)[-1].isVisible())
        return w.findChildren(FieldsDialog)[-1]

    box = open_box()
    assert box.windowTitle() == "Shape mode colours"
    assert [box.ok_button.text(), box.cancel_button.text()] == ["OK", "Cancel"]
    colour = box.controls["shape_colour"]
    colour.setCurrentIndex(colour.findData("white"))
    box.cancel_button.click()
    QApplication.processEvents()
    assert w.session.settings["shape_colour"] == "yellow"

    box = open_box(by_key=False)
    box.controls["shape_brightness"].setValue(80)
    box.controls["shape_colour"].setCurrentIndex(box.controls["shape_colour"].findData("white"))
    box.ok_button.click()
    QApplication.processEvents()
    assert not box.isVisible()
    assert (w.session.settings["shape_colour"], w.session.settings["shape_brightness"]) == ("white", 80)

    # P6-T76: Enter on one colour in the View group opens a box with that alone.
    w.dispatch("panel.go", item="shape:view:shape_edge_colour", group="shape_view")
    _settle(qtbot, w, lambda: w.findChildren(FieldsDialog)[-1].isVisible())
    box = w.findChildren(FieldsDialog)[-1]
    assert box.windowTitle() == "Edge colour" and list(box.controls) == ["shape_edge_colour"]
    box.controls["shape_edge_colour"].setCurrentIndex(box.controls["shape_edge_colour"].findData("red"))
    box.ok_button.click()
    QApplication.processEvents()
    assert w.session.settings["shape_edge_colour"] == "red"


def test_a_drive_plays_its_beacons_on_the_driving_clock(qtbot, test_pack, tmp_path):
    # P6-T37: Space starts the drive round the edge, the driving clock sends its beats, and Space pauses it.
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:drive", group="shape_listen")
    w.dispatch("panel.go", item="shape:tree:1", group="shape_choice")
    _settle(qtbot, w, lambda: not w.session.shape.working)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    _settle(qtbot, w, lambda: len(w.spatial.tones_set or []) >= 3)
    assert all([p["sound"] for p in t["placed"]] == ["beacon_north"] for t in w.spatial.tones_set)
    assert w.spatial.hum_now is None   # the beacons are heard alone (P6-T40)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    QApplication.processEvents()
    assert w.announcer.texts[-1] == "Stopped." and w.spatial.hum_now is None
    assert w.session.drive_due() is None and w.spatial.tones_set[-1]["placed"] == []


def test_tracing_the_edge_plays_its_tone(qtbot, test_pack, tmp_path):
    # P6-T51: on the driving clock, one tone that glides; Ctrl+Space pauses, and Space while it goes stops it (P6-T52).
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:trace", group="shape_listen")
    w.dispatch("panel.go", item="shape:tree:1", group="shape_choice")
    _settle(qtbot, w, lambda: not w.session.shape.working)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    _settle(qtbot, w, lambda: len(w.spatial.tones_set or []) >= 4)
    assert all([p["sound"] for p in t["placed"]] == ["trace_edge"] for t in w.spatial.tones_set)
    qtbot.keyClick(w.map, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    assert w.announcer.texts[-1] == "Paused." and w.session.drive_due() is None and w.spatial.tones_set[-1]["placed"] == []
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    QApplication.processEvents()
    assert w.announcer.texts[-1] == "Stopped." and w.session.drive_due() is None


def test_left_and_right_steer_while_they_are_held(qtbot, test_pack, tmp_path):
    # P6-T40: following a beacon, a key down turns the wheel and the key up lets it go.
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:follow", group="shape_listen")
    w.dispatch("panel.go", item="shape:tree:1", group="shape_choice")
    _settle(qtbot, w, lambda: not w.session.shape.working)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    _settle(qtbot, w, lambda: len(w.spatial.tones_set or []) >= 2)
    drive = w.session.shape.drive
    qtbot.keyPress(w.map, Qt.Key.Key_Right)
    assert drive.steer == 1
    _settle(qtbot, w, lambda: drive.car.lock == 1.0)
    qtbot.keyRelease(w.map, Qt.Key.Key_Right)
    assert drive.steer == 0
    _settle(qtbot, w, lambda: drive.car.lock == 0.0)
    qtbot.keyPress(w.map, Qt.Key.Key_Left)
    assert drive.steer == -1
    qtbot.keyRelease(w.map, Qt.Key.Key_Left)
    qtbot.keyClick(w.map, Qt.Key.Key_Space)


def test_the_time_to_go_round_goes_up_and_down_by_ten_or_is_typed(qtbot, test_pack, tmp_path):
    # P6-T43: the time dialog's number box.
    from desktop.dialogs import FieldsDialog

    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:follow", group="shape_listen")
    w.dispatch("panel.go", item="shape:listen:time", group="shape_listen")
    _settle(qtbot, w, lambda: bool(w.findChildren(FieldsDialog)) and w.findChildren(FieldsDialog)[-1].isVisible())
    box = w.findChildren(FieldsDialog)[-1]
    time = box.controls["shape_follow_lap_s"]
    assert time.value() == 150
    qtbot.keyClick(time, Qt.Key.Key_Up)
    assert time.value() == 160
    qtbot.keyClick(time, Qt.Key.Key_Down)
    qtbot.keyClick(time, Qt.Key.Key_Down)
    assert time.value() == 140
    time.selectAll()
    qtbot.keyClicks(time, "175")
    box.ok_button.click()
    QApplication.processEvents()
    assert w.session.settings["shape_follow_lap_s"] == 175


def test_roaming_with_the_number_pad_and_a_held_arrow(qtbot, test_pack, tmp_path):
    # P6-T45: the number pad's digits are told from the number row's, and a held arrow goes on moving.
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent

    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:roam", group="shape_listen")
    assert w.session._shape_roam_cell() == (0, 0)
    for _ in range(4):
        qtbot.keyClick(w.map, Qt.Key.Key_3, Qt.KeyboardModifier.KeypadModifier)
    assert w.session._shape_roam_cell() == (4, 4) and len(w.spatial.sweeps[-1]) == 1
    # Held, the hold clock moves it, not the system's repeats, until it is let go (P6-T47).
    def left(kind, repeat=False):
        QApplication.sendEvent(w.map, QKeyEvent(kind, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier, "", repeat))

    left(QEvent.Type.KeyPress)
    left(QEvent.Type.KeyPress, True)
    qtbot.waitUntil(lambda: w.session._shape_roam_cell()[0] <= 1, timeout=3000)
    left(QEvent.Type.KeyRelease)
    assert w.session.hold_due() is None
    stopped = w.session._shape_roam_cell()
    qtbot.wait(300)
    assert w.session._shape_roam_cell() == stopped and stopped[1] == 4
    qtbot.keyClick(w.map, Qt.Key.Key_1)   # the number row still says a measure
    assert w.announcer.texts[-1] == w.session.shape.described[0]["words"]


def test_the_roaming_pulse_goes_on_as_the_mixers_beat(qtbot, test_pack, tmp_path):
    # P6-T46: the pulse is the player's one beat, so it goes on between keys, and Space stops it.
    w = make_window(qtbot, test_pack, tmp_path, state=KENT)
    qtbot.keyClick(w.map, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    _settle(qtbot, w, lambda: w.session.shape is not None and not w.session.shape.working)
    w.dispatch("panel.go", item="shape:listen:roam", group="shape_listen")
    w.dispatch("shape.drive_set_apply", values={"shape_roam_sound": "pulse"})
    qtbot.keyClick(w.map, Qt.Key.Key_Right)
    placed, interval_s = w.spatial.beat_now
    assert placed["sound"] in ("scan_land", "scan_outside") and 0.1 <= interval_s <= 0.5
    assert not w.spatial.beats_once
    qtbot.keyClick(w.map, Qt.Key.Key_Up)   # the top: the blocked sound in place of one pulse (P6-T49)
    assert [p["sound"] for p in w.spatial.beats_once] == ["blocked"] and w.spatial.beat_now is not None
    qtbot.keyClick(w.map, Qt.Key.Key_Space)
    assert w.spatial.beat_now is None and w.announcer.texts[-1] == "Stopped."
