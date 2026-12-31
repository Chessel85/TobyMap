"""What the desktop window tells screen readers, from the PO's NVDA test of spike S5.

* The map is a pane named after the place under the centre, so NVDA says
  "United Kingdom" when Tab arrives, not "Map grouping".
* The tree's accessible items stay right after a group is closed. Qt 6.12
  left closed groups' children in place, so NVDA stayed silent.

Qt only keeps its accessible items up to date while accessibility is active,
so these tests switch it on, and off again afterwards. No screen reader is
contacted.
"""
import pytest
from PySide6.QtGui import QAccessible
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from desktop.announcer import RecordingAnnouncer
from desktop.sounds import RecordingSounds
from desktop.window import MainWindow
from mapcore.session import MapSession


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    QAccessible.setActive(True)
    session = MapSession(packs=[test_pack], saved_state={"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000})
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    # The map's size as on Windows, so Nearby, which matches the map window, finds the same
    # places on a Mac, whose fonts make the status line and buttons under the map a different size.
    w.map.setFixedSize(906, 727)
    w.show()
    qtbot.waitExposed(w)
    yield w
    QAccessible.setActive(False)


def names(widget):
    iface = QAccessible.queryAccessibleInterface(widget)
    return [iface.child(i).text(QAccessible.Text.Name) for i in range(iface.childCount())]


def focus_name(widget):
    child = QAccessible.queryAccessibleInterface(widget).focusChild()
    return child.text(QAccessible.Text.Name) if child else None


def test_map_is_a_pane_named_after_the_place(window):
    iface = QAccessible.queryAccessibleInterface(window.map)
    assert iface.role() == QAccessible.Role.Pane
    assert iface.text(QAccessible.Text.Name) == "Kent, England, United Kingdom. Press F1 for keys."   # the start (P2-T17d)


def test_map_name_changes_only_while_it_does_not_have_focus(window, qtbot):
    window.map.setFocus()
    QApplication.processEvents()
    window.dispatch("move.south")
    assert window.map.accessibleName() == "Kent, England, United Kingdom. Press F1 for keys."  # unchanged while focused
    window.focus_region("panel")
    QApplication.processEvents()
    assert window.map.accessibleName() == "North Atlantic Ocean"           # updated on leaving


def test_tree_items_are_nested_in_their_groups(window):
    """NVDA counts the tree items above an item for its level (DP135), so a group's
    items must be its children, not the tree's."""
    tree = window.tree
    tree.topLevelItem(0).setExpanded(True)
    QApplication.processEvents()
    assert names(tree)[:2] == ["Within: Kent, 3 items, smallest first", "Nearby, 5 items, by distance"]   # with the count (P2-T17k)
    within = QAccessible.queryAccessibleInterface(tree).child(0)
    kent = within.child(0)
    assert within.role() == QAccessible.Role.TreeItem
    assert [within.child(i).text(QAccessible.Text.Name).removeprefix("Active, ").split(",")[0] for i in range(within.childCount())][:3] == \
        ["Kent", "England", "United Kingdom"]
    assert kent.parent().text(QAccessible.Text.Name) == "Within: Kent, 3 items, smallest first"
    assert kent.parent().parent().role() == QAccessible.Role.Tree
    assert within.state().expanded and not kent.state().expandable


def test_tree_focus_is_the_current_item_at_any_level(window):
    tree = window.tree
    tree.setFocus()
    tree.setCurrentItem(tree.topLevelItem(0).child(1))
    QApplication.processEvents()
    assert focus_name(tree) == "England, centre 170 kilometres west"
    tree.setCurrentItem(tree.topLevelItem(1))
    QApplication.processEvents()
    assert focus_name(tree) == "Nearby, 5 items, by distance"


def test_tree_items_are_right_after_a_group_is_closed(window):
    tree = window.tree
    tree.setFocus()
    tree.setCurrentItem(tree.topLevelItem(1))
    within = tree.topLevelItem(0)
    within.setExpanded(True)
    QApplication.processEvents()
    group = QAccessible.queryAccessibleInterface(tree).child(0)
    assert group.childCount() == within.childCount() > 0
    within.setExpanded(False)
    QApplication.processEvents()
    assert group.childCount() == 0
    assert group.state().collapsed
    assert focus_name(tree) == "Nearby, 5 items, by distance"


def test_alt_letters_open_the_menus(window):
    texts = [a.text() for a in window.menuBar().actions()]
    assert texts == ["&Map", "&Navigation", "&Jump", "&Orientation aids", "&Tools", "&Speech", "&Help"]


def open_layers(window):
    from desktop.dialogs import LayersDialog

    window.dispatch("layers.open")
    QApplication.processEvents()
    (dialog,) = [d for d in window.findChildren(LayersDialog) if d.isVisible()]
    return dialog


def test_the_layers_list_is_nested_and_its_layers_are_check_boxes(window):
    """P2-T18b: the layers list is the Information panel's kind of tree, so each layer is its
    group's child, and says whether it is ticked."""
    dialog = open_layers(window)
    tree = QAccessible.queryAccessibleInterface(dialog.tree)
    boundaries = tree.child(0)
    assert boundaries.text(QAccessible.Text.Name) == "Boundaries"
    countries = boundaries.child(0)
    assert countries.text(QAccessible.Text.Name) == "Countries"
    assert countries.state().checkable and countries.state().checked
    assert boundaries.state().checkable and boundaries.state().checked   # the group's own box (P6-T84)
    dialog.items["countries"].setCheckState(0, Qt.CheckState.Unchecked)
    assert not countries.state().checked
    dialog.reject()


def test_the_layers_list_reads_the_right_layer_after_a_group_is_closed(window, qtbot):
    """P2-T18b, desktop checklist 8.1: with Boundaries closed, Qt's own tree gave a blank line,
    and with Water closed too, silence, as it numbered the rows as if every group were open."""
    dialog = open_layers(window)
    tree = dialog.tree
    tree.setFocus()
    boundaries, water = tree.topLevelItem(0), tree.topLevelItem(1)
    tree.setCurrentItem(boundaries)
    boundaries.setExpanded(False)
    QApplication.processEvents()
    assert QAccessible.queryAccessibleInterface(tree).child(0).childCount() == 0
    qtbot.keyClick(tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    assert focus_name(tree) == "Water"
    water.setExpanded(False)
    qtbot.keyClick(tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    assert focus_name(tree) == tree.topLevelItem(2).text(0)
    qtbot.keyClick(tree, Qt.Key.Key_Up)
    qtbot.keyClick(tree, Qt.Key.Key_Right)
    qtbot.keyClick(tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    assert focus_name(tree) == water.child(0).text(0)
    dialog.reject()


def test_information_panel_items_are_not_check_boxes(window):
    within = QAccessible.queryAccessibleInterface(window.tree).child(0)
    window.tree.topLevelItem(0).setExpanded(True)
    assert not within.state().checkable and not within.child(0).state().checkable


def test_a_group_switched_off_makes_its_layers_unavailable_yet_the_arrows_reach_them(window, qtbot):
    """P6-T84: Space on a group's heading clears its box; its layers keep theirs, cannot be ticked, and are said
    to be unavailable, and their Settings button is too."""
    dialog = open_layers(window)
    tree = dialog.tree
    tree.setFocus()
    heading, regions = tree.topLevelItem(0), dialog.items["regions"]
    regions.setCheckState(0, Qt.CheckState.Unchecked)
    tree.setCurrentItem(heading)
    qtbot.keyClick(tree, Qt.Key.Key_Space)
    group = QAccessible.queryAccessibleInterface(tree).child(0)
    assert not group.state().checked and not group.state().disabled
    assert group.child(0).state().disabled and group.child(0).state().checked
    qtbot.keyClick(tree, Qt.Key.Key_Down)
    QApplication.processEvents()
    assert focus_name(tree) == "Countries" and not dialog.settings_button.available
    qtbot.keyClick(tree, Qt.Key.Key_Space)
    assert dialog.items["countries"].checkState(0) == Qt.CheckState.Checked
    assert dialog.changes() == [("group:Boundaries", {"on": False}), ("regions", {"on": False})]
    qtbot.keyClick(tree, Qt.Key.Key_Up)
    qtbot.keyClick(tree, Qt.Key.Key_Space)
    assert not group.child(0).state().disabled
    qtbot.keyClick(tree, Qt.Key.Key_Down)
    assert dialog.settings_button.available
    qtbot.keyClick(tree, Qt.Key.Key_Space)
    assert dialog.items["countries"].checkState(0) == Qt.CheckState.Unchecked
    dialog.reject()


def test_a_bookmark_list_in_the_layers_list_is_switched_and_has_only_a_scale_range(window):
    from desktop.dialogs import LayerSettingsDialog

    dialog = open_layers(window)
    item = dialog.items["bookmark_list:0"]
    assert item.parent() is dialog.group_items["bookmarks"] and item.text(0) == "Bookmarks"
    box = LayerSettingsDialog(dialog, dialog.layers["bookmark_list:0"], dialog.dialog, None)
    assert set(box.values()) == {"min_zoom_m", "max_zoom_m"} and box.crossing.isHidden()
    item.setCheckState(0, Qt.CheckState.Unchecked)
    dialog.ok_button.click()
    QApplication.processEvents()
    assert not window.session.bookmarks.lists[0].on
