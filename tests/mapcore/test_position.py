"""P6-T10: P, where you are within an area (DP314; INF-1, LOC-4).

P says the distance and direction from the area's centre, the one Enter goes to, and the nearest point of its border
or coast, measured on its real shape. The area is the current feature when it is an area, otherwise the smallest area
you are in. On the test pack, and the network test pack for network mode.
"""
from __future__ import annotations

import pytest

from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.geo import geodesy
from mapcore.session import MapSession, centre_of

from tests.mapcore.test_network_mode import TOWN, _link, _on

HAMPSHIRE_ID = "osm:r172799"
HAMPSHIRE_CENTRE = (51.0659716, -1.2873849)   # the centroid the test pack stores for Hampshire
NEAR_WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}


def spoken(r) -> list[str]:
    return [a["text"] for a in r.announcements if a["channel"] == "speech"]


def _session(pack, place):
    s = MapSession(packs=[pack], saved_state=dict(place))
    s.start()
    return s


@pytest.fixture
def s(test_pack):
    s = _session(test_pack, NEAR_WINCHESTER)
    yield s
    s.store.close()


# The key ------------------------------------------------------------------------------------------------------------

def test_p_is_position_on_the_map_in_the_orientation_aids_menu():
    command = registry.by_name("where.position")
    assert command.region == "map" and command.menu == "Orientation aids"
    for system in ("windows", "mac"):
        for version in ("desktop", "web"):
            assert keymaps.resolve(None, version, system)["where.position"] == "P"
    assert registry.command_for_key("desktop", "P", "map").name == "where.position"
    # In the Information panel, P still goes to the item starting with P.
    assert registry.command_for_key("desktop", "P", "panel") is None


def test_the_pack_manager_moves_to_ctrl_shift_p_and_a_free_key_in_browsers():
    assert keymaps.resolve(None, "desktop", "windows")["packs.manager_open"] == "Ctrl+Shift+P"
    assert keymaps.resolve(None, "desktop", "mac")["packs.manager_open"] == "Shift+Cmd+P"
    # Ctrl+Shift+P (Cmd+Shift+P) opens a private window in Firefox, and a page cannot stop it.
    assert keymaps.resolve(None, "web", "windows")["packs.manager_open"] == "Alt+Shift+P"
    assert keymaps.resolve(None, "web", "mac")["packs.manager_open"] == "Ctrl+Shift+P"   # Control, as pressed


# What P says --------------------------------------------------------------------------------------------------------

def test_away_from_the_centre_it_says_how_far_and_which_way_from_it_then_the_nearest_edge(s):
    assert s.current_feature.id == HAMPSHIRE_ID
    assert spoken(s.run("where.position")) == [
        "1.7 kilometres south-west of the centre of Hampshire. Nearest edge 13 kilometres south."]


def test_the_direction_from_the_centre_is_from_it_to_you(s):
    distance, bearing, _ = geodesy.inverse(*HAMPSHIRE_CENTRE, s.world.lat, s.world.lon)
    assert 1600 < distance < 1800 and 200 < bearing < 250   # south-west of the centre
    assert centre_of(s.current_feature.record) == HAMPSHIRE_CENTRE


def test_near_the_centre_it_says_at_the_centre(test_pack):
    s = _session(test_pack, {"lat": 51.068, "lon": -1.29, "zoom_m": 1000, "step_m": 100})
    try:
        # 250 metres from it: within 500 metres, as 2 percent of Hampshire's 86 kilometres is more.
        assert spoken(s.run("where.position")) == ["At the centre of Hampshire. Nearest edge 15 kilometres south."]
    finally:
        s.store.close()


def test_at_the_centre_is_never_more_than_500_metres_away(test_pack):
    s = _session(test_pack, {"lat": 51.0659716 - 0.006, "lon": -1.2873849, "zoom_m": 1000, "step_m": 100})
    try:
        assert spoken(s.run("where.position"))[0].startswith("670 metres south of the centre of Hampshire.")
    finally:
        s.store.close()


def test_the_nearest_edge_is_the_nearest_point_of_the_border(s):
    hampshire = s.store.feature(HAMPSHIRE_ID)
    edge = s.store.measure(hampshire, s.world.lat, s.world.lon, border=True)
    assert 12_500 < edge.distance_m < 13_500 and 135 < edge.bearing_deg < 225


def test_outside_the_current_area_it_says_so_with_the_nearest_edge(test_pack):
    # As after Enter on an area whose centre is outside it: the current feature, but you are not in it.
    s = _session(test_pack, {"lat": 51.25, "lon": -0.5, "zoom_m": 1000, "step_m": 100})
    try:
        assert HAMPSHIRE_ID not in {a.id for a in s.store.at(s.world.lat, s.world.lon)}
        s.set_current_feature(HAMPSHIRE_ID)
        said = spoken(s.run("where.position"))
        assert len(said) == 1 and said[0].startswith("Outside Hampshire. Nearest edge ")
        assert said[0].endswith(" west.") or said[0].endswith(" south-west.") or said[0].endswith(" north-west.")
    finally:
        s.store.close()


def test_a_name_that_takes_the_is_said_with_it(test_pack):
    s = _session(test_pack, {"lat": 50.3, "lon": -1.0, "zoom_m": 25000, "step_m": 100})
    try:
        assert " of the centre of the North Atlantic Ocean. Nearest edge " in spoken(s.run("where.position"))[0]
    finally:
        s.store.close()


def test_with_no_area_it_says_not_in_an_area(test_pack):
    s = _session(test_pack, {"lat": -30.0, "lon": 100.0, "zoom_m": 1000, "step_m": 100})
    try:
        assert s.areas == []
        assert spoken(s.run("where.position")) == ["Not in an area."]
    finally:
        s.store.close()


def test_in_network_mode_it_is_the_smallest_area_you_are_in(test_network_pack):
    s = _session(test_network_pack, TOWN)
    try:
        k = _link(s, "Beech Road")
        _on(s, k, 0)
        s.run("network.toggle")
        assert s.world.network is not None
        said = spoken(s.run("where.position"))
        assert len(said) == 1 and " of the centre of Hampshire. Nearest edge " in said[0]
    finally:
        s.store.close()


def test_it_is_said_whatever_the_verbosity(s):
    for _ in range(3):
        s.run("verbosity.next")
        assert spoken(s.run("where.position"))[0].endswith("Nearest edge 13 kilometres south.")


def test_nothing_moves(s):
    here = (s.world.lat, s.world.lon)
    s.run("where.position")
    assert (s.world.lat, s.world.lon) == here
