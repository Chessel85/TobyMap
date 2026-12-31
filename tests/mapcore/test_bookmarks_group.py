"""The Bookmarks group of the Information panel (P4-T8c; USR-3, DP219, INF-10): Shift+8, a heading for each
bookmark list with its count, each bookmark with its distance and direction, Enter, Space, Shift+M and Ctrl+S."""
import pytest

from mapcore.commands import registry
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    yield s
    s.store.close()


def said(r) -> str:
    return " ".join(a["text"] for a in r.announcements)


def group(s):
    return next(g for g in s.panel(open={"bookmarks"}) if g["id"] == "bookmarks")


def lists_of(g):
    return {i["label"].split(", ")[0]: [c["label"] for c in i["children"]] for i in g["items"]}


def stocked(s):
    """Castles (Zeta north, Alpha east, here) and Holidays (one), the way the dialog makes them."""
    b = s.bookmarks
    b.lists[0].name = "Castles"
    b.add(0, "Zeta", 51.16, -1.31)
    b.add(0, "Alpha", 51.06, -1.11)
    b.add(0, "Here", 51.06, -1.31)
    b.new_list("Holidays")
    b.add(1, "Rome", 41.9, 12.5)
    s.bookmarks_changed(s.start())


# The key and the group ----------------------------------------------------------------------------

def test_shift_8_goes_to_the_bookmarks_group(s):
    assert registry.panel_groups()[-1] == "bookmarks"
    assert registry.default_key("panel.bookmarks") == "Shift+8"
    r = s.press("Shift+8", "map")
    assert r.focus == {"region": "panel", "group": "bookmarks", "heading": True}


def test_the_group_is_filled_only_when_open(s):
    closed = next(g for g in s.panel(open=set()) if g["id"] == "bookmarks")
    assert closed["filled"] is False and closed["label"] == "Bookmarks"


# Headings and items -----------------------------------------------------------------------------

def test_each_list_is_a_heading_with_its_count_and_its_bookmarks(s):
    stocked(s)
    g = group(s)
    assert g["label"] == "Bookmarks, 2 items"   # each list has its own order (P6-T105)
    assert [i["label"] for i in g["items"]] == ["Castles, 3 items, by distance", "Holidays, 1 item, by distance"]
    assert all(i["id"].startswith("heading:") for i in g["items"])
    castles = lists_of(g)["Castles"]
    assert castles[0] == "Here, here"   # nearest first
    assert castles[1].startswith("Zeta, ") and "north" in castles[1]
    assert castles[2].startswith("Alpha, ") and "east" in castles[2]
    assert lists_of(g)["Holidays"][0].startswith("Rome, ") and "kilometres" in lists_of(g)["Holidays"][0]


def test_a_list_with_nothing_in_it_says_no_items(s):
    stocked(s)
    s.bookmarks.new_list("Empty")
    s.bookmarks_changed(s.start())
    assert "Empty, no items" in [i["label"] for i in group(s)["items"]]   # and no order


def test_a_list_switched_off_is_not_shown(s):
    stocked(s)
    s.bookmarks.set_on(1, False)
    s.bookmarks_changed(s.start())
    g = group(s)
    assert [i["label"] for i in g["items"]] == ["Castles, 3 items, by distance"]
    assert g["label"].startswith("Bookmarks, 1 item")


def test_the_empty_group_says_how_to_make_a_bookmark(s):
    g = group(s)
    assert g["label"] == "Bookmarks, no items" and g["items"] == []
    assert g["empty"] == "No bookmarks. Press Ctrl+Enter to make one."


def test_the_group_is_filled_again_when_bookmarks_change(s):
    assert group(s)["items"] == []
    s.run("bookmark.open")
    s.run("bookmark.add", text="Spot", list=0)
    assert [i["label"] for i in group(s)["items"]] == ["Bookmarks, 1 item, by distance"]
    assert lists_of(group(s))["Bookmarks"] == ["Spot, here"]


# The keys on an item ----------------------------------------------------------------------------

def test_enter_goes_to_the_bookmark(s):
    stocked(s)
    item = next(c for c in group(s)["items"][1]["children"])
    r = s.run("panel.go", item=item["id"], group="bookmarks")
    assert said(r).startswith("Rome. ")
    assert round(s.world.lat, 1) == 41.9 and round(s.world.lon, 1) == 12.5
    assert r.focus == {"region": "panel", "group": "bookmarks", "heading": True,
                  "item": "heading:bookmarks:1"}   # the list's own heading (P4-T17u)


def test_enter_on_a_list_heading_does_nothing(s):
    stocked(s)
    heading = group(s)["items"][0]
    r = s.run("panel.go", item=heading["id"], group="bookmarks")
    assert not r.announcements and s.world.lon == pytest.approx(-1.31)


