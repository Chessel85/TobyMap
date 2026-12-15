"""Travelling in network mode (P5-T2h; NAV-5, NAV-6, DP68, DP284, ANN-2; user experience description 5.5).

On the made-up network town's test packs. Up travels along the chosen link to the next junction with a choice,
passing through bends and junctions where only two links show, and faces the last stretch of the real road on
arrival; Down goes back the way you came, facing the way you travel. With "Respect step distance on networks" on,
travel also stops part way at the step distance. Each travel is a place in the location history, the current feature
becomes the road travelled, and what it passed goes into Passed over, searched along the real shape travelled, the
road itself left out.

The town's roads used:

* Bend Lane sets off east from a dead end and bends north to a T-junction with Top Road: its last 15 metres run due
  north.
* Long Road runs east from a dead end, past a zebra crossing, over the Little River by a bridge, past a footpath
  (passed through on roads) and over the Heath Railway, out of the west pack and on in the east pack to a T-junction
  with Far Lane.
* Ash, Beech and Cedar Road meet at a junction, each other end a dead end.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, _on, after_moving, spoken
from tests.mapcore.test_network_choices import town  # noqa: F401  (the fixture)


def _off(a, b):
    return abs((a - b + 180) % 360 - 180)


def _names_at(s):
    state = s.world.network
    return {e.link.name for e in s.store.network.junction(state.junction).ends}


def _at_bend_lane_dead_end(s):
    """N at Bend Lane's dead end: you are at it, Bend Lane chosen."""
    _on(s, _link(s, "Bend Lane"), 0)
    s.run("network.toggle")
    assert s.world.network.at_junction


def _search(s):
    """Open Passed over, so the search waiting for it runs, and run it now."""
    s.panel_at_group = "crossed"
    s.panel()
    s.crossed_now()
    return [(c.area.name, c.kind) for c in s.crossed]


# Up to the next junction ----------------------------------------------------------------------------------------

def test_up_goes_to_the_next_junction_and_faces_the_last_stretch(town):
    _at_bend_lane_dead_end(town)
    r = town.run("move.north")
    state = town.world.network
    j = town.store.network.junction(state.junction)
    assert state.at_junction and _names_at(town) == {"Bend Lane", "Top Road"}
    assert (town.world.lat, town.world.lon) == pytest.approx((j.lat, j.lon), abs=1e-6)
    assert _off(town.world.heading, 0) < 2 and _off(state.arrival, 0) < 2   # the bend's last stretch runs north
    assert state.chosen is None                                            # a T-junction: nothing ahead
    assert state.came is not None and state.came.link.number == _link(town, "Bend Lane").id.number
    assert after_moving(r) == ["Junction of Top Road and Bend Lane. Top Road on the left. Top Road on the right."]


