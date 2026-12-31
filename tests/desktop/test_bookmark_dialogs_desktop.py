"""The bookmark manager and the bookmark list dialog on the desktop (P4-T8e; USR-3, ACC-7, DP219 point 7):
Tab order, unavailable buttons that stay in it, deleting asks, an Alt key for each button, and OK and Cancel: changes are
held until the manager's OK, and Cancel or Escape drops them (P4-T17w)."""
import json
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from desktop import dialogs, storage
from desktop.announcer import RecordingAnnouncer
from desktop.dialogs import HistoryDialog, BookmarkListDialog, BookmarkManagerDialog, BookmarkZoomDialog, ConfirmBox, InputDialog
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    session = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    b = session.bookmarks
    b.lists[0].name = "Castles"
    b.add(0, "Winchester", 51.06, -1.31)
    b.add(0, "Alpha", 51.06, -1.11)
    b.add(0, "Corfe", 50.6, -2.05)
    b.new_list("Holidays")
    b.add(1, "Rome", 41.9, 12.5)
    b.use(0)
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    w.map.setFocus()
    QApplication.processEvents()
    return w


def shown(window, cls):
    QApplication.processEvents()
    (box,) = [d for d in window.findChildren(cls) if d.isVisible()]
    return box


def manager(window):
    window.dispatch("bookmark.manager_open")
    return shown(window, BookmarkManagerDialog)


def lines(dialog):
    return [dialog.list.item(i).text() for i in range(dialog.list.count())]


def has_focus(widget) -> bool:
    """The widget has the focus, or will have it as its dialog is active (offscreen, a dialog may not be)."""
    return widget.hasFocus() or widget.window().focusWidget() is widget


def plain(button) -> str:
    """A button's words, without the "&" that marks its access letter."""
    return button.text().replace("&", "")


def alt_key(text) -> str:
    """The Alt key the label's "&" marks. Read from the text, not QKeySequence.mnemonic, which is always empty
    on macOS, where Qt turns mnemonics off."""
    match = re.search(r"&([^&])", text.replace("&&", ""))
    return f"Alt+{match.group(1).upper()}" if match else ""


def saved_lists(tmp_path) -> list[str]:
    text = storage.load_bookmarks(tmp_path)
    return [l["name"] for l in json.loads(text)["tobymap"]["lists"]] if text else []


def tab_order(dialog, widgets):
    """The widgets in the order Tab reaches them, from the first."""
    wanted, order, w = set(widgets), [], widgets[0]
    for _ in range(200):
        if w in wanted and w not in order:
            order.append(w)
        w = w.nextInFocusChain()
    return order


# The bookmark manager ---------------------------------------------------------------------------------

def test_the_manager_opens_on_the_lists_with_its_buttons_in_tab_order_and_ok_and_cancel(window):
    dialog = manager(window)
    assert lines(dialog) == ["Castles, 3 bookmarks", "Holidays, 1 bookmark"]
    assert dialog.list.currentRow() == 0 and has_focus(dialog.list)
    assert dialog.list.accessibleName() == "Bookmark lists"
    buttons = [dialog.open_button, dialog.new_button, dialog.rename_button, dialog.up_button, dialog.down_button,
               dialog.delete_button, dialog.zoom_button, dialog.save_button, dialog.open_file_button, dialog.ok_button,
               dialog.cancel_button]
    assert [plain(b) for b in buttons] == ["Open list", "New list", "Rename", "Move up", "Move down", "Delete list",
                                           "View range", "Save to a file", "Load a file", "OK", "Cancel"]
    assert tab_order(dialog, [dialog.list, dialog.route_box, *buttons]) == [dialog.list, dialog.route_box, *buttons]
    dialog.ok_button.click()
    QApplication.processEvents()
    assert not dialog.isVisible()


def test_the_route_check_box_follows_the_chosen_list_and_is_held_until_ok(window):
    dialog = manager(window)
    assert dialog.route_box.text() == "Route: the order of its bookmarks matters" and not dialog.route_box.isChecked()
    dialog.route_box.click()
    assert window.session.bookmarks.lists[0].route and lines(dialog)[0].startswith("Castles, route, ")
    dialog.list.setCurrentRow(1)
    assert not dialog.route_box.isChecked()
    dialog.list.setCurrentRow(0)
    assert dialog.route_box.isChecked()
    dialog.cancel_button.click()
    QApplication.processEvents()
    assert not window.session.bookmarks.lists[0].route


