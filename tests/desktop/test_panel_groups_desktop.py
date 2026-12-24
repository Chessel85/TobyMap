"""The desktop Information panel with the seven groups (P3-T4a): a group not yet filled can be opened,
and is filled when it is; Shift and a number fills its group; an item under a heading inside a group
is level 3 to screen readers (INF-10, DP135, NFR-1)."""
import pytest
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
    assert bordering.text(0) == "Bordering Switzerland, 5 items, clockwise from north" and bordering.childCount() == 5


def test_shift_3_goes_to_bordering_and_fills_it(window, qtbot):
    """On the group's heading, opened, so its count is heard first (P3-T19c, the PO's notes on checklist 6.3)."""
    window.handle(window.session.press("Shift+3", "map"))
    QApplication.processEvents()
    item = window.tree.currentItem()
    assert item is top(window, "bordering") and item.isExpanded() and item.childCount() == 5
    assert item.text(0).endswith("5 items, clockwise from north")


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
    assert item.data(0, ITEM_ID).startswith("heading:") and item.text(0).endswith("by distance")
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
    assert heading.text(0) == "Regions 2" and heading.child(1).text(0) == "Uri"
    heading.setExpanded(True)
    tree = window.tree.accessible()
    iface = tree.item_interface(heading.child(1))
    assert iface.attributes.attributeValue(QAccessible.Attribute.Level) == 3
    assert iface.parent() is tree.item_interface(heading) and tree.item_interface(heading).childCount() == 2
    window.tree.setCurrentItem(heading.child(1))
    assert window.session.panel_item == "osm:r2" and window.session.panel_group == "contains"
    window.tree.setCurrentItem(heading)
    assert window.session.selected is None    # a heading is not a feature


def test_shift_8_shows_each_bookmark_list_as_a_heading_with_its_bookmarks(window):
    """The Bookmarks group (P4-T8c): a heading for each list, its bookmarks under it, as Contains has."""
    window.session.bookmarks.add(0, "Spot", 46.9, 8.2)
    window.handle(window.session.bookmarks_changed(window.session.start()))
    window.handle(window.session.press("Shift+8", "map"))
    QApplication.processEvents()
    item = window.tree.currentItem()
    assert item is top(window, "bookmarks") and item.isExpanded()
    assert item.text(0) == "Bookmarks, 1 item, by distance"   # not a route: nearest first (P4-T17bg) and item.childCount() == 1
    heading = item.child(0)
    assert heading.text(0) == "Bookmarks, 1 item" and heading.childCount() == 1
    assert heading.child(0).text(0).startswith("Spot, ") and "north" in heading.child(0).text(0)
