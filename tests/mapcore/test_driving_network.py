"""Driving in network mode (P5-T6b; NAV-14, ANN-3, user experience description 5.6).

On the made-up network town's test pack, with a 100 metre step. Each move of a drive goes one step along the network,
through bends and name changes as Up does, and on through a junction where the road of the same name carries on. It
stops at the next junction where a choice is needed, said as on arrival, or at a stop point of a chosen category.

The town's roads used:

* Church Road runs north from a dead end, past Quiet Close and both ends of Narrow Street, to a dead end.
* Turn Street runs north to its junction with Straight Road, then turns sharply back south-east to a dead end.
* Bend Lane bends north to a T-junction with Top Road, which goes both ways.
* Long Road runs east from a dead end past a zebra crossing.
* West Avenue runs west from the roundabout.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

from tests.mapcore.test_driving import FakeClock, drive
from tests.mapcore.test_network_mode import TOWN, _link, _on, spoken


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def town(test_network_pack, clock):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN), clock=clock)
    s.start()
    yield s
    s.store.close()


def _off(a, b):
    return abs((a - b + 180) % 360 - 180)


def _enter(s, name, along_m=0.0):
    """Enter network mode on a road, at a distance along it, leaving network mode first if in it."""
    if s.world.network is not None:
        s.run("network.toggle")
    _on(s, _link(s, name), along_m)
    s.run("network.toggle")


def _drive_to_stop(s, clock, limit=60):
    """Drive until the drive stops; the moves made, the last of which stopped it."""
    moves = []
    while s.drive_due() is not None:
        assert len(moves) < limit
        moves += drive(s, clock, 1)
    return moves


def _names_at(s):
    return {e.link.name for e in s.store.network.junction(s.world.network.junction).ends}


def test_ctrl_up_drives_along_the_chosen_road_one_step_a_move(town, clock):
    _enter(town, "Church Road")
    assert spoken(town.press("Ctrl+Up")) == ["Driving ahead, 2 steps a second."]
    assert town.drive_due() == pytest.approx(0.5)
    r = drive(town, clock, 1)[0]
    assert "tick" in r.earcons and not r.announcements
    state = town.world.network
    assert state.at_junction   # Quiet Close's junction is a step, 100 metres, along
    assert _names_at(town) == {"Church Road", "Quiet Close"}
    assert town.drive_due() is not None


def test_the_drive_goes_on_through_junctions_where_the_road_of_the_same_name_carries_on(town, clock):
    """Past Quiet Close and both ends of Narrow Street, to Church Road's dead end, said as on arrival."""
    _enter(town, "Church Road")
    town.press("Ctrl+Up")
    moves = _drive_to_stop(town, clock)
    assert len(moves) == 6
    assert all("tick" in m.earcons and not spoken(m) for m in moves[:-1])
    assert spoken(moves[-1]) == ["Dead end. Church Road ends here."]
    assert town.drive_due() is None and _names_at(town) == {"Church Road"}
    assert _off(town.world.heading, 0) < 2


def test_the_drive_follows_the_road_of_the_same_name_round_a_sharp_turn(town, clock):
    """At its junction with Straight Road, Turn Street turns back south-east: the drive follows Turn Street."""
    _enter(town, "Turn Street")
    town.press("Ctrl+Up")
    moves = _drive_to_stop(town, clock)
    assert spoken(moves[-1]) == ["Dead end. Turn Street ends here."]
    assert _off(town.world.heading, 143) < 2


def test_the_drive_stops_where_a_choice_is_needed_said_as_on_arrival(town, clock):
    """Bend Lane through its bend to the T-junction with Top Road, which goes both ways: as Up says it."""
    _enter(town, "Bend Lane")
    town.press("Ctrl+Up")
    moves = _drive_to_stop(town, clock)
    assert spoken(moves[-1]) == ["Junction of Top Road and Bend Lane. Top Road on the left. Top Road on the right."]
    assert "tick" not in moves[-1].earcons
    assert _off(town.world.heading, 0) < 2
    assert town.current_feature.id == _link(town, "Bend Lane").feature


def test_the_drive_stops_at_a_roundabout(town, clock):
    west = _link(town, "West Avenue")
    _enter(town, "West Avenue", west.length_m)
    town.press("Ctrl+Up")
    moves = _drive_to_stop(town, clock)
    assert spoken(moves[-1])[0].startswith("Roundabout, 4 exits.")


def test_the_drive_stops_at_a_stop_point_of_a_chosen_category(town, clock):
    town.run("settings.set", field="network_stop", value=True)
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    moves = _drive_to_stop(town, clock)
    assert spoken(moves[-1]) == ["Bus stop, Heath Corner, on the left, 450 metres along Long Road."]
    assert town.current_feature.name.startswith("Heath Corner")   # the bus stop is the current feature


def test_ctrl_up_at_a_junction_with_no_link_chosen_is_blocked(town, clock):
    _enter(town, "Bend Lane")
    town.press("Ctrl+Up")
    _drive_to_stop(town, clock)   # the T-junction: nothing chosen ahead
    r = town.press("Ctrl+Up")
    assert r.earcons == ["blocked"] and not spoken(r)
    assert town.drive_due() is None


def test_a_movement_key_stops_part_way_and_says_where_you_are(town, clock):
    _enter(town, "Church Road")
    town.press("Ctrl+Up")
    drive(town, clock, 3)   # 300 metres: part way between the two ends of Narrow Street
    lat = town.world.lat
    r = town.press("Left")
    assert spoken(r) == ["Stopped. Church Road, 100 metres along, 100 metres to Narrow Street."]
    assert town.world.lat == lat and town.drive_due() is None
    assert not town.world.network.at_junction and _off(town.world.heading, 0) < 2   # Left did not turn round


def test_stopped_at_a_junction_the_drive_went_through_it_is_said_as_space_says_it(town, clock):
    _enter(town, "Church Road")
    town.press("Ctrl+Up")
    drive(town, clock, 2)
    assert spoken(town.press("Down")) == ["Stopped. Junction of Church Road and Narrow Street. Church Road "
                                          "continues ahead. Narrow Street on the right."]
    assert town.current_feature.id == _link(town, "Church Road").feature
    town.press("Up")   # Up's choice there is Church Road on
    assert town.world.network.at_junction and _names_at(town) == {"Church Road", "Narrow Street"}


def test_a_drive_is_one_place_in_the_location_history(town, clock):
    _enter(town, "Church Road")
    start = (town.world.lat, town.world.lon)
    n = len(town.back_places)
    town.press("Ctrl+Up")
    _drive_to_stop(town, clock)
    assert len(town.back_places) == n + 1
    town.run("history.back")
    assert (town.world.lat, town.world.lon) == pytest.approx(start)


def test_what_the_drive_passed_goes_into_passed_over_without_the_road_itself(town, clock):
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    _drive_to_stop(town, clock)
    town.panel_at_group = "crossed"
    town.panel()
    town.crossed_now()
    found = [(c.area.name, c.kind) for c in town.crossed]
    assert ("Little River", "crossed") in found and ("Footpath", "crossed") in found
    assert not any(name == "Long Road" for name, _kind in found)


def test_a_jump_ends_a_network_drive(town, clock):
    _enter(town, "Church Road")
    town.press("Ctrl+Up")
    drive(town, clock, 1)
    town.run("goto.set", text="50.795, -1.52")
    assert town.drive_due() is None and town.world.network is None
