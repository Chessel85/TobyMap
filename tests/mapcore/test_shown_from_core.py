"""A "shown from" scale for each feature (P4-T17bh, DP237; NAV-13, INF-10, VIS-1).

The build gives each feature of a point or line layer its shown from scale, the widest scale at which it is shown,
shown_from_km in its record and in the feature table. The core shows a feature only at that scale or closer: in the
drawing, Nearby, Contained by, Overlapping and Passed over. Search, Bookmarks and Run report stay unlimited, and a
pack without the number shows every feature, as before.
"""
import math

import numpy as np
import pytest
import shapely

import mapcore.report as report_mod
from mapcore.layers.visible import VisibleRule, shown_at
from mapcore.packs import table
from mapcore.render import scene as scene_mod
from mapcore.session import MapSession
from mapcore.store.store import Store
from mapdata.stages import pack_write
from mapdata.stages.write import drawing_shapes

D = 1 / 111_320   # a metre northwards, in degrees
E = D / 0.63      # a metre eastwards at latitude 51, in degrees
LAT, LON = 51.0, -1.3

LAYERS = [{"id": "villages", "name": "Villages", "geometry": "point", "group": "Places", "switched_on": True,
           "max_zoom_m": 50000},
          {"id": "streets", "name": "Streets", "geometry": "line", "group": "Streets", "switched_on": True,
           "max_zoom_m": 50000}]
LEVELS = [{"id": 0, "tolerance_m": 1, "min_km2": 0, "tile_level": 12, "view_km": 10}]

FEATURES = [
    # Shown from 25 km, 2.5 km, and with no shown from scale, as in a pack built before P4-T17bh.
    ({"id": "v:big", "layer": "villages", "type": "village", "name": "Bigton", "shown_from_km": 25.0},
     shapely.Point(LON + 300 * E, LAT)),
    ({"id": "v:small", "layer": "villages", "type": "hamlet", "name": "Smallcombe", "shown_from_km": 2.5},
     shapely.Point(LON + 400 * E, LAT)),
    ({"id": "v:old", "layer": "villages", "type": "hamlet", "name": "Oldham Green"},
     shapely.Point(LON + 500 * E, LAT)),
    ({"id": "s:main", "layer": "streets", "type": "tertiary road", "name": "High Street", "shown_from_km": 25.0},
     shapely.LineString([(LON - 500 * E, LAT + 200 * D), (LON + 500 * E, LAT + 200 * D)])),
    ({"id": "s:lane", "layer": "streets", "type": "service road", "name": "Back Lane", "shown_from_km": 0.092},
     shapely.LineString([(LON - 500 * E, LAT - 200 * D), (LON + 500 * E, LAT - 200 * D)])),
]


@pytest.fixture(scope="module")
def pack_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("shown-from") / "shown-from.pack"
    records = [dict(r) for r, _g in FEATURES]
    geoms = [g for _r, g in FEATURES]
    for r in records:
        r["area_km2"] = 0.0
    manifest = {"name": "shown-from", "sources": [{"name": "made up", "licence": "CC0", "date": "2026-12-04"}],
                "drawing_levels": LEVELS}
    pack_write.write(path, manifest, records, geoms, 1, say=lambda _line: None, layers=LAYERS,
                     drawing_geoms=drawing_shapes(records, geoms, LEVELS, lambda _line: None),
                     search={"sites": {}, "settings": {}})
    return path


@pytest.fixture
def session(pack_path):
    s = MapSession(packs=[pack_path], saved_state={"lat": LAT, "lon": LON, "zoom_m": 10000, "step_m": 100})
    s.start()
    yield s
    s.store.close()


def started(pack_path, zoom_m):
    s = MapSession(packs=[pack_path], saved_state={"lat": LAT, "lon": LON, "zoom_m": zoom_m, "step_m": 100})
    s.start()
    return s


# The pack ---------------------------------------------------------------------------------------------------------

def test_the_feature_table_holds_each_features_shown_from_scale(pack_path):
    store = Store([pack_path])
    try:
        index = store._indexes[0]
        numbers, _boxes = index.boxes
        got = dict(zip(index.ids.tolist(), index._table.shown_from[numbers].tolist()))
    finally:
        store.close()
    assert got == {"v:big": 25.0, "v:small": 2.5, "v:old": math.inf, "s:main": 25.0, "s:lane": 0.092}


def test_shown_from_comes_back_exactly_and_is_there_when_no_feature_has_one():
    builder = table.TableBuilder()
    builder.add(0, {"id": "a", "layer": "x", "bbox": [0.0, 50.0, 0.0, 50.0], "shown_from_km": 0.092})
    builder.add(0, {"id": "b", "layer": "x", "bbox": [0.0, 50.0, 0.0, 50.0]})
    records = dict(builder.records())
    assert table.FeatureTable(records).shown_from.tolist() == [0.092, math.inf]
    plain = table.TableBuilder()   # no record has one: written all the same, as every part of format 6 is
    plain.add(0, {"id": "a", "layer": "x", "bbox": [0.0, 50.0, 0.0, 50.0]})
    records = dict(plain.records())
    assert table.FeatureTable(records).shown_from.tolist() == [math.inf]
    del records["table/shown_from"]   # as in a format 5 pack
    records["table"] = records["table"].replace(b',"shown_from":"i4e3"', b"")
    assert table.FeatureTable(records).shown_from is None


