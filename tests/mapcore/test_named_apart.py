"""Two areas of one name that are not the same land, said apart by their kinds (DP242, the PO, 4 December 2026).

Malta the country keeps its name, as people say it, and holds Malta the island: Within lists "Malta, island" and
"Malta, country", and Space says "Malta the country, Malta the island". The same land under one name is still said
once (DP198), and a name said once has no kind added.
"""
import types

import pytest

from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}


@pytest.fixture
def session(test_pack, monkeypatch):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    monkeypatch.setattr(s, "_type_text", lambda a: a.kind)
    yield s
    s.store.close()


def area(identifier, name, kind, layer, km2, **record):
    return types.SimpleNamespace(id=identifier, name=name, kind=kind, layer=layer, area_km2=km2, record=record)


ISLAND = area("osm:r7118334", "Malta", "island", "islands", 246.0)
COUNTRY = area("osm:r365307", "Malta", "country", "countries", 316.0)
PORT = area("osm:r1", "Port Region", "region of Malta", "regions", 30.0)


def test_within_says_the_kind_of_each_area_whose_name_another_has(session):
    assert session._named_apart([PORT, ISLAND, COUNTRY]) == {
        "osm:r1": "Port Region", "osm:r7118334": "Malta, island", "osm:r365307": "Malta, country"}


def test_a_name_said_once_has_no_kind(session):
    assert session._named_apart([PORT, COUNTRY]) == {"osm:r1": "Port Region", "osm:r365307": "Malta"}


def test_space_says_each_with_its_kind_and_keeps_the_ids(session):
    said = session._said_apart([PORT, ISLAND, COUNTRY])
    assert [a.name for a in said] == ["Port Region", "Malta the island", "Malta the country"]
    assert [a.id for a in said] == ["osm:r1", "osm:r7118334", "osm:r365307"]


def test_the_same_land_under_one_name_is_said_once_without_a_kind(session):
    # Hawaii the region and Hawaii the distant part of the United States, within 1% of each other's size (DP191).
    region = area("osm:r166563", "Hawaii", "state of the United States", "regions", 28311.0)
    part = area("osm:r148838#hawaii", "Hawaii", "distant part", "countries", 28320.0)
    said = session._said_apart([region, part])
    assert [a.name for a in said] == ["Hawaii", "Hawaii"]   # unchanged: describer.said_once says it once


def test_the_same_land_twin_is_left_out_when_its_name_is_said_apart(session):
    # Malta the region, the same land as the country, beside Malta the island: the island and one Malta are said.
    region = area("osm:r2", "Malta", "region of Malta", "regions", 316.1, parent="osm:r365307")
    said = session._said_apart([ISLAND, region, COUNTRY])
    assert [a.name for a in said] == ["Malta the island", "Malta the region of Malta"]
