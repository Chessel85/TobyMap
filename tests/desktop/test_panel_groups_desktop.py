"""The desktop Information panel with the seven groups (P3-T4a): a group not yet filled can be opened,
and is filled when it is; Shift and a number fills its group; an item under a heading inside a group
is level 3 to screen readers (INF-10, DP135, NFR-1)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import QApplication

from desktop.window import ITEM_ID
from tests.desktop.test_window import make_window

SWITZERLAND = {"lat": 46.8, "lon": 8.2, "zoom_m": 100000, "step_m": 1000}


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    return make_window(qtbot, test_pack, tmp_path, state=SWITZERLAND)


def top(window, gid):
    return next(window.tree.topLevelItem(i) for i in range(window.tree.topLevelItemCount())
                if window.tree.topLevelItem(i).data(0, ITEM_ID) == f"group:{gid}")


def test_the_panel_has_eight_groups_and_a_closed_one_can_be_opened(window):
    assert window.tree.topLevelItemCount() == 8
    bordering = top(window, "bordering")
    assert bordering.text(0) == "Bordering Switzerland" and bordering.childCount() == 0
    state = window.tree.accessible().item_interface(bordering).state()
    assert state.expandable and state.collapsed     # NVDA says "collapsed", so Right is worth pressing


def test_opening_a_group_fills_it(window):
    bordering = top(window, "bordering")
    bordering.setExpanded(True)
    QApplication.processEvents()
    assert bordering.text(0) == "Bordering Switzerland, 5 items, by distance" and bordering.childCount() == 5


def test_shift_3_goes_to_bordering_and_fills_it(window, qtbot):
    """On the group's heading, opened, so its count is heard first (P3-T19c, the PO's notes on checklist 6.3)."""
    window.handle(window.session.press("Shift+3", "map"))
    QApplication.processEvents()
    item = window.tree.currentItem()
    assert item is top(window, "bordering") and item.isExpanded() and item.childCount() == 5
    assert item.text(0).endswith("5 items, by distance")


def test_ctrl_s_in_a_subgroup_sorts_it_and_goes_to_its_heading(qtbot, test_pack, tmp_path):
    """DP338: the focus goes from the item to its subgroup's heading, which says the order."""
    window = make_window(qtbot, test_pack, tmp_path, state={"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000})
    contains = top(window, "contains")
    contains.setExpanded(True)
    QApplication.processEvents()
    heading = next(contains.child(k) for k in range(contains.childCount()) if contains.child(k).childCount())
    heading.setExpanded(True)
    window.tree.setCurrentItem(heading.child(0))
    window.handle(window.session.press("Ctrl+S", "panel"))
    QApplication.processEvents()
    item = window.tree.currentItem()
    assert item.data(0, ITEM_ID).startswith("heading:") and item.text(0).endswith("clockwise from north")
    assert item.parent() is top(window, "contains")


def test_an_item_under_a_heading_is_level_3(window, monkeypatch):
    """Contains will list types, then their features (P3-T4b): the tree shows any depth, with its level."""
    from mapcore import panel as panel_table

    def contains(current, heading):
        regions = [panel_table.item("osm:r1", "Bern", "Bern", 1.0, 0.0), panel_table.item("osm:r2", "Uri", "Uri", 2.0, 1.0)]
        return [panel_table.heading("regions", "Regions 2", regions)], ""

    monkeypatch.setattr(window.session, "_group_contains", contains)
    group = top(window, "contains")
    group.setExpanded(True)
    QApplication.processEvents()
    heading = group.child(0)
    assert heading.text(0) == "Regions 2, by distance" and heading.child(1).text(0) == "Uri"
    heading.setExpanded(True)
    tree = window.tree.accessible()
    iface = tree.item_interface(heading.child(1))
    assert iface.attributes.attributeValue(QAccessible.Attribute.Level) == 3
    assert iface.parent() is tree.item_interface(heading) and tree.item_interface(heading).childCount() == 2
    window.tree.setCurrentItem(heading.child(1))
    assert window.session.panel_item == "osm:r2" and window.session.panel_group == "contains"


def test_shift_8_shows_each_bookmark_list_as_a_heading_with_its_bookmarks(window):
    """The Bookmarks group (P4-T8c): a heading for each list, its bookmarks under it, as Contains has."""
    window.session.bookmarks.add(0, "Spot", 46.9, 8.2)
    window.handle(window.session.bookmarks_changed(window.session.start()))
    window.handle(window.session.press("Shift+8", "map"))
    QApplication.processEvents()
    item = window.tree.currentItem()
    assert item is top(window, "bookmarks") and item.isExpanded()
    assert item.text(0) == "Bookmarks, 1 item" and item.childCount() == 1   # the lists have the orders (P6-T105)
    heading = item.child(0)
    assert heading.text(0) == "Bookmarks, 1 item, by distance" and heading.childCount() == 1
    assert heading.child(0).text(0).startswith("Spot, ") and "north" in heading.child(0).text(0)


def double_click(window, qtbot, item):
    where = window.tree.visualItemRect(item).center()
    qtbot.mouseClick(window.tree.viewport(), Qt.MouseButton.LeftButton, pos=where)
    qtbot.mouseDClick(window.tree.viewport(), Qt.MouseButton.LeftButton, pos=where)
    QApplication.processEvents()


def test_enter_never_opens_a_group_and_a_double_click_does(window, qtbot):
    """P6-T83: Right and Left open and close; Enter only activates. Touch has no arrow keys, so a double tap opens."""
    bordering = top(window, "bordering")
    window.tree.setCurrentItem(bordering)
    at = (window.session.world.lat, window.session.world.lon)
    window.handle(window.session.press("Enter", "panel"))
    assert not bordering.isExpanded()
    for is_open in (True, False):
        double_click(window, qtbot, bordering)
        assert bordering.isExpanded() is is_open and window.tree.currentItem() is bordering
    assert bordering.childCount() == 5 and (window.session.world.lat, window.session.world.lon) == at


def test_a_click_highlights_and_a_double_click_activates(window, qtbot):
    """P6-T83: as in any Windows tree. A double click activates an item, and opens one that only opens."""
    nearby = top(window, "nearby")
    nearby.setExpanded(True)
    item = nearby.child(0)
    name, at = item.data(0, ITEM_ID), (window.session.world.lat, window.session.world.lon)
    qtbot.mouseClick(window.tree.viewport(), Qt.MouseButton.LeftButton, pos=window.tree.visualItemRect(item).center())
    assert window.tree.currentItem() is item and (window.session.world.lat, window.session.world.lon) == at
    double_click(window, qtbot, item)
    assert window.session.current_feature.id == name
    was = nearby.isExpanded()
    double_click(window, qtbot, nearby)
    assert nearby.isExpanded() is not was


def test_the_active_item_is_bold_and_the_highlight_is_not(window):
    within = top(window, "within")
    bold = [within.child(k).text(0) for k in range(within.childCount()) if within.child(k).font(0).bold()]
    assert len(bold) == 1 and bold[0].startswith("Active, ")
    window.tree.setCurrentItem(top(window, "nearby"))
    assert not top(window, "nearby").font(0).bold()


def test_the_highlight_is_plain_to_see_with_the_focus_and_without(window):
    """P6-T83: Windows 11's own is a grey hardly darker than the background."""
    from PySide6.QtGui import QPalette

    tree = window.tree
    window.show()
    item = top(window, "nearby")
    tree.setCurrentItem(item)
    want = tree.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight).name()
    for focused in (True, False):
        (tree if focused else window.map).setFocus()
        QApplication.processEvents()
        row, image = tree.visualItemRect(item), tree.viewport().grab().toImage()
        assert image.pixelColor(row.left() + 1, row.center().y()).name() == want
        assert (image.pixelColor(row.right() - 6, row.center().y()).name() == want) is focused   # filled, or only framed


def test_a_long_subgroup_is_filled_when_opened_and_closed_by_a_move(qtbot, test_pack, tmp_path, replace_in_core):
    """P6-T104: the core says which subgroups are open, and the tree follows it."""
    replace_in_core("LONG", 0)
    window = make_window(qtbot, test_pack, tmp_path, state={"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000})
    contains = top(window, "contains")
    contains.setExpanded(True)
    QApplication.processEvents()
    heading = contains.child(0)
    assert heading.childCount() == 0 and not heading.isExpanded()
    assert window.tree.accessible().item_interface(contains).child(0).state().collapsed   # NVDA says "collapsed"
    heading.setExpanded(True)
    QApplication.processEvents()
    assert contains.child(0).childCount() and contains.child(0).isExpanded()
    current = window.session.current_feature.id
    window.session.world.lat += 0.01
    window.session.set_current_feature(current)
    window._fill_tree()
    assert not contains.child(0).isExpanded() and contains.child(0).childCount() == 0