def test_the_manager_opens_saying_only_its_title_on_the_first_list(window):
    window.session.bookmarks.use(1)
    dialog = manager(window)
    assert dialog.windowTitle() == "Bookmark manager" and dialog.list.currentRow() == 0 and has_focus(dialog.list)
    assert not dialog.list.accessibleDescription()
    assert not [l for l in dialog.findChildren(QLabel) if l.isVisibleTo(dialog) and l.text()]   # no help line
    assert window.announcer.texts == []
    dialog.cancel_button.click()


def test_each_manager_button_has_its_alt_key_and_ok_is_the_default(window):
    dialog = manager(window)
    keys = [alt_key(b.text()) for b in (dialog.open_button, dialog.new_button, dialog.rename_button, dialog.up_button,
                                        dialog.down_button, dialog.delete_button, dialog.zoom_button,
                                        dialog.save_button, dialog.open_file_button)]
    assert keys == ["Alt+O", "Alt+N", "Alt+R", "Alt+U", "Alt+D", "Alt+T", "Alt+V", "Alt+S", "Alt+L"]
    assert dialog.ok_button.isDefault() and not dialog.cancel_button.isDefault()
    dialog.cancel_button.click()


def test_the_lists_are_check_boxes_and_a_change_is_written_only_by_ok(window, qtbot, tmp_path):
    dialog = manager(window)
    assert dialog.list.item(1).checkState() == Qt.CheckState.Checked
    dialog.list.item(1).setCheckState(Qt.CheckState.Unchecked)
    assert not window.session.bookmarks.lists[1].on
    assert '"on": false' not in (storage.load_bookmarks(tmp_path) or "")   # held
    assert window.announcer.texts == []   # the screen reader says the check box's state itself
    dialog.ok_button.click()
    QApplication.processEvents()
    assert '"on": false' in storage.load_bookmarks(tmp_path)


