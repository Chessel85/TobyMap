"""Contains across packs (P4-T17g; INF-4, PLT-4, AD-14).

Exmoor, of the world pack's mountain ranges, contained nothing with the England pack open: its villages, farms and
streets are the England pack's, and the build stores what is inside what only within one pack, so no village's
stored "in" names Exmoor. A feature that no pack holds together with the area is now inside it by its shape: its
point, or its box wholly in the area's shape, or at least 99.5 percent of its real shape, as the build allows.

The test packs: the New Forest district only the regional pack holds, and Brockenhurst station only the world pack
holds, which lies inside the district.
"""
import pytest

from mapcore.report import PANEL_FIRST
from mapcore.session import MapSession

NEW_FOREST_DISTRICT = "osm:r129306"   # only in the regional pack
BROCKENHURST = "osm:n6076836207"      # a station, only in the world pack
LYMINGTON_PARISH = "osm:r3949115"     # only in the regional pack, inside the district
HERE = {"lat": 50.8167, "lon": -1.5734, "zoom_m": 25000, "step_m": 1000}


@pytest.fixture
def both(test_pack, test_region_pack):
    s = MapSession(packs=[test_pack, test_region_pack], saved_state=dict(HERE))
    s.start()
    s.set_current_feature(NEW_FOREST_DISTRICT)
    yield s
    s.store.close()


def test_the_packs_hold_them_apart(both):
    st = both.store
    assert st.packs_of(NEW_FOREST_DISTRICT).isdisjoint(st.packs_of(BROCKENHURST))
    assert NEW_FOREST_DISTRICT not in st.relationships(BROCKENHURST).get("in", ())


def test_an_area_of_one_pack_contains_a_feature_of_the_other(both):
    s = both
    district = s.store.feature(NEW_FOREST_DISTRICT)
    kinds = s._contained(district)
    listed = {n.area.id for nears in kinds.values() for n in nears}
    assert BROCKENHURST in listed
    assert LYMINGTON_PARISH in listed   # its own pack's contents are still listed, by the stored "in"
    assert len(listed) == sum(len(v) for v in kinds.values())   # each once


def test_by_shape_only_what_lies_inside(both):
    st = both.store
    district = st.feature(NEW_FOREST_DISTRICT)
    station = st.feature(BROCKENHURST)
    assert st.wholly_in_by_shape(district, [station]) == {BROCKENHURST}
    # Wiltshire lies north of the New Forest, away from the station.
    wiltshire = next(f for f in st.search("Wiltshire", limit=10) if f.layer == "counties")
    assert st.wholly_in_by_shape(st.feature(wiltshire.id), [station]) == set()


def test_the_last_line_counts_them_too(both):
    st = both.store
    district = st.feature(NEW_FOREST_DISTRICT)
    assert st.count_wholly_in(district, [BROCKENHURST]) == 1


def test_within_the_limit(both):
    kinds, _more = both._contained_upto(both.store.feature(NEW_FOREST_DISTRICT), PANEL_FIRST)
    assert all(len(v) <= PANEL_FIRST for v in kinds.values())
