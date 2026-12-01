"""A road is found by its name and by its number (P4-T17d; the PO's Phase 4 checklist 8.8).

Winchester's Jewry Street is part of the B3040, which the osm-streets stage joins by its number and names "B3040",
as no one name is on most of its ways. Searching for "jewry street" found only a bus stop, a post box and a car park
named after it. The stage now keeps the names of the streets a numbered road runs along (street_names), and the
search index files the road under each, so it is one result, found as Jewry Street. A named street with a number is
found by its number too.
"""
import pytest
import shapely

from mapcore.store.store import Store
from mapdata.stages import pack_write
from mapdata.stages.write import drawing_shapes

D = 1 / 111_320   # a metre northwards, in degrees
E = D / 0.63      # a metre eastwards at latitude 51, in degrees
LAT, LON = 51.06, -1.32

LAYERS = [{"id": "main-roads", "name": "Main roads", "geometry": "line", "group": "Streets", "switched_on": True},
          {"id": "streets", "name": "Streets", "geometry": "line", "group": "Streets", "switched_on": True},
          {"id": "stops", "name": "Stops", "geometry": "point", "group": "Streets", "switched_on": True}]
LEVELS = [{"id": 0, "tolerance_m": 1, "min_km2": 0, "tile_level": 12, "view_km": 10}]
B3040 = "osm:w2786022"


def _line(*points):
    return shapely.LineString([(LON + x * E, LAT + y * D) for x, y in points])


FEATURES = [
    # The B3040, stored under its number, along Jewry Street and High Street.
    ({"id": B3040, "layer": "main-roads", "type": "secondary road", "name": "B3040", "ref": "B3040",
      "street_names": ["Jewry Street", "High Street"]}, _line((0, 0), (0, 300), (-500, 300))),
    # A bus stop named after the street.
    ({"id": "osm:n14177807045", "layer": "stops", "type": "bus stop", "name": "Jewry Street"},
     shapely.Point(LON + 5 * E, LAT + 100 * D)),
    # A street stored under its name, with a number.
    ({"id": "osm:w1001", "layer": "streets", "type": "tertiary road", "name": "Southgate Street", "ref": "C12"},
     _line((0, -400), (0, -100))),
]


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    path = tmp_path_factory.mktemp("road-names") / "road-names.pack"
    records = [dict(r) for r, _g in FEATURES]
    geoms = [g for _r, g in FEATURES]
    for r in records:
        r["area_km2"] = 0.0
    manifest = {"name": "road-names", "sources": [{"name": "made up", "licence": "CC0", "date": "2026-12-01"}],
                "drawing_levels": LEVELS}
    pack_write.write(path, manifest, records, geoms, 1, say=lambda _line: None, layers=LAYERS,
                     drawing_geoms=drawing_shapes(records, geoms, LEVELS, lambda _line: None),
                     search={"sites": {}, "settings": {}})
    s = Store([path])
    yield s
    s.close()


def test_a_road_stored_under_its_number_is_found_by_its_street_name_once(store):
    found = store.search("jewry street")
    roads = [f for f in found if f.id == B3040]
    assert len(roads) == 1
    assert roads[0].name == "B3040" and roads[0].via == "Jewry Street"
    assert "osm:n14177807045" in [f.id for f in found]


def test_a_numbered_road_is_still_found_by_its_number(store):
    found = store.search("b3040")
    assert [f.id for f in found] == [B3040] and found[0].via == ""


def test_a_named_street_is_found_by_its_number(store):
    found = store.search("c12")
    assert [f.id for f in found] == ["osm:w1001"] and found[0].via == "C12"
    assert [f.id for f in store.search("southgate street")] == ["osm:w1001"]