@pytest.mark.parametrize("how", ["cancel", "escape"])
def test_cancel_or_escape_in_the_manager_leaves_the_bookmarks_as_they_were(window, qtbot, tmp_path, how):
    before = window.session.bookmarks.to_text()
    dialog = manager(window)
    dialog.down_button.click()
    dialog.list.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert [l.name for l in window.session.bookmarks.lists] == ["Holidays", "Castles"]
    if how == "cancel":
        dialog.cancel_button.click()
    else:
        qtbot.keyClick(dialog.list, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not dialog.isVisible()
    assert window.session.bookmarks.to_text() == before and saved_lists(tmp_path) in ([], ["Castles", "Holidays"])


def test_move_up_is_unavailable_on_the_first_and_pressing_it_does_nothing(window):
    dialog = manager(window)
    assert not dialog.up_button.available and dialog.down_button.available
    said = list(window.announcer.texts)
    dialog.up_button.click()
    assert [l.name for l in window.session.bookmarks.lists] == ["Castles", "Holidays"] and window.announcer.texts == said
    dialog.list.setCurrentRow(1)
    assert dialog.up_button.available and not dialog.down_button.available
    dialog.cancel_button.click()


def test_move_down_keeps_the_focus_on_the_moved_list_and_says_nothing(window, tmp_path):
    dialog = manager(window)
    dialog.down_button.click()
    assert lines(dialog) == ["Holidays, 1 bookmark", "Castles, 3 bookmarks"] and dialog.list.currentRow() == 1
    assert has_focus(dialog.list) and window.announcer.texts == []
    dialog.ok_button.click()
    QApplication.processEvents()
    assert saved_lists(tmp_path) == ["Holidays", "Castles"]


def test_new_list_asks_for_a_name_and_the_focus_goes_to_the_new_line(window, tmp_path):
    dialog = manager(window)
    dialog.new_button.click()
    box = shown(window, InputDialog)
    box.field.setText("Forts")
    box.ok_button.click()
    QApplication.processEvents()
    assert lines(dialog)[-1] == "Forts, no bookmarks" and dialog.list.currentRow() == 2 and has_focus(dialog.list)
    dialog.ok_button.click()
    QApplication.processEvents()
    assert '"name": "Forts"' in storage.load_bookmarks(tmp_path)


def test_a_name_in_use_is_refused_in_the_name_box_with_its_words(window):
    dialog = manager(window)
    dialog.new_button.click()
    box = shown(window, InputDialog)
    box.field.setText("castles")
    box.ok_button.click()
    QApplication.processEvents()
    assert box.error_box is not None and "already a bookmark list called castles" in box.error_box.text()
    box.error_box.accept()
    box.cancel_button.click()
    dialog.cancel_button.click()


def test_rename_says_what_changed(window):
    dialog = manager(window)
    dialog.list.setCurrentRow(1)
    dialog.rename_button.click()
    box = shown(window, InputDialog)
    assert box.windowTitle() == "Rename the bookmark list Holidays" and box.field.text() == "Holidays"
    box.field.setText("Trips")
    box.ok_button.click()
    QApplication.processEvents()
    assert lines(dialog)[1] == "Trips, 1 bookmark" and "Renamed Holidays to Trips." in window.announcer.texts
    dialog.cancel_button.click()


def test_delete_list_asks_cancel_keeps_it_and_delete_says_so(window, tmp_path):
    dialog = manager(window)
    dialog.delete_button.click()
    box = shown(window, ConfirmBox)
    assert box.text() == "Delete the list Castles and its 3 bookmarks?" and box.defaultButton() is box.cancel_button
    box.cancel_button.click()
    QApplication.processEvents()
    assert len(lines(dialog)) == 2 and "Deleted Castles." not in window.announcer.texts and has_focus(dialog.list)
    dialog.delete_button.click()
    shown(window, ConfirmBox).ok_button.click()
    QApplication.processEvents()
    assert lines(dialog) == ["Holidays, 1 bookmark"] and "Deleted Castles." in window.announcer.texts
    dialog.ok_button.click()
    QApplication.processEvents()
    assert "Castles" not in storage.load_bookmarks(tmp_path)


def test_zoom_range_uses_the_layers_choices_and_refuses_a_minimum_over_the_maximum(window):
    dialog = manager(window)
    dialog.zoom_button.click()
    box = shown(window, BookmarkZoomDialog)
    assert box.windowTitle() == "View range of Castles"
    assert box.min_zoom.itemText(0) == "No limit" and box.max_zoom.itemText(0) == "No limit"
    box.min_zoom.setCurrentIndex(box.min_zoom.count() - 1)
    box.max_zoom.setCurrentIndex(box.max_zoom.count() - 1)   # the smallest: this list goes down (P6-T110)
    box.ok_button.click()
    QApplication.processEvents()
    assert box.isVisible() and box.message.text()   # refused, and it stays
    assert window.session.bookmarks.lists[0].max_zoom_m is None
    box.min_zoom.setCurrentIndex(0)
    box.ok_button.click()
    QApplication.processEvents()
    assert not box.isVisible() and window.session.bookmarks.lists[0].max_zoom_m is not None
    assert "view up to" in lines(dialog)[0] and any(t.startswith("View range of Castles:") for t in window.announcer.texts)
    dialog.cancel_button.click()


def test_ctrl_shift_b_opens_the_manager_from_the_map(window):
    assert window.dispatch_key("Ctrl+Shift+B", "map")
    shown(window, BookmarkManagerDialog).cancel_button.click()


# The bookmark list dialog -----------------------------------------------------------------------------

def list_dialog(window):
    dialog = manager(window)
    dialog.open_button.click()
    return dialog, shown(window, BookmarkListDialog)


def test_open_list_opens_the_list_dialog_with_its_buttons_in_tab_order_and_ok_and_cancel(window):
    manager_box, box = list_dialog(window)
    assert box.windowTitle() == "Bookmarks in Castles" and lines(box) == ["Winchester", "Alpha", "Corfe"]
    widgets = [box.list, box.up_button, box.down_button, box.target, box.copy_button, box.move_button, box.delete_button,
               box.ok_button, box.cancel_button]
    assert [plain(w) for w in widgets[1:3] + widgets[4:]] == ["Move up", "Move down", "Copy to list", "Move to list",
                                                               "Delete", "OK", "Cancel"]
    assert tab_order(box, widgets) == widgets
    assert [box.target.itemText(i) for i in range(box.target.count())] == ["Holidays"]
    assert box.target.accessibleName() == "Other list"
    box.ok_button.click()
    QApplication.processEvents()
    assert not box.isVisible() and manager_box.isVisible() and has_focus(manager_box.list)


def test_the_list_dialogs_alt_keys_and_ok_is_the_default(window):
    _manager, box = list_dialog(window)
    (label,) = [l for l in box.findChildren(QLabel) if l.buddy() is box.target]
    assert alt_key(label.text()) == "Alt+O"
    assert [alt_key(b.text()) for b in (box.copy_button, box.move_button, box.delete_button)] == \
        ["Alt+C", "Alt+M", "Alt+T"]
    assert box.ok_button.isDefault()
    box.cancel_button.click()
    _manager.cancel_button.click()


def test_enter_in_the_manager_list_is_ok_and_open_list_is_its_button(window, qtbot):   # P5-T8i, DP256
    dialog = manager(window)
    qtbot.keyClick(dialog.list, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert not dialog.isVisible()
    dialog = manager(window)
    dialog.open_button.click()
    shown(window, BookmarkListDialog).cancel_button.click()
    dialog.cancel_button.click()


def test_move_up_and_down_in_the_list_are_unavailable_at_the_ends_and_say_nothing(window, tmp_path):
    _manager, box = list_dialog(window)
    assert not box.up_button.available and box.down_button.available
    box.down_button.click()
    assert lines(box) == ["Alpha", "Winchester", "Corfe"] and box.list.currentRow() == 1 and has_focus(box.list)
    assert window.announcer.texts == []
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks] == ["Alpha", "Winchester", "Corfe"]
    box.list.setCurrentRow(2)
    assert not box.down_button.available and box.up_button.available
    box.cancel_button.click()
    _manager.cancel_button.click()


def test_copy_and_move_to_another_list_say_what_they_did_and_are_kept_by_both_oks(window, tmp_path):
    manager_box, box = list_dialog(window)
    box.list.setCurrentRow(1)
    box.copy_button.click()
    assert lines(box) == ["Winchester", "Alpha", "Corfe"]
    box.move_button.click()
    assert lines(box) == ["Winchester", "Corfe"] 
    assert window.announcer.texts[-2:] == ["Copied Alpha to Holidays", "Moved Alpha to Holidays"]
    assert [m.name for m in window.session.bookmarks.lists[1].bookmarks] == ["Rome", "Alpha_1", "Alpha"]
    box.ok_button.click()
    QApplication.processEvents()
    assert lines(manager_box) == ["Castles, 2 bookmarks", "Holidays, 3 bookmarks"]   # counted again on return
    assert "Alpha_1" not in (storage.load_bookmarks(tmp_path) or "")   # not until the manager's OK
    manager_box.ok_button.click()
    QApplication.processEvents()
    assert "Alpha_1" in storage.load_bookmarks(tmp_path)


def test_after_copy_nothing_is_read_again_and_after_move_only_the_next_bookmark(window):
    """P5-T13ad, checklist 14.8 and 14.9: after "Copied ..." NVDA read the bookmark again, as the list was made
    afresh and the focus put back on it, and NVDA reads a focus change after TobyMap's words. After Copy the focus
    stays on the button and no line is made again; after Move only the moved line is taken out, and the focus goes
    to the bookmark after it, the only thing read after "Moved ..."."""
    manager_box, box = list_dialog(window)
    box.list.setCurrentRow(1)
    before = [box.list.item(i) for i in range(box.list.count())]
    box.copy_button.setFocus()
    box.copy_button.click()
    QApplication.processEvents()
    assert has_focus(box.copy_button) and not has_focus(box.list)
    assert [box.list.item(i) for i in range(box.list.count())] == before and box.list.currentRow() == 1
    box.list.setFocus()   # Alt+M from the list
    box.move_button.click()
    QApplication.processEvents()
    assert lines(box) == ["Winchester", "Corfe"] and box.list.currentRow() == 1 and has_focus(box.list)
    assert [box.list.item(i) for i in range(box.list.count())] == [before[0], before[2]]   # not made again
    box.move_button.setFocus()   # and from its button: the focus goes to the list, on the next bookmark
    box.list.setCurrentRow(0)
    box.move_button.click()
    QApplication.processEvents()
    assert lines(box) == ["Corfe"] and box.list.currentRow() == 0 and has_focus(box.list)
    assert window.announcer.texts[-3:] == ["Copied Alpha to Holidays", "Moved Alpha to Holidays",
                                           "Moved Winchester to Holidays"]
    box.cancel_button.click()
    manager_box.cancel_button.click()


def test_the_list_dialogs_cancel_drops_its_changes(window):
    manager_box, box = list_dialog(window)
    box.move_button.click()
    box.cancel_button.click()
    QApplication.processEvents()
    assert lines(manager_box) == ["Castles, 3 bookmarks", "Holidays, 1 bookmark"]
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks] == ["Winchester", "Alpha", "Corfe"]
    manager_box.cancel_button.click()


