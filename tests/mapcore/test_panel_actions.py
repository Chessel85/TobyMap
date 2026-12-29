"""The Information panel's group counts, Within's distances, Enter to go to an item, and Go to and
Type a bearing from the panel and Details (P2-T17k; INF-10, DP155, NAV-8, NAV-12).

Desktop checklist 10.4: each group heading says how many items it holds. 11.5: Within says the
distance and direction to the area's centre, as Nearby does. 11.7 and DP155: Enter on an item goes
there, to a point, or to an area's centre. 10.5: Ctrl+G, and Ctrl+B, work from the panel and
Details, and the focus stays there: after a jump, on the first item of the same group.
"""
import pytest

from mapcore.commands import registry
from mapcore.describe import words
from mapcore.geo import geodesy
from mapcore.session import MapSession, centre_of

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}   # 8 Nearby items
STATION = (50.9074977, -1.4142289)


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    yield s
    s.store.close()


def group(s, gid):
    return next(g for g in s.panel() if g["id"] == gid)


# The count on each group heading (desktop 10.4) ---------------------------------------------

def test_each_group_heading_says_how_many_items_it_holds(session):
    groups = {g["id"]: g for g in session.panel()}
    within, nearby, crossed = groups["within"], groups["nearby"], groups["crossed"]
    assert within["label"] == "Within: Kent, 3 items, smallest first"
    assert nearby["label"] == "Nearby, 8 items, by distance" and len(nearby["items"]) == 8
    assert crossed["label"] == "Passed over, no items"


def test_one_item_is_one_item(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.settings.set("nearby_count", 1)
    s.start()
    assert group(s, "nearby")["label"] == "Nearby, 1 item, by distance"
    s.store.close()


def test_go_to_a_group_keeps_its_plain_name(session):
    # The groups' Shift and number keys are in no menu (the PO, 30 November 2026), but F1 help lists them.
    assert registry.by_name("panel.nearby").label == "Go to Nearby"
    assert "Go to Nearby: Shift+2" in session.run("help.keys", region="map").dialog["text"]


# Within's distance and direction (desktop 11.5) ----------------------------------------------

def test_within_says_the_distance_and_direction_to_the_area_centre(session):
    items = group(session, "within")["items"]
    england = next(a for a in session.areas if a.name == "England")
    lat, lon = centre_of(england.record)   # the centre the build stored (P4-T17ad)
    distance, _, _ = geodesy.inverse(session.world.lat, session.world.lon, lat, lon)
    label = next(i["label"] for i in items if i["name"] == "England")
    assert label == f"England, centre {words.distance_text(distance, 'metric')} west"   # Kent is in its south-east
    assert [i["name"] for i in items] == ["Kent", "England", "United Kingdom"]


# Enter goes to the item (desktop 11.7, DP155) -------------------------------------------------

def test_enter_on_a_within_item_goes_to_its_own_point_and_makes_it_current(session):
    """P3-T19a and P3-T19g: to the area's own point, on its land, as search and hierarchy mode go, not the
    centre of its bounding box, which can be outside it; it becomes the current feature, and is said first."""
    england = next(a for a in session.areas if a.name == "England")
    session.run("panel.select", item=england.id, group="within")
    r = session.press("Enter", "panel")
    lat, lon = session._point_of(england)
    assert (session.world.lat, session.world.lon) == (round(lat, 6), round(lon, 6))
    assert spoken(r) == ["England. " + session._place_text()] and r.redraw and r.panel_stale
    assert session.current_feature.id == england.id
    assert r.focus == {"region": "panel", "group": "within", "heading": True}


def test_within_and_enter_name_one_centre(session):
    """P4-T17ad (13.2, Gibraltar): Within's distance is to the spot Enter goes to, so after Enter the area's
    centre is where you are, not 440 metres off."""
    group(session, "within")
    for area in session.areas:
        assert session._spots[("within", area.id)][1:] == session._point_of(area) == centre_of(area.record)
    england = next(a for a in session.areas if a.name == "England")
    session.run("panel.select", item=england.id, group="within")
    session.press("Enter", "panel")
    lat, lon = centre_of(england.record)
    assert geodesy.inverse(session.world.lat, session.world.lon, lat, lon)[0] < 1.0


def test_enter_on_a_point_goes_to_the_point(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": STATION[0], "lon": STATION[1] - 0.03,
                                                   "zoom_m": 5000, "step_m": 1000})
    s.start()
    station = next(i["id"] for i in group(s, "nearby")["items"] if i["label"].startswith("Southampton Central"))
    s.run("panel.select", item=station, group="nearby")
    r = s.press("Enter", "panel")
    assert abs(s.world.lat - STATION[0]) < 1e-5 and abs(s.world.lon - STATION[1]) < 1e-5
    assert r.focus == {"region": "panel", "group": "nearby", "heading": True}   # P4-T14e
    assert s.press("Alt+,", "map").redraw   # a jump, so back comes back
    assert abs(s.world.lon - (STATION[1] - 0.03)) < 1e-5
    s.store.close()