# The visible rule -------------------------------------------------------------------------------------------------

def test_a_feature_is_shown_at_its_shown_from_scale_and_closer_only():
    assert shown_at(25.0, 25_000) and shown_at(25.0, 10_000) and not shown_at(25.0, 50_000)
    assert shown_at(0.092, 91.44) and not shown_at(0.092, 100)   # 100 yards, stored rounded up to 92 metres
    assert shown_at(None, 10_000_000)   # no shown from scale: shown at every scale
    record = {"layer": "villages", "shown_from_km": 2.5}
    assert VisibleRule.big_enough(None, record, 2500) and not VisibleRule.big_enough(None, record, 5000)


def test_the_view_holds_only_features_shown_at_its_scale(session):
    assert session.visible.features(LAT, LON, 10_000) == {"v:big", "v:old", "s:main"}
    assert session.visible.features(LAT, LON, 2_500) == {"v:big", "v:small", "v:old", "s:main"}


def test_features_meeting_gives_those_its_scale_hides_apart(session):
    hidden = []
    box = (LON - 1000 * E, LAT - 1000 * D, LON + 1000 * E, LAT + 1000 * D)
    shown = session.visible.features_meeting(LAT, LON, 10_000, box, hidden=hidden)
    assert set(shown) == {"v:big", "v:old", "s:main"}
    assert sorted(hidden) == [("s:lane", "streets"), ("v:small", "villages")]


# Nearby, Passed over and the drawing ------------------------------------------------------------------------------

def test_nearby_lists_only_the_features_shown_at_its_scale(session):
    near = session.store.nearby(LAT, LON, 5_000, limit=20, shown_m=10_000)
    assert {n.area.id for n in near} == {"v:big", "v:old", "s:main"}
    near = session.store.nearby(LAT, LON, 5_000, limit=20)   # Search and Bookmarks ask with no scale
    assert {n.area.id for n in near} == {"v:big", "v:small", "v:old", "s:main", "s:lane"}


def test_the_nearby_group_follows_the_scale(pack_path):
    def nearby(zoom_m):
        s = started(pack_path, zoom_m)
        try:
            group = next(g for g in s.panel(open={"nearby"}) if g["id"] == "nearby")
            return {i["id"] for i in group["items"]}
        finally:
            s.store.close()

    wide = nearby(10_000)
    assert "v:big" in wide and {"v:small", "s:lane"}.isdisjoint(wide)
    assert "v:small" in nearby(2_500)


def test_passed_over_leaves_out_a_feature_its_scale_hides(session):
    path = [(LAT - 500 * D, LON), (LAT + 500 * D, LON)]   # north across Back Lane and High Street
    zoom = 1_000

    def accept(area):
        return session.visible.big_enough(session.layers.get(area.layer), area.record, zoom)

    crossed = {c.area.id for c in session.store.along_path(path, 20.0, accept=accept)}
    assert crossed == {"s:main"}


def test_the_drawing_draws_only_the_features_shown_at_its_scale(session):
    builder = scene_mod.SceneBuilder(session.store)
    rho = 2_000 / 6_371_008.8

    def drawn(zoom_km):
        _geoms, feats, *_rest = builder._collect(LAT, LON, rho, zoom_km)
        return {f[0] for f in feats}

    assert drawn(10.0) == {"v:big", "v:old", "s:main"}
    assert drawn(0.05) == {"v:big", "v:small", "v:old", "s:main", "s:lane"}


# Contained by keeps them in its report ----------------------------------------------------------------------------

def test_contained_by_lists_only_what_its_scale_shows_and_its_report_holds_the_rest(test_region_pack):
    def villages(hide: bool):
        s = MapSession(packs=[test_region_pack], saved_state={"lat": 51.0614, "lon": -1.3133, "zoom_m": 10000,
                                                              "step_m": 1000})
        s.start()
        try:
            if hide:   # every village shown only from 5 km, as the build gives them where villages are crowded
                index = s.store._indexes[0]
                index.boxes
                found = index._table
                layer_names, codes = index.layer_codes()
                found.shown_from = np.where(codes == layer_names.index("villages"), 5.0, math.inf)
            s.set_current_feature(next(a for a in s.areas if a.layer == "districts").id)   # Winchester
            group = next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")
            heading = next((h for h in group["items"] if h["id"] == "heading:villages"), None)
            shown, held = set(), set()
            for c in heading["children"] if heading is not None else ():
                if report_mod.is_report_line(c["id"]):
                    held |= set(s._reports.lists[c["id"]][3])
                else:
                    shown.add(c["id"])
            return shown, held
        finally:
            s.store.close()

    before, _ = villages(hide=False)
    assert before
    shown, held = villages(hide=True)
    assert not shown and before <= held   # none listed at 10 km, every one still in the report