def test_up_with_no_choice_after_arriving_is_blocked(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    r = town.run("move.north")
    assert r.earcons == ["blocked"] and not spoken(r)


def test_travel_passes_through_a_junction_where_only_two_roads_show(town):
    """Long Road's junction with the footpath has only two roads: on roads, travel goes on past it, to the end of
    the west pack's Long Road, where no other pack goes on."""
    _on(town, _link(town, "Long Road"), 0)
    town.run("network.toggle")
    r = town.run("move.north")
    state = town.world.network
    assert state.at_junction and _names_at(town) == {"Long Road"}
    assert after_moving(r)[0].startswith("Dead end. Long Road ends here.")
    assert _off(town.world.heading, 90) < 2


def test_up_keeps_the_place_before_in_the_location_history(town):
    _at_bend_lane_dead_end(town)
    lat, lon, heading = town.world.lat, town.world.lon, town.world.heading
    n = len(town.back_places)
    town.run("move.north")
    assert len(town.back_places) == n + 1
    place = town.back_places[-1]
    assert (place["lat"], place["lon"], place["heading"]) == (lat, lon, heading)


def test_travel_makes_the_road_the_current_feature(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    assert town.current_feature.id == _link(town, "Bend Lane").feature


def test_a_held_up_does_not_travel(town):
    _at_bend_lane_dead_end(town)
    lat, lon = town.world.lat, town.world.lon
    town.run("move.north", held=True)
    assert (town.world.lat, town.world.lon) == (lat, lon)


# Down back the way you came -------------------------------------------------------------------------------------

def test_down_goes_back_the_way_you_came_facing_the_way_you_travel(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    r = town.run("move.south")
    assert town.world.network.at_junction and _names_at(town) == {"Bend Lane"}
    assert _off(town.world.heading, 270) < 2      # reaching the dead end going west
    assert after_moving(r) == ["Dead end. Bend Lane ends here."]


def test_down_where_you_did_not_arrive_is_blocked(town):
    _at_bend_lane_dead_end(town)               # entered here: there is no way you came
    lat, lon = town.world.lat, town.world.lon
    r = town.run("move.south")
    assert r.earcons == ["blocked"] and not spoken(r)
    assert (town.world.lat, town.world.lon) == (lat, lon)


def test_down_part_way_along_turns_round_and_goes_back(town):
    _on(town, _link(town, "Beech Road"), 250)  # faces the dead end, 33 metres ahead
    town.run("network.toggle")
    assert town.world.network.towards_end
    r = town.run("move.south")
    assert _names_at(town) == {"Ash Road", "Beech Road", "Cedar Road"}
    assert _off(town.world.heading, 225) < 2   # Beech Road arrives going south-west
    assert after_moving(r) == ["Junction of Beech Road, Cedar Road and Ash Road. Cedar Road on the left. "
                         "Ash Road slightly to the right."]


def test_up_part_way_along_goes_on_the_way_you_face(town):
    _on(town, _link(town, "Beech Road"), 250)
    town.run("network.toggle")
    r = town.run("move.north")
    assert after_moving(r) == ["Dead end. Beech Road ends here."]
    assert _off(town.world.heading, 45) < 2


# The step distance (DP284) --------------------------------------------------------------------------------------

def test_the_step_distance_is_left_out_at_first(town):
    assert town.settings["network_step_distance"] is False


def test_with_the_step_distance_respected_travel_stops_part_way(town):
    town.run("settings.set", field="network_step_distance", value=True)
    _at_bend_lane_dead_end(town)               # the step is 100 metres
    r = town.run("move.north")
    state = town.world.network
    assert not state.at_junction and state.along_m == pytest.approx(100, abs=0.5) and state.towards_end
    lat, lon = _link(town, "Bend Lane").point_at(100)
    assert (town.world.lat, town.world.lon) == pytest.approx((lat, lon), abs=1e-6)
    assert _off(town.world.heading, 90) < 2
    assert spoken(r) == ["Bend Lane, 100 metres along, 380 metres to Top Road."]
    assert spoken(town.run("move.north")) == ["Bend Lane, 200 metres along, 280 metres to Top Road."]
    for _ in range(2):
        town.run("move.north")
    r = town.run("move.north")                 # the last 80 metres, round the bend
    assert town.world.network.at_junction and _names_at(town) == {"Bend Lane", "Top Road"}
    assert _off(town.world.heading, 0) < 2


def test_down_part_way_goes_back_a_step(town):
    town.run("settings.set", field="network_step_distance", value=True)
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    town.run("move.north")                     # 200 metres along
    r = town.run("move.south")
    state = town.world.network
    assert not state.at_junction and state.along_m == pytest.approx(100, abs=0.5) and not state.towards_end
    assert _off(town.world.heading, 270) < 2
    assert spoken(r) == ["Bend Lane, 380 metres along, 100 metres to a dead end."]


# What you pass --------------------------------------------------------------------------------------------------

def test_what_travel_passed_goes_into_passed_over_without_the_road_itself(town):
    _on(town, _link(town, "Long Road"), 0)
    town.run("network.toggle")
    r = town.run("move.north")
    found = _search(town)
    assert ("Little River", "crossed") in found and ("Footpath", "crossed") in found
    assert ("Crossing", "passed") in found
    assert not any(name == "Long Road" for name, _kind in found)
    assert r.earcons.count("line_crossing") == 2   # the river and the footpath, not Long Road itself


def test_a_jump_after_travel_empties_passed_over(town):
    _on(town, _link(town, "Long Road"), 0)
    town.run("network.toggle")
    town.run("move.north")
    _search(town)
    assert town.crossed
    town.run("history.back")
    assert not town.crossed


# On into the next pack (design 7) -------------------------------------------------------------------------------

@pytest.fixture
def two_packs(test_network_pack, test_network_east_pack):
    s = MapSession(packs=[test_network_pack, test_network_east_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def test_travel_carries_on_into_the_next_pack(two_packs):
    s = two_packs
    _on(s, _link(s, "Long Road"), 0)
    s.run("network.toggle")
    r = s.run("move.north")
    state = s.world.network
    assert state.at_junction and _names_at(s) == {"Long Road", "Far Lane"}
    assert _off(s.world.heading, 90) < 2
    assert after_moving(r)[0].startswith("Junction of ")