def test_space_hears_its_direction(s):
    stocked(s)
    item = group(s)["items"][0]["children"][2]   # Alpha, east
    r = s.run("panel.hear", item=item["id"], group="bookmarks")
    assert r.sounds and r.voice and "Alpha" in r.voice["text"]


def test_shift_m_measures_to_it_without_moving(s):
    stocked(s)
    group(s)
    zeta = group(s)["items"][0]["children"][1]
    r = s.run("measure.to", item=zeta["id"], group="bookmarks")
    assert said(r).startswith("Zeta, ") and "north" in said(r)
    here = group(s)["items"][0]["children"][0]
    assert said(s.run("measure.to", item=here["id"], group="bookmarks")) == "Here, here"
    assert s.world.lon == pytest.approx(-1.31) and s.world.lat == pytest.approx(51.06)


# Ctrl+S ---------------------------------------------------------------------------------------

def sort_to(s, n):
    s.run("panel.select", item="heading:bookmarks:0", group="bookmarks")   # Castles alone
    for _ in range(n):
        s.run("panel.sort")


def order(s, n=0):
    """A list's heading, which says its order (P6-T105)."""
    return group(s)["items"][n]["label"]


def names(s):
    return [[c["name"] for c in i["children"]] for i in group(s)["items"]]


def test_ctrl_s_cycles_distance_bearing_name_when_no_list_is_a_route(s):
    stocked(s)
    assert names(s)[0] == ["Here", "Zeta", "Alpha"] and order(s).endswith("by distance")
    sort_to(s, 1)
    assert names(s)[0].index("Zeta") < names(s)[0].index("Alpha")   # north, then east
    assert order(s).endswith("clockwise from north")
    sort_to(s, 1)
    assert names(s)[0] == ["Alpha", "Here", "Zeta"] and order(s).endswith("by name")
    sort_to(s, 1)
    assert names(s)[0] == ["Here", "Zeta", "Alpha"] and order(s).endswith("by distance")
    assert [i["label"] for i in group(s)["items"]] == ["Castles, 3 items, by distance", "Holidays, 1 item, by distance"]   # the lists stay


# Routes (P4-T17bg, DP236) ---------------------------------------------------------------------------------

def test_a_route_list_starts_in_its_own_order_with_each_stop_numbered(s):
    stocked(s)
    s.bookmarks.set_route(0, True)
    s.bookmarks_changed(s.start())
    g = group(s)
    labels = lists_of(g)["Castles"]
    assert labels[0].startswith("1 of 3, Zeta, ") and "north" in labels[0]
    assert labels[1].startswith("2 of 3, Alpha, ") and "east" in labels[1]
    assert labels[2] == "3 of 3, Here, here"
    assert lists_of(g)["Holidays"][0].startswith("Rome, ")   # another list: no number
    assert order(s) == "Castles, 3 items, in route order"
    assert g["items"][1]["label"] == "Holidays, 1 item, by distance"


def test_ctrl_s_adds_route_order_to_the_sorts_while_a_list_is_a_route(s):
    stocked(s)
    s.bookmarks.set_route(0, True)
    s.bookmarks_changed(s.start())
    sort_to(s, 1)   # route order, then by name
    assert names(s)[0] == ["Alpha", "Here", "Zeta"] and order(s).endswith("by name")
    sort_to(s, 3)   # name, distance, bearing, and round to route order
    assert names(s)[0] == ["Zeta", "Alpha", "Here"] and order(s).endswith("in route order")


def test_a_numbered_stop_keeps_its_number_when_sorted(s):
    stocked(s)
    s.bookmarks.set_route(0, True)
    s.bookmarks_changed(s.start())
    sort_to(s, 1)
    assert lists_of(group(s))["Castles"][0].startswith("2 of 3, Alpha, ")


def test_the_route_mark_is_dropped_when_the_list_is_switched_off(s):
    stocked(s)
    s.bookmarks.set_route(0, True)
    s.bookmarks.set_on(0, False)
    s.bookmarks_changed(s.start())
    assert order(s).endswith("by distance")


def test_the_manager_check_box_makes_a_list_a_route(s):
    stocked(s)
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_route", index=0, route=True)
    assert s.bookmarks.lists[0].route is True and r.bookmark_manager["items"][0]["route"] is True
    assert r.bookmark_manager["items"][0]["label"].startswith("Castles, route, 3 bookmarks")
    s.run("bookmark.manager_route", index=0, route=False)
    assert s.bookmarks.lists[0].route is False
    s.run("bookmark.manager_route", index=0, route=True)
    s.run("bookmark.manager_cancel")
    assert s.bookmarks.lists[0].route is False   # held until OK like every change


def test_a_new_list_is_not_a_route(s):
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_new", text="Walk")
    assert r.bookmark_manager["items"][-1]["route"] is False