def test_a_bookmark_moved_to_another_list_and_back_keeps_its_name(window):
    manager_box, box = list_dialog(window)
    box.move_button.click()   # Winchester to Holidays
    box.ok_button.click()
    QApplication.processEvents()
    manager_box.list.setCurrentRow(1)
    manager_box.open_button.click()
    box = shown(window, BookmarkListDialog)
    assert lines(box) == ["Rome", "Winchester"]
    box.list.setCurrentRow(1)
    box.move_button.click()   # and back
    box.ok_button.click()
    QApplication.processEvents()
    manager_box.ok_button.click()
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks] == ["Alpha", "Corfe", "Winchester"]


def test_delete_a_bookmark_asks_and_the_focus_goes_to_the_next(window, tmp_path):
    manager_box, box = list_dialog(window)
    box.list.setCurrentRow(1)
    box.delete_button.click()
    question = shown(window, ConfirmBox)
    assert question.text() == "Delete the bookmark Alpha from Castles?"
    question.cancel_button.click()
    QApplication.processEvents()
    assert lines(box) == ["Winchester", "Alpha", "Corfe"]
    box.delete_button.click()
    shown(window, ConfirmBox).ok_button.click()
    QApplication.processEvents()
    assert lines(box) == ["Winchester", "Corfe"] and box.list.currentRow() == 1 and has_focus(box.list)
    assert window.announcer.texts == []   # the list tells it
    box.ok_button.click()
    manager_box.ok_button.click()
    QApplication.processEvents()
    assert "Alpha" not in storage.load_bookmarks(tmp_path)


