"""One thing listed once (P4-T17c; the PO's Phase 4 checklist 2.2, 3.4 and 8.7).

* A street whose parts are in two layers, such as Twyford's Church Lane, a road whose last part is a track, is one
  street: the osm-streets stage gives each part part_of, the same identifier, and Nearby, search and Passed over list
  it once. Each part keeps its own layer and type, so it is said as the part it is.
* Two features of one name and kind at one place, such as the two telephones OpenStreetMap has 30 centimetres apart
  by Winchester's Buttercross, are listed once.
* Swift's Lake, broken in OpenStreetMap by unnamed culverts, is one feature from the osm-waterways stage, so Nearby
  by Winchester Cathedral lists it once.
"""
import pytest
import shapely

from mapcore.session import MapSession
from mapcore.store.store import Store, listed_as, same_place
from mapdata.stages import pack_write
from mapdata.stages.write import drawing_shapes

D = 1 / 111_320   # a metre northwards, in degrees
E = D / 0.63      # a metre eastwards at latitude 51, in degrees
LAT, LON = 51.0, -1.3

LAYERS = [{"id": "streets", "name": "Streets", "geometry": "line", "group": "Streets", "switched_on": True},
          {"id": "paths", "name": "Paths", "geometry": "line", "group": "Streets", "switched_on": True},
          {"id": "street-furniture", "name": "Street furniture", "geometry": "point", "group": "Streets",
           "switched_on": True}]
LEVELS = [{"id": 0, "tolerance_m": 1, "min_km2": 0, "tile_level": 12, "view_km": 10}]
MEETS = [LON + 200 * E, LAT]


def _line(*points):
    return shapely.LineString([(LON + x * E, LAT + y * D) for x, y in points])


def _point(x, y):
    return shapely.Point(LON + x * E, LAT + y * D)


FEATURES = [
    # Church Lane: a residential street running east, whose last part, going south from its end, is a track.
    ({"id": "osm:w2951284", "layer": "streets", "type": "residential street", "name": "Church Lane",
      "part_of": "osm:w2951284", "meets": [MEETS]}, _line((0, 0), (200, 0))),
    ({"id": "osm:w48084831", "layer": "paths", "type": "track", "name": "Church Lane",
      "part_of": "osm:w2951284", "meets": [MEETS]}, _line((200, 0), (200, -100))),
    # Two telephones 30 centimetres apart, and a third 60 metres from them.
    ({"id": "osm:n2218513715", "layer": "street-furniture", "type": "telephone", "name": "Telephone"},
     _point(100, 50)),
    ({"id": "osm:n4368621336", "layer": "street-furniture", "type": "telephone", "name": "Telephone"},
     _point(100.3, 50)),
    ({"id": "osm:n665924937", "layer": "street-furniture", "type": "telephone", "name": "Telephone"},
     _point(160, 50)),
]


@pytest.fixture(scope="module")
def pack_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("listed-once") / "listed-once.pack"
    records = [dict(r) for r, _g in FEATURES]
    geoms = [g for _r, g in FEATURES]
    for r in records:
        r["area_km2"] = 0.0
    manifest = {"name": "listed-once", "sources": [{"name": "made up", "licence": "CC0", "date": "2026-12-01"}],
                "drawing_levels": LEVELS}
    pack_write.write(path, manifest, records, geoms, 1, say=lambda _line: None, layers=LAYERS,
                     drawing_geoms=drawing_shapes(records, geoms, LEVELS, lambda _line: None),
                     search={"sites": {}, "settings": {}})
    return path


@pytest.fixture
def store(pack_path):
    s = Store([pack_path])
    yield s
    s.close()


def _names(found):
    return [(str(n.area.name), n.area.id) for n in found]


# Church Lane ----------------------------------------------------------------------------------------------------

def test_the_parts_of_a_street_in_two_layers_are_listed_by_one_identifier(store):
    road, track = store.feature("osm:w2951284"), store.feature("osm:w48084831")
    assert listed_as(road) == listed_as(track) == "osm:w2951284"
    assert (road.layer, road.record["type"]) == ("streets", "residential street")
    assert (track.layer, track.record["type"]) == ("paths", "track")   # each part said as the part it is
    assert road.record["meets"] == track.record["meets"] == [MEETS]


def test_nearby_lists_church_lane_once_at_its_nearer_part(store):
    # 10 metres east of the track, 50 metres south of the road: the track is the nearer part.
    near = store.nearby(LAT - 30 * D, LON + 210 * E, 500, limit=20)
    lanes = [n for n in near if str(n.area.name) == "Church Lane"]
    assert len(lanes) == 1, _names(near)
    assert lanes[0].area.id == "osm:w48084831" and lanes[0].distance_m == pytest.approx(10, abs=0.5)


def test_passed_over_lists_church_lane_once(store):
    # A path going north-west across the track and then the road.
    path = [(LAT - 50 * D, LON + 250 * E), (LAT + 20 * D, LON + 150 * E)]
    crossed = [c for c in store.along_path(path, 20.0) if str(c.area.name) == "Church Lane"]
    assert len(crossed) == 1 and crossed[0].kind == "crossed"


def test_search_lists_church_lane_once(pack_path):
    s = MapSession(packs=[pack_path], saved_state={"lat": LAT, "lon": LON, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        found = s.search("church lane")
        assert [f["name"] for f in found] == ["Church Lane"], found
    finally:
        s.store.close()


# The telephones -------------------------------------------------------------------------------------------------

def test_two_telephones_at_one_place_are_one_and_the_one_60_metres_away_another(store):
    a, b, c = (store.feature(i) for i in ("osm:n2218513715", "osm:n4368621336", "osm:n665924937"))
    assert same_place(a, b) and not same_place(a, c)
    near = store.nearby(LAT, LON + 100 * E, 500, limit=20)
    phones = [n.area.id for n in near if str(n.area.name) == "Telephone"]
    assert phones == ["osm:n2218513715", "osm:n665924937"], _names(near)


def test_passed_lists_the_two_telephones_at_one_place_once(store):
    path = [(LAT + 40 * D, LON), (LAT + 40 * D, LON + 300 * E)]
    passed = [c.area.id for c in store.along_path(path, 20.0) if str(c.area.name) == "Telephone"]
    assert passed == ["osm:n2218513715", "osm:n665924937"]


# The regional test pack, from the samples -----------------------------------------------------------------------

BUTTERCROSS = (51.0614, -1.3133)
CATHEDRAL = (51.0607326, -1.3132458)


def test_nearby_at_the_buttercross_lists_its_telephone_once(test_region_pack):
    s = Store([test_region_pack])
    try:
        near = s.nearby(*BUTTERCROSS, 120, limit=200, layers={"street-furniture"})
        phones = [n for n in near if n.area.record.get("type") == "telephone"]
        assert [round(n.distance_m) for n in phones] == [52, 112], _names(phones)
    finally:
        s.close()


def test_nearby_by_the_cathedral_lists_swifts_lake_once(test_region_pack):
    s = Store([test_region_pack])
    try:
        near = s.nearby(*CATHEDRAL, 600, limit=500)
        assert [str(n.area.name) for n in near].count("Swift's Lake") == 1, _names(near)
    finally:
        s.close()
