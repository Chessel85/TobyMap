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
