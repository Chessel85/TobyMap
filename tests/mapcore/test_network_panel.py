"""Getting onto a line from the Information panel (P5-T2d; NAV-5, DP274, DP283; user experience description 5.5, 6).

Enter on a road, river or railway goes to its nearest point, on the network's own line, and makes it the current
feature, so N enters network mode there. In Bordering each neighbour opens to the nearest point of its border, "Its
border, 2 kilometres north-east"; Enter goes there and makes the neighbour current, so N goes round its border. Enter
on a stretch of coast goes to its nearest point and chooses the coast. In network mode, Enter on another line of the
same network keeps you in network mode, on that line.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}


def spoken(r):
    return [a["text"] for a in r.announcements if a["channel"] == "speech"]


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _items(s, group, open_=()):
    g = next(g for g in s.panel(open={group, *open_}) if g["id"] == group)
    return g["items"]


def _item(s, group, name):
    return next(i for i in _items(s, group) if i["label"].startswith(name + ","))


def _enter(s, group, item_id):
    return s.run("panel.go", item=item_id, group=group)


def _on_the_network(s, network_type, feature_id):
    on = s.store.network.nearest(s.world.lat, s.world.lon, network_type, within_m=5.0,
                                 accept=lambda k: feature_id in (k.feature, k.left, k.right))
    return on is not None and on.away_m < 1.0


# A road, river or railway ----------------------------------------------------------------------------------------

def test_enter_on_a_road_puts_you_on_it_ready_for_n(town):
    road = _item(town, "nearby", "North Avenue")
    r = _enter(town, "nearby", road["id"])
    assert spoken(r)[0].startswith("North Avenue. ")
    assert town.current_feature.id == road["id"]
    assert _on_the_network(town, "roads", road["id"])
    r = town.run("network.toggle")
    assert spoken(r)[0].startswith("Network mode. North Avenue, ")
    assert town.world.network.network_type == "roads"


def test_every_road_nearby_can_be_entered_after_enter(town):
    """However far the drawn line's point is from the network's own line, Enter puts you on the network. The
    roundabout's ring, "Tertiary road", is one junction in the network, not a line (P5-T1d; P5-T2m)."""
    for item in _items(town, "nearby"):
        if item["label"].startswith("Tertiary road"):
            continue
        _enter(town, "nearby", item["id"])
        r = town.run("network.toggle")
        assert town.world.network is not None, (item["label"], spoken(r))
        town.run("network.toggle")
        town._go_to(TOWN["lat"], TOWN["lon"], None, None)


# Staying in network mode (DP283) ---------------------------------------------------------------------------------

def test_enter_on_another_road_keeps_network_mode(town):
    _enter(town, "nearby", _item(town, "nearby", "North Avenue")["id"])
    town.run("network.toggle")
    west = _item(town, "nearby", "West Avenue")
    r = _enter(town, "nearby", west["id"])
    words = spoken(r)
    assert len(words) == 1 and "Left network mode" not in words[0]
    assert words[0].startswith("West Avenue. ") and "Network mode. " in words[0]
    w = town.world
    assert w.network is not None and w.network.network_type == "roads" and w.orientation == "free"
    assert _on_the_network(town, "roads", west["id"])
    # Leaving still puts back the orientation from before network mode.
    assert spoken(town.run("network.toggle")) == ["Left network mode. North-fixed."]


def test_enter_on_an_area_leaves_network_mode(town):
    _enter(town, "nearby", _item(town, "nearby", "North Avenue")["id"])
    town.run("network.toggle")
    hampshire = _item(town, "within", "Hampshire")
    r = _enter(town, "within", hampshire["id"])
    assert town.world.network is None and town.world.orientation == "north-fixed"
    assert spoken(r)[0].startswith("Left network mode. ")


# Borders and the coast, on the regional test pack ----------------------------------------------------------------

@pytest.fixture
def region(test_pack, test_region_pack):
    s = MapSession(packs=[test_pack, test_region_pack],
                   saved_state={"lat": 50.82, "lon": -1.59, "zoom_m": 1000, "step_m": 100})
    s.start()
    yield s
    s.store.close()


def _choose(s, layer):
    area = next(a for a in s.areas if a.layer == layer)
    s.set_current_feature(area.id)
    return area


def test_a_neighbour_opens_to_the_nearest_point_of_its_border_first(region):
    _choose(region, "parishes")   # Brockenhurst, whose neighbour is Denny Lodge
    denny = _item(region, "bordering", "Denny Lodge")
    assert denny["expandable"]
    children = next(i for i in _items(region, "bordering", {denny["id"]}) if i["id"] == denny["id"])["children"]
    first = children[0]
    assert first["id"] == f"border:{denny['id']}"
    assert first["label"].startswith("Nearest point, ") and first["label"].endswith(" north-east")
    assert any(c["label"].startswith("End of the border with Denny Lodge") for c in children[1:])


def test_enter_on_its_border_goes_there_and_n_goes_round_the_neighbour(region):
    _choose(region, "parishes")
    denny = _item(region, "bordering", "Denny Lodge")
    _items(region, "bordering", {denny["id"]})
    r = _enter(region, "bordering", f"border:{denny['id']}")
    assert spoken(r)[0].startswith("Nearest point on the border of Denny Lodge. ")
    assert region.current_feature.id == denny["id"]
    assert _on_the_network(region, "borders-parishes", denny["id"])
    r = region.run("network.toggle")
    assert region.world.network is not None and region.world.network.network_type == "borders-parishes"
    assert spoken(r)[0].startswith("Network mode, border of Denny Lodge. ")   # going round it (P5-T2l)
    assert region.world.network.area == denny["id"]


def test_enter_on_a_stretch_of_coast_chooses_the_coast(test_pack, test_region_pack):
    """The test pack's Hampshire is drawn coarsely, so its stretch of coast's nearest point is south of the regional
    pack's coverage, where there is no coast network: Enter goes to that nearest point, not half way along. The
    second half puts the stretch's point just inland of the Lymington coast, inside the coverage, as a stretch drawn
    finely would: Enter puts you on the coast network and N enters network mode on the coast, not on a border."""
    from mapcore.geo import geodesy

    s = MapSession(packs=[test_pack, test_region_pack],
                   saved_state={"lat": 50.745, "lon": -1.54, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        _choose(s, "counties")   # Hampshire, whose coast is here
        s.panel_sorts["bordering/heading:coast"] = "bearing"   # the first is then the stretch south of the coverage (P6-T103)
        stretch = next(i for i in _items(s, "bordering", {"heading:coast"})
                       for i in [i, *(i.get("children") or [])] if i["id"].startswith("stretch:"))
        _area, lat, lon, *_half = s._spots[("bordering", stretch["id"])]
        r = _enter(s, "bordering", stretch["id"])
        assert not r.toggle_items
        assert spoken(r)[0].startswith("Coast. ")
        assert (s.world.lat, s.world.lon) == (round(lat, 6), round(lon, 6))

        coast = s.store.network.nearest(50.745, -1.54, "coast", within_m=5000.0)
        inland = geodesy.step_meridian(coast.lat, coast.lon, 60.0)
        r = s._go_to_coast(stretch["id"], inland.lat, inland.lon)
        assert spoken(r)[0].startswith("Coast. ")
        on = s.store.network.nearest(s.world.lat, s.world.lon, "coast", within_m=5.0)
        assert on is not None and on.away_m < 1.0
        r = s.run("network.toggle")
        assert s.world.network is not None and s.world.network.network_type == "coast", spoken(r)
        assert spoken(r)[0].startswith("Network mode, coast. Facing ")   # P5-T13r
    finally:
        s.store.close()
