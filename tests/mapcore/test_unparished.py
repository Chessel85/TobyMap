"""Land in no parish is never said, left out of Within, and not searched for (P5-T8a, DP243)."""
import types

import pytest

from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    yield s
    s.store.close()


def area(identifier, name, layer, km2):
    return types.SimpleNamespace(id=identifier, name=name, layer=layer, area_km2=km2, record={})


def test_unparished_area_is_not_said(session):
    gap = area("unparished:osm:r1", "Unparished area", "parishes", 5.0)
    town = area("osm:r2", "Winchester", "districts", 600.0)
    assert [a.name for a in session._said([gap, town])] == ["Winchester"]


def test_unparished_area_is_not_searched_for(session):
    assert not [f for f in session.store.search("Unparished area") if f.id.startswith("unparished:")]


def test_the_index_leaves_it_out():
    from mapdata.stages import search_index
    recs = [{"id": "unparished:osm:r1", "layer": "parishes", "name": "Unparished area", "type": "unparished area"},
            {"id": "osm:r2", "layer": "districts", "name": "Winchester", "type": "district"}]
    ids = {row[2] for row in search_index.rows(recs, None, {})}
    assert ids == {"osm:r2"}


# Nearby and Contained by too (P5-T13ab; checklist 14.4) ------------------------------------------------------------

WINCHESTER = "osm:r127238"               # the City of Winchester, a district of the regional test pack
HAMPSHIRE = "osm:r172799"


@pytest.fixture
def winchester(test_region_pack):
    s = MapSession(packs=[test_region_pack], saved_state={"lat": 51.0615, "lon": -1.3135, "zoom_m": 25000,
                                                          "step_m": 1000})
    s.start()
    yield s
    s.store.close()


@pytest.mark.parametrize("holder", [WINCHESTER, HAMPSHIRE])
def test_contained_by_leaves_it_out(winchester, holder):
    s = winchester
    listed = {n.area.id for nears in s._contained(s.store.feature(holder)).values() for n in nears}
    assert listed and not [i for i in listed if i.startswith("unparished:")]


def test_nearby_leaves_it_out(test_region_pack):
    """Just beyond each edge of its box, at 2.5 kilometres, where Nearby would list it as an area you are not in."""
    s = MapSession(packs=[test_region_pack], saved_state={"lat": 51.0615, "lon": -1.3135, "zoom_m": 2500,
                                                          "step_m": 100})
    s.start()
    s.settings.set("nearby_count", 30)
    west, south, east, north = s.store.feature(f"unparished:{WINCHESTER}").record["bbox"]
    middle_lat, middle_lon = (south + north) / 2, (west + east) / 2
    for lat, lon in ((middle_lat, east + 0.003), (middle_lat, west - 0.003), (north + 0.003, middle_lon),
                     (south - 0.003, middle_lon), (middle_lat, middle_lon)):
        s.world.lat, s.world.lon = lat, lon
        s.areas = s._here()
        s._panel_cache = None
        items = s._panel_base()["groups"]["nearby"]["items"]
        assert items and not [i for i in items if str(i["id"]).startswith("unparished:")], (lat, lon)
    s.store.close()