def test_enter_on_a_group_heading_says_and_does_nothing(session):
    session.run("panel.select", item=None, group="nearby")
    before = (session.world.lat, session.world.lon)
    r = session.press("Enter", "panel")
    assert spoken(r) == [] and r.focus is None and not r.toggle_items   # P2-T18a; Right and Left open and close it (P6-T83)
    assert (session.world.lat, session.world.lon) == before


def test_enter_on_the_map_is_not_go_there(session):
    """Enter on the map is look around's: it goes to the item look around is playing, and with none,
    it moves nowhere (P3-T11a)."""
    before = (session.world.lat, session.world.lon)
    r = session.press("Enter", "map")
    assert (session.world.lat, session.world.lon) == before and r.focus is None
    assert spoken(r)[0].startswith("Nothing to go to.")


# Ctrl+G and Ctrl+B from the panel and Details (desktop 10.5) ----------------------------------

def test_ctrl_g_from_the_panel_comes_back_to_the_first_item_of_the_same_group(session):
    nearby = group(session, "nearby")["items"]
    session.run("panel.select", item=nearby[2]["id"], group="nearby")
    assert session.press("Ctrl+G", "panel").dialog["submit"] == "goto.set"
    r = session.run("goto.set", text="51.3, 0.5")
    assert spoken(r) == [session._place_text()]
    assert r.focus == {"region": "panel", "group": "nearby", "item": None}


def test_ctrl_g_from_a_group_heading_comes_back_to_that_group(session):
    session.run("panel.select", item=None, group="nearby")
    session.press("Ctrl+G", "panel")
    assert session.run("goto.set", text="51.3, 0.5").focus == {"region": "panel", "group": "nearby", "item": None}


def test_ctrl_g_from_details_comes_back_to_details(session):
    assert session.press("Ctrl+G", "details").dialog["submit"] == "goto.set"
    assert session.run("goto.set", text="51.3, 0.5").focus == {"region": "details"}


def test_ctrl_g_from_the_map_or_the_menu_leaves_the_focus_to_the_shell(session):
    session.press("Ctrl+G", "map")
    assert session.run("goto.set", text="51.3, 0.5").focus is None
    session.press("Ctrl+G", "details")
    session.run("goto.coordinates")   # from the menu bar: back to the map
    assert session.run("goto.set", text="51.2, 1.2").focus is None


def test_a_refused_answer_keeps_the_way_back(session):
    session.run("panel.select", item=None, group="within")
    session.press("Ctrl+G", "panel")
    assert session.run("goto.set", text="nonsense").error
    assert session.run("goto.set", text="51.3, 0.5").focus == {"region": "panel", "group": "within", "item": None}


def test_ctrl_b_from_the_panel_stays_on_the_same_item(session):
    nearby = group(session, "nearby")["items"]
    session.run("panel.select", item=nearby[1]["id"], group="nearby")
    assert session.press("Ctrl+B", "panel").dialog["submit"] == "bearing.set"
    r = session.run("bearing.set", text="90")
    assert r.focus == {"region": "panel", "group": "nearby", "item": nearby[1]["id"]}
    assert session.press("Ctrl+B", "details").dialog
    assert session.run("bearing.set", text="180").focus == {"region": "details"}


def test_joined_double_clicks_each_name_the_item_they_open(session):
    """P6-T83: a browser joins what is done while it is busy, so each item to open or close is named, and none is lost."""
    r = session.run_many([("panel.select", {"group": "nearby"}), ("panel.go", {"click": True}),
                          ("panel.select", {"group": "bordering"}), ("panel.go", {"click": True})])
    assert r.toggle_items == [{"group": "nearby", "item": None}, {"group": "bordering", "item": None}]
