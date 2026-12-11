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
