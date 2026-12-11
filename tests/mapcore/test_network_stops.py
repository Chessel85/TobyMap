"""Stopping at points of interest in network mode (P5-T3a to P5-T3c; NAV-6, DP68).

On the made-up network town. Long Road runs east from a dead end, past a zebra crossing, over the Little River by a
bridge, past a footpath and over the Heath Railway, on into the east pack.
"""
from __future__ import annotations

import pytest

from tests.mapcore.test_network_mode import _link, _on, spoken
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
    assert stops[0] == "Bus stop, Heath Corner, 450 metres along Long Road."
    assert any(t.startswith("Zebra crossing, ") or t.startswith("Pedestrian crossing, ") for t in stops)
    assert any(t.startswith("Bridge over ") or t.startswith("Bridge, ") for t in stops)
    assert all(t.endswith(" along Long Road.") for t in stops)
    assert "Long Road" in said[-1]   # then on to the junction at its end


def test_switching_a_category_off_means_it_no_longer_stops_you(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    for name in ("network_stop_bus_stop", "network_stop_bridge"):
        town.run("settings.set", field=name, value=False)
    said = _walk(town)
    assert not any(t.startswith("Bus stop") or t.startswith("Bridge") for t in said)
    assert any("rossing" in t for t in said[:-1])
