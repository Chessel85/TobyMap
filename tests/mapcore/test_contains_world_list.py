"""P4-T17i: Contains lists what the World list puts under the current area, whatever the view (SRB-3, SRB-4,
INF-4).

Malaysia is under Asia in the World list, and search says it is in Asia, yet Asia's Contains did not list it: the
PO found Malaysia (fitted at 2,500 kilometres), then pressed Enter on Asia in Within, which went to Asia's own point
in Xinjiang at the same zoom, and Malaysia, 3,890 kilometres away, was beyond the view. Small countries, such as
Liechtenstein, were left out of Europe's Contains even at the zoom that fits Europe, by the size rule (DP188).

Now every area the World list puts under the current area, and wholly inside it, is listed, at any zoom and size;
the rest of Contains is as before, limited to the view. One only partly inside, such as Russia across Europe and
Asia, is in Overlapping, as before.
"""
import mapcore.report as report_mod
from mapcore.session import MapSession
from mapcore.store import contents

import pytest

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")


def start(pack, lat, lon, zoom_m):
    s = MapSession(packs=[pack], saved_state={"lat": lat, "lon": lon, "zoom_m": zoom_m, "step_m": 1000})
    s.start()
    return s


def contains_ids(s, held=True):
    """The features Contains lists: those shown, and with `held` those a Run report line holds (P4-T17ba1)."""
    g = next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")
    ids = set()
    for c in (c for h in g["items"] for c in h.get("children", ())):
        if not report_mod.is_report_line(c["id"]):
            ids.add(c["id"])
        elif held:
            ids |= set(s._reports.lists[c["id"]][3])
    return ids


def world_list_inside(s, identifier):
    """The areas the World list puts under a feature that are wholly inside it."""
    return {i for i, _n in s.store.tree_children(identifier)
            if contents.wholly_in(s.store.relationships(i), identifier, s.store.layer_of(i))}


def test_every_country_under_a_continent_in_the_world_list_is_in_its_contains_at_any_zoom(continents_pack):
    """At Europe's own point at 25 kilometres, as after Enter on Europe in Within with a small zoom, Contains lists
    every country the World list puts under Europe and wholly inside it, even those far beyond the view and too
    small to draw, each with its distance and direction."""
    s = start(continents_pack, 46.95, 7.45, 25000)
    europe = s.store.feature("continent:europe")
    s._go_to_item(europe, 0.0, 0.0)
    assert s.current_feature.id == "continent:europe" and s.world.zoom_m == 25000
    expected = world_list_inside(s, "continent:europe")
    far = [i for i in expected
           if s.store.measure(s.store.feature(i), s.world.lat, s.world.lon).distance_m > s.world.zoom_m]
    assert far, "the test pack has a country of Europe beyond the view"
    listed = contains_ids(s)
    assert expected <= listed, sorted(expected - listed)
    s.store.close()


def test_hierarchy_down_lists_them_too(continents_pack):
    """Down lists what Contains lists: the countries under Europe, wherever you are in it."""
    s = start(continents_pack, 46.95, 7.45, 25000)
    s._go_to_item(s.store.feature("continent:europe"), 0.0, 0.0)
    down = {n.area.id for nears in s._contained(s.current_feature).values() for n in nears}
    assert world_list_inside(s, "continent:europe") <= down
    s.store.close()


def test_a_country_only_partly_inside_stays_in_overlapping(continents_pack):
    """A country the World list puts under a continent that it is only partly inside is not in Contains: Overlapping
    lists it, as before (P3-T29e)."""
    s = start(continents_pack, 46.95, 7.45, 25000)
    for continent, _name in s.store.tree_children("world"):
        if continent.startswith("special:"):
            continue
        partly = {i for i, _n in s.store.tree_children(continent)} - world_list_inside(s, continent)
        if not partly:
            continue
        s.set_current_feature(continent)
        assert not partly & contains_ids(s)
    s.store.close()


def test_the_rest_of_contains_is_still_limited_to_the_view(continents_pack):
    """What the World list does not hold, such as a railway station, is shown only with some part in the map window (P4-T17az,
    DP230), which reaches beyond the scale distance to its corners. Cities and towns are the exception (P6-T123)."""
    s = start(continents_pack, 51.06, -1.31, 25000)
    s.set_current_feature("continent:europe")
    w = s._window()
    for i in contains_ids(s, held=False) - {i for i, _n in s.store.tree_children("continent:europe")}:
        if s.store.layer_of(i) == "towns":
            continue
        near = s.store.measure(s.store.feature(i), s.world.lat, s.world.lon)
        assert near is None or near.inside or s.store.in_window(near, w), i
    s.store.close()
