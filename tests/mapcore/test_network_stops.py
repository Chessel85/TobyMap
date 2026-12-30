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
    assert stops[0] == "Moved 450 metres to bus stop, Heath Corner, on the left."
    assert any(" to zebra crossing" in t or " to pedestrian crossing" in t for t in stops)
    assert any(" to bridge" in t or " to bridge over " in t for t in stops)
    assert all(" metres to " in t or " kilometre" in t for t in stops)   # the distance moved leads (P5-T13f)
    assert "Long Road" in said[-1]   # then on to the junction at its end


def test_arriving_at_a_bridge_says_the_distance_moved_not_the_distance_along_the_road(town):
    """P5-T13u (checklist 7.3): Up said "Bridge over A3024, 30 metres along West End Road." and the 30 metres was not
    clear. Since P5-T13f it is the distance moved from where Up was pressed: from the zebra crossing to the bridge."""
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    said = _walk(town)
    assert said[1] == "Moved 300 metres to zebra crossing."
    assert said[2] == "Moved 400 metres to bridge."   # 751 to 1,152 metres along Long Road
    assert not any(" along " in t for t in said)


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


# Stopping beside the road (P5-T13t, DP292) ------------------------------------------------------------------------
# The town's street furniture: a post box 8 metres south of Long Road 300 metres along it, a bin 10 metres north 600
# metres along, and a bench 30 metres north 1,000 metres along, too far to be beside the road.

def test_the_list_offers_each_point_layer_of_the_packs_open_and_none_is_checked_at_first(town):
    assert town.settings["network_stop_beside"] == []
    field = next(f for t in town.settings_schema()["tabs"] for f in t["fields"] if f["id"] == "network_stop_beside")
    assert field["kind"] == "layers" and field["under"] == "network_stop"
    ids = [c[0] for c in field["choices"]]
    assert "street-furniture" in ids and "stops" in ids
    assert "bookmarks" not in ids   # TobyMap's own layer, in no pack


def test_the_kinds_of_stop_are_grouped_under_stop_at_points_of_interest(town):
    fields = {f["id"]: f for t in town.settings_schema()["tabs"] for f in t["fields"]}
    for name in ("network_stop_bus_stop", "network_stop_crossing", "network_stop_level_crossing",
                 "network_stop_station", "network_stop_bridge", "network_stop_tunnel"):
        assert fields[name]["under"] == "network_stop"
        assert fields[name]["group"] == "Stop on the road at"


def test_a_checked_layer_is_a_stop_category_only_while_stopping_is_on(town):
    town.run("settings.set", field="network_stop_beside", value=["street-furniture", "no-such-layer"])
    assert town.stop_categories() == frozenset()
    town.run("settings.set", field="network_stop", value=True)
    assert "beside:street-furniture" in town.stop_categories()
    assert not any("no-such-layer" in c for c in town.stop_categories())   # a layer no pack open holds
    assert town.settings["network_stop_beside"] == ["street-furniture", "no-such-layer"]   # but kept


def test_a_setting_of_layers_must_be_a_list_of_names(town):
    with pytest.raises(ValueError):
        town.settings.set("network_stop_beside", "street-furniture")


def _beside_only(s):
    s.run("settings.set", field="network_stop", value=True)
    for name in ("network_stop_bus_stop", "network_stop_crossing", "network_stop_level_crossing",
                 "network_stop_station", "network_stop_bridge", "network_stop_tunnel"):
        s.run("settings.set", field=name, value=False)
    s.run("settings.set", field="network_stop_beside", value=["street-furniture"])


def test_up_stops_at_each_point_beside_the_road_said_with_its_side(town):
    _start_of_long_road(town)
    _beside_only(town)
    said = _walk(town)
    assert said[0] == "Moved 300 metres to post box, on the right."
    assert said[1] == "Moved 300 metres to bin, on the left."
    assert not any("ench" in t for t in said)   # 30 metres from the road
    assert "Long Road" in said[-1] and len(said) == 3


def test_a_named_point_beside_the_road_keeps_its_capital_after_the_distance(town):
    """P5-T13as: a point's own name is said as it is written, "300 metres to Royal Mail box, post box, on the
    right.", while a point named only by its kind starts small, "300 metres to post box"."""
    _start_of_long_road(town)
    _beside_only(town)
    post_box = town.store.feature("osm:n9200000006")
    post_box.record["names"] = {"en": "Royal Mail box"}
    post_box.record["name"] = "Royal Mail box"
    said = _walk(town)
    assert said[0] == "Moved 300 metres to Royal Mail box, post box, on the right."
    assert said[1] == "Moved 300 metres to bin, on the left."


def test_a_point_beside_the_road_is_the_current_feature_and_space_says_it(town):
    _start_of_long_road(town)
    _beside_only(town)
    town.run("move.north")
    assert town.current_feature is not None and town.current_feature.id == "osm:n9200000006"
    assert spoken(town.run("where.am_i"))[0].startswith("Post box, on the right, 300 metres along Long Road.")


def test_going_back_the_sides_change(town):
    _start_of_long_road(town)
    _beside_only(town)
    _walk(town)   # to the junction at the end of Long Road
    road = _link(town, "Long Road")
    town.world.network.on(road.id, 700.0, False, road.bearing_at(700.0, False))
    said = spoken(town.run("move.north"))[0]
    assert " metres to bin, on the right." in said and said.split(" ")[1] in ("99", "100")


def test_a_bus_stop_is_not_said_twice_when_its_layer_is_checked_too(town):
    _start_of_long_road(town)
    town.run("settings.set", field="network_stop", value=True)
    town.run("settings.set", field="network_stop_beside", value=["stops"])
    said = _walk(town)
    assert sum("Heath Corner" in t for t in said) == 1


def test_the_points_beside_a_link_are_worked_out_once(town, monkeypatch):
    road = _link(town, "Long Road")
    nets = town.store.network
    first = nets.beside(road, ("street-furniture",))
    assert [s.feature for s in first] == ["osm:n9200000006", "osm:n9200000007"]
    monkeypatch.setattr(town.store, "points_by_box", lambda *a: pytest.fail("asked again"))
    assert nets.beside(road, ("street-furniture",)) is first