def test_an_empty_list_leaves_every_button_unavailable_that_needs_a_bookmark(window):
    window.session.bookmarks.new_list("Empty")
    manager_box = manager(window)
    manager_box.list.setCurrentRow(2)
    manager_box.open_button.click()
    box = shown(window, BookmarkListDialog)
    assert lines(box) == [] and box.list.accessibleDescription() == "This list has no bookmarks."
    assert not any(b.available for b in (box.up_button, box.down_button, box.copy_button, box.move_button,
                                         box.delete_button))
    box.cancel_button.click()
    manager_box.cancel_button.click()


def test_the_only_list_has_no_other_list_so_copy_and_move_are_unavailable(window):
    window.session.run("bookmark.manager_delete", index=1)
    window.session.run("bookmark.manager_delete_confirm")
    _manager, box = list_dialog(window)
    assert box.target.itemText(0) == "There is no other bookmark list"
    assert not box.copy_button.available and not box.move_button.available and box.delete_button.available
    box.cancel_button.click()
    _manager.cancel_button.click()


def test_the_list_dialog_opens_from_the_map_menu_on_the_list_used_last_and_its_ok_saves(window, tmp_path):
    window.session.bookmarks.use(1)
    window.dispatch("bookmark.list_open")
    box = shown(window, BookmarkListDialog)
    assert box.windowTitle() == "Bookmarks in Holidays" and lines(box) == ["Rome"]
    box.move_button.click()
    box.ok_button.click()
    QApplication.processEvents()
    assert saved_lists(tmp_path) == ["Castles", "Holidays"] and "Rome" in storage.load_bookmarks(tmp_path)
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks][-1] == "Rome"


