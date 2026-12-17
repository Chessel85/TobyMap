"""Turning round on a dual carriageway or motorway (P5-T13at; NAV-5; Phase 5 desktop checklist 5.10 and 16.7).

Turning round part way along one carriageway of a pair puts you on the other, at the point beside you, going with
its traffic, so the exits ahead are the ones you can take. Entering part way along a one-way road faces the way the
traffic goes. Which carriageway is which comes from each one's own one-way direction, so it is the same where traffic
keeps left or right.

On the made-up network town's west test pack: the Bypass splits at x 250 into two one-way carriageways 16 metres
apart, eastbound to the south and westbound to the north, crossed by Cross Road at x 500, and joins again at x 850.
Narrow Street is a one-way street with no other carriageway.
"""
from __future__ import annotations

import pytest

from mapcore import network_mode
from mapcore.geo import geodesy
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _bearing_off, _link, _links, _on, spoken

CROSS_ROAD_LON = -1.5309809


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _carriageway(s, east: bool):
    """The Bypass's carriageway west of Cross Road: the eastbound one, or the westbound."""
    for k in _links(s):
        if k.name != "Bypass" or k.one_way is None:
            continue
        with_traffic = k.bearing_at(k.length_m / 2, k.one_way == "forwards")
        _lat, lon = k.point_at(k.length_m / 2)
        if lon < CROSS_ROAD_LON and _bearing_off(with_traffic, 90 if east else 270) < 45:
            return k
    raise AssertionError("no such carriageway")


def _along_from_west(k, metres_from_split: float) -> float:
    """The distance along a carriageway of the point this far east of where the Bypass splits."""
    west_end_at_start = k.point_at(0)[1] < k.point_at(k.length_m)[1]
    return metres_from_split if west_end_at_start else k.length_m - metres_from_split


def test_entering_part_way_along_a_one_way_road_faces_with_the_traffic(town):
    """20 metres past the split, the split behind is nearer than Cross Road ahead, but you face the traffic's way."""
    east = _carriageway(town, east=True)
    _on(town, east, _along_from_west(east, 20))
    town.run("network.toggle")
    state = town.world.network
    assert state.towards_end == (east.one_way == "forwards")
    assert _bearing_off(town.world.heading, 90) < 20


def test_turning_round_puts_you_on_the_other_carriageway_with_the_traffic(town):
    east, west = _carriageway(town, east=True), _carriageway(town, east=False)
    _on(town, east, _along_from_west(east, 150))
    town.run("network.toggle")
    lat, lon = town.world.lat, town.world.lon
    said = spoken(town.run("move.east"))
    state = town.world.network
    assert state.link.number == west.id.number
    assert state.towards_end == (west.one_way == "forwards")
    assert _bearing_off(town.world.heading, 270) < 20
    assert 10 < geodesy.distance_m(lat, lon, town.world.lat, town.world.lon) < 25   # across to the other side
    on_lat, on_lon = west.point_at(state.along_m)
    assert geodesy.distance_m(on_lat, on_lon, town.world.lat, town.world.lon) < 1
    assert said[0].startswith("Bypass, ")
    assert "against the traffic" not in said[0]


def test_turning_round_again_brings_you_back(town):
    east = _carriageway(town, east=True)
    _on(town, east, _along_from_west(east, 150))
    town.run("network.toggle")
    town.run("move.east")
    town.run("move.west")
    state = town.world.network
    assert state.link.number == east.id.number
    assert state.towards_end == (east.one_way == "forwards")
    assert _bearing_off(town.world.heading, 90) < 20


def test_the_road_stays_the_current_feature(town):
    east, west = _carriageway(town, east=True), _carriageway(town, east=False)
    _on(town, east, _along_from_west(east, 150))
    town.run("network.toggle")
    town.run("move.east")
    assert town.current_feature is not None and town.current_feature.id == west.feature


def test_a_one_way_street_with_no_other_carriageway_turns_round_on_itself(town):
    """Narrow Street has nowhere else to go: you turn round on it, now against the traffic, as before."""
    narrow = _link(town, "Narrow Street")
    _on(town, narrow, narrow.length_m / 2)
    town.run("network.toggle")
    state = town.world.network
    assert state.towards_end == (narrow.one_way == "forwards")
    said = spoken(town.run("move.east"))
    assert state.link.number == narrow.id.number and state.towards_end != (narrow.one_way == "forwards")
    assert said[0].startswith("Narrow Street, ")


def test_back_the_way_you_came_at_a_junction_takes_the_other_carriageway(town, monkeypatch):
    """Arrived at Cross Road along the eastbound carriageway, Up on "Back, Bypass, the way you came" travels west
    along the westbound carriageway, not back along the eastbound one against its traffic."""
    from tests.mapcore.test_network_choices import _end, _junction
    east, west = _carriageway(town, east=True), _carriageway(town, east=False)
    _on(town, east, _along_from_west(east, 150))
    town.run("network.toggle")
    j = _junction(town, "Cross Road", "Bypass")
    town._network_arrive(j, _end(j, "Bypass", 270), 90.0)
    for _ in range(4):
        if spoken(town.run("move.east"))[0].startswith("Back, Bypass"):
            break
    else:
        raise AssertionError("the way you came was not offered")
    travelled = []
    real = network_mode.travel
    monkeypatch.setattr(network_mode, "travel", lambda nets, link, along, forwards, *a, **k: (
        travelled.append((link.id.number, forwards)), real(nets, link, along, forwards, *a, **k))[1])
    town.run("move.north")
    assert travelled == [(west.id.number, west.one_way == "forwards")]


def test_other_carriageway_needs_the_traffic_going_your_new_way(town):
    """Facing with the traffic already, there is no other carriageway to go to."""
    east = _carriageway(town, east=True)
    along = _along_from_west(east, 150)
    with_traffic = east.one_way == "forwards"
    nets = town.store.network
    assert network_mode.other_carriageway(nets, east, along, with_traffic) is None
    on, forwards = network_mode.other_carriageway(nets, east, along, not with_traffic)
    assert on.link.id.number == _carriageway(town, east=False).id.number
    assert forwards == (on.link.one_way == "forwards")
