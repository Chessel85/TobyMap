"""Contained by's Run report decides as its own list does (P4-T17au, after P4-T17f).

The features a heading leaves out, which its Run report line holds, were judged inside by their boxes alone when
the current area's contents are not stored (an area outside the world tree's layers, such as a national park or a
group of islands). A sea place made from a large area is only a point in the pack: the Gulf of Saint-Malo's point
lies among the Channel Islands, so the report listed the gulf, though the build had found it is not inside them.
Now a feature that a pack holds together with the current area is decided by what that pack stores, the build's
"in" from the real shapes; only a feature no pack holds with it is decided by its box.
"""
import numpy as np
import pytest

from mapcore.store.store import Store

NEW_FOREST_PARK = "osm:r2678988"


@pytest.fixture
def region(test_region_pack):
    store = Store([test_region_pack])
    yield store
    store.close()


def _ids_in_box(store, box, inside=True):
    """The regional pack's features whose boxes lie in the box (inside) or wholly outside it."""
    index = store._indexes[0]
    b = np.asarray(index.boxes[1], dtype=float)
    w, s, e, n = box
    within = (b[:, 0] >= w) & (b[:, 1] >= s) & (b[:, 2] <= e) & (b[:, 3] <= n)
    beyond = (b[:, 2] < w) | (b[:, 0] > e) | (b[:, 3] < s) | (b[:, 1] > n)
    ids = index.ids
    return [ids[k] for k in np.flatnonzero(within if inside else beyond).tolist()]


def test_the_report_agrees_with_what_the_pack_stores(region):
    park = region.feature(NEW_FOREST_PARK)
    candidates = [i for i in _ids_in_box(region, park.record["bbox"]) if i != park.id]
    rels = region._indexes[0].pack.relationships_passing(candidates)
    stored = [i for i in candidates if park.id in rels[i].get("in", ())]
    assert stored, "the test needs features stored as inside the New Forest"
    assert set(region.wholly_in_ids(park, candidates)) == set(stored)


def test_a_feature_stored_as_not_inside_is_left_out_whatever_its_box(region, monkeypatch):
    park = region.feature(NEW_FOREST_PARK)
    candidates = [i for i in _ids_in_box(region, park.record["bbox"]) if i != park.id]
    assert region.wholly_in_ids(park, candidates), "the test needs features inside the New Forest"
    pack = region._indexes[0].pack
    real = pack.relationships_passing
    monkeypatch.setattr(pack, "relationships_passing", lambda identifiers: {i: {} for i in real(identifiers)})
    assert region.wholly_in_ids(park, candidates) == []


def test_a_feature_stored_as_inside_is_listed_though_its_box_is_beyond(region, monkeypatch):
    park = region.feature(NEW_FOREST_PARK)
    outside = _ids_in_box(region, park.record["bbox"], inside=False)[0]
    pack = region._indexes[0].pack
    real = pack.relationships_passing

    def inside(identifiers):
        got = real(identifiers)
        return {i: ({**got[i], "in": [park.id]} if i == outside else got[i]) for i in got}

    assert region.wholly_in_ids(park, [outside]) == []
    monkeypatch.setattr(pack, "relationships_passing", inside)
    assert region.wholly_in_ids(park, [outside]) == [outside]