def test_enter_in_the_bookmarks_list_is_ok_and_enter_on_cancel_cancels(window, qtbot):
    _manager, box = list_dialog(window)
    box.down_button.click()
    box.cancel_button.setFocus()
    qtbot.keyClick(box.cancel_button, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert not box.isVisible()
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks] == ["Winchester", "Alpha", "Corfe"]
    _manager.open_button.click()
    box = shown(window, BookmarkListDialog)
    box.down_button.click()
    qtbot.keyClick(box.list, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert not box.isVisible()
    assert [m.name for m in window.session.bookmarks.lists[0].bookmarks] == ["Alpha", "Winchester", "Corfe"]
    _manager.cancel_button.click()


# Bookmark files (P4-T9d; USR-5, DP217, DP219): the standard Save and Open boxes ----------------------

def choose_line(window, dialog, row):
    """Save to a file, then the core's four lines: the line chosen, and Save."""
    dialog.save_button.click()
    QApplication.processEvents()
    (box,) = [d for d in window.findChildren(HistoryDialog) if d.isVisible()]
    box.list.setCurrentRow(row)
    box.ok_button.click()
    QApplication.processEvents()


def test_save_to_a_file_opens_saying_only_select_on_the_first_choice_with_save_and_cancel(window):
    dialog = manager(window)
    dialog.save_button.click()
    QApplication.processEvents()
    (box,) = [d for d in window.findChildren(HistoryDialog) if d.isVisible()]
    assert box.windowTitle() == "Select" and box.list.currentRow() == 0 and has_focus(box.list)
    assert not box.list.accessibleName() and not box.list.accessibleDescription() and not box.help.isVisibleTo(box)
    assert (box.ok_button.text(), box.close_button.text()) == ("Save", "Cancel")
    box.close_button.click()
    dialog.cancel_button.click()


def save_as(window, monkeypatch, path, row):
    monkeypatch.setattr(dialogs.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    dialog = manager(window)
    choose_line(window, dialog, row)
    return dialog


@pytest.mark.parametrize("row, name, start", [(0, "castles.geojson", '{'), (1, "castles.gpx", "<?xml")])
def test_a_list_saved_as_geojson_or_gpx_is_written_as_the_cores_text_and_opens_back_as_castles_2(
        window, monkeypatch, tmp_path, row, name, start):
    path = tmp_path / name
    dialog = save_as(window, monkeypatch, path, row)
    text = path.read_bytes().decode("utf-8")
    assert text.lstrip().startswith(start) and "\r" not in text
    assert "Winchester" in text and "Corfe" in text
    assert has_focus(dialog.list)
    assert "Castles" in window.announcer.spoken[-1][0]
    monkeypatch.setattr(dialogs.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(path), "")))
    dialog.open_file_button.click()
    QApplication.processEvents()
    assert lines(dialog)[-1].startswith("Castles 2, 3 bookmarks")
    b = window.session.bookmarks
    mine, copy = b.lists[0], b.lists[-1]
    assert [m.name for m in copy.bookmarks] == [m.name for m in mine.bookmarks]
    assert has_focus(dialog.list)


def test_cancel_in_the_save_or_open_box_does_nothing(window, monkeypatch):
    spoken = len(window.announcer.spoken)
    dialog = save_as(window, monkeypatch, "", 0)
    assert len(window.announcer.spoken) == spoken and has_focus(dialog.list)
    monkeypatch.setattr(dialogs.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))
    dialog.open_file_button.click()
    QApplication.processEvents()
    assert lines(dialog) == ["Castles, 3 bookmarks", "Holidays, 1 bookmark"]
    assert len(window.announcer.spoken) == spoken and has_focus(dialog.list)


def test_a_file_that_cannot_be_written_says_so(window, monkeypatch, tmp_path):
    save_as(window, monkeypatch, tmp_path / "no folder" / "x.geojson", 0)
    assert "could not" in window.announcer.spoken[-1][0].lower()


def test_opening_a_file_that_is_not_a_bookmark_file_says_why(window, monkeypatch):
    """P4-T17n (checklist 12.5): the core's refusal is spoken, and nothing is changed."""
    dialog = manager(window)
    before = lines(dialog)
    monkeypatch.setattr(dialogs, "ask_text_file", lambda _parent, _spec: ("this is not json", "notes.txt"))
    dialog.open_file_button.click()
    QApplication.processEvents()
    assert any(t.startswith("This is not a bookmark file: ") for t in window.announcer.texts), window.announcer.texts
    assert lines(dialog) == before


def test_the_refusal_is_spoken_after_the_focus_is_back_on_the_list(window, monkeypatch):
    """P4-T17n: the screen reader stops speaking as the focus moves, so the words are said after it."""
    dialog = manager(window)
    monkeypatch.setattr(dialogs, "ask_text_file", lambda _parent, _spec: ("this is not json", "notes.txt"))
    focus_when_said = []
    real = window.announcer.speak
    monkeypatch.setattr(window.announcer, "speak", lambda text, priority="polite": (focus_when_said.append(has_focus(dialog.list)), real(text, priority)))
    dialog.open_file_button.setFocus()
    QApplication.processEvents()
    dialog.open_file_button.click()
    QApplication.processEvents()
    assert focus_when_said and all(focus_when_said)
