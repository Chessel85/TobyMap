"""Stopping at points of interest in network mode (P5-T3a to P5-T3c; NAV-6, DP68).

On the made-up network town. Long Road runs east from a dead end, past a zebra crossing, over the Little River by a
bridge, past a footpath and over the Heath Railway, on into the east pack.
"""
from __future__ import annotations

import pytest

from tests.mapcore.test_network_mode import _link, _on, after_moving, spoken
from tests.mapcore.test_network_choices import town  # noqa: F401  (the fixture)


# The setting (P5-T3a) ---------------------------------------------------------------------------------------------

def test_stopping_is_off_at_first_and_no_category_stops_you(town):
    assert town.settings["network_stop"] is False
    assert town.stop_categories() == frozenset()


def test_switching_stopping_on_chooses_the_categories(town):
    town.run("settings.set", field="network_stop", value=True)
    assert town.stop_categories() == {"bus stop", "pedestrian crossing", "level crossing", "station", "bridge",
                                      "tunnel", "culvert"}
    town.run("settings.set", field="network_stop_bridge", value=False)
    town.run("settings.set", field="network_stop_tunnel", value=False)
    assert town.stop_categories() == {"bus stop", "pedestrian crossing", "level crossing", "station"}


# Stopping (P5-T3b) ------------------------------------------------------------------------------------------------

def _start_of_long_road(s):
    _on(s, _link(s, "Long Road"), 0)
    s.run("network.toggle")
    assert s.world.network.at_junction


def test_with_stopping_off_travel_passes_every_stop_point(town):
    _start_of_long_road(town)
    r = town.run("move.north")
    assert not any(" along Long Road." in t and ("crossing" in t or "Bridge" in t) for t in spoken(r))


def _walk(s):
    """Up until at a junction: what is said at each stop."""
    said = []
    for _ in range(12):
        said.append(spoken(s.run("move.north"))[0])
        if s.world.network.at_junction:
            break
    return said


def test_travel_stops_at_each_stop_point_in_order_and_up_carries_on(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    said = _walk(town)
    stops = said[:-1]
    assert stops[0] == "450 metres to bus stop, Heath Corner, on the left."
    assert any(" to zebra crossing" in t or " to pedestrian crossing" in t for t in stops)
    assert any(" to bridge" in t or " to bridge over " in t for t in stops)
    assert all(" metres to " in t or " kilometre" in t for t in stops)   # the distance moved leads (P5-T13f)
    assert "Long Road" in said[-1]   # then on to the junction at its end


def test_switching_a_category_off_means_it_no_longer_stops_you(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    for name in ("network_stop_bus_stop", "network_stop_bridge"):
        town.run("settings.set", field=name, value=False)
    said = _walk(town)
    assert not any(" to bus stop" in t or " to bridge" in t for t in said)
    assert any("rossing" in t for t in said[:-1])


# A bus stop's side of the road (P5-T13k) --------------------------------------------------------------------------
# Heath Corner is drawn 12 metres north of Long Road, which runs east: on the left going east, on the right going west.

def _heath_corner(s):
    from mapcore.session import centre_of
    road = _link(s, "Long Road")
    stop = next(p for p in road.stops if p.category == "bus stop")
    return road, stop, centre_of(s.store.feature(stop.feature).record)


def test_a_bus_stop_is_on_the_left_or_right_from_the_way_you_travel(town):
    from mapcore import network_mode
    road, stop, (lat, lon) = _heath_corner(town)
    assert network_mode.side_of(road, stop.along_m, True, lat, lon) == "left"
    assert network_mode.side_of(road, stop.along_m, False, lat, lon) == "right"


def test_a_bus_stop_mapped_on_the_road_says_no_side(town):
    from mapcore import network_mode
    road, stop, _point = _heath_corner(town)
    lat, lon = road.point_at(stop.along_m)
    assert network_mode.side_of(road, stop.along_m, True, lat, lon) is None


def test_a_bus_stop_said_going_west_is_on_the_right(town):
    road, stop, _point = _heath_corner(town)
    town.run("settings.set", field="network_stop", value=True)
    _on(town, road, stop.along_m)
    town.run("network.toggle")
    state = town.world.network
    state.on(road.id, stop.along_m, False, road.bearing_at(stop.along_m, False))
    state.stop = stop
    assert spoken(town.run("where.am_i"))[0].startswith("Bus stop, Heath Corner, on the right, ")


def test_a_stop_point_that_is_not_a_bus_stop_says_no_side(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    said = _walk(town)
    assert not any("rossing" in t and ("on the left" in t or "on the right" in t) for t in said[:-1])


# A stop point as the current feature (P5-T3c) ---------------------------------------------------------------------

def test_space_and_details_at_a_stop_point_say_it(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    said = after_moving(town.run("move.north"))[0]
    assert said.startswith("Bus stop, Heath Corner")
    assert spoken(town.run("where.am_i"))[0].startswith(
        "Bus stop, Heath Corner, on the left, 450 metres along Long Road.")
    assert town.world.network.stop is not None
    town.run("move.north")   # on to the next: the stop is left behind
    assert town.world.network.stop is None or town.world.network.stop.words != "Heath Corner (Stop A)"


def test_a_stop_point_that_is_a_feature_becomes_the_current_feature(town, monkeypatch):
    from dataclasses import replace
    river = _link(town, "Little River", "waterways").feature   # any feature that is not Long Road itself
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    nets = town.store.network
    real = nets.next_along

    def patched(link, along, forwards, stops=()):
        n = real(link, along, forwards, stops)
        return replace(n, stop=replace(n.stop, feature=river)) if n.stop is not None else n
    monkeypatch.setattr(nets, "next_along", patched)
    town.run("move.north")
    assert town.current_feature is not None and town.current_feature.id == river
