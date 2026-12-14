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


def test_any_list_says_the_kind_of_two_features_of_one_name(session, monkeypatch):
    # St Peter Port, the town and the parish, in Nearby or any other list (P5-T8c, DP248).
    from mapcore import panel as panel_table
    town = area("osm:n1", "St Peter Port", "town", "towns", 3.0)
    parish = area("osm:r9", "St Peter Port", "parish of Guernsey", "parishes", 9.0)
    other = area("osm:r10", "Castel", "parish of Guernsey", "parishes", 9.0)
    features = {a.id: a for a in (town, parish, other)}
    monkeypatch.setattr(session.store, "feature", features.get)
    items = [panel_table.item(a.id, f"{a.name}, 1 kilometre north", a.name, 1000.0, 0.0) for a in (town, parish, other)]
    heading = panel_table.heading("x", "Places 3", items[:2], name="Places")
    session._apart_items([heading, items[2]])
    assert [i["label"] for i in items] == [
        "St Peter Port, town, 1 kilometre north", "St Peter Port, parish of Guernsey, 1 kilometre north",
        "Castel, 1 kilometre north"]


def test_the_same_feature_twice_is_left_alone(session, monkeypatch):
    from mapcore import panel as panel_table
    river = area("osm:r5", "Itchen", "river", "rivers", 0.0)
    monkeypatch.setattr(session.store, "feature", {river.id: river}.get)
    items = [panel_table.item(river.id, "Itchen, crossed", "Itchen", 1.0, 0.0) for _ in range(2)]
    session._apart_items(items)
    assert [i["label"] for i in items] == ["Itchen, crossed", "Itchen, crossed"]


def test_physical_features_are_said_by_size_as_within_lists_them(session):
    # Within lists the North European Plain before the British Isles, as it is the smaller; Space said them the other
    # way, by their layers' order. Size decides (P5-T8d, DP250).
    def sized(*a, **k):
        x = area(*a, **k)
        x.rank = 0
        return x
    isles = sized("osm:r1", "British Isles", "island group", "island-groups", 315000.0)
    plain = sized("osm:r2", "North European Plain", "physical region", "physical-regions", 200000.0)
    jersey = sized("osm:r3", "Jersey", "country", "countries", 118.0)
    europe = sized("osm:r4", "Europe", "continent", "continents", 10_000_000.0)
    said = session._said_order([jersey, isles, plain, europe])
    assert [a.name for a in said] == ["Jersey", "North European Plain", "British Isles", "Europe"]


def test_a_heading_says_how_many_are_shown_of_how_many(session):
    # "Rivers, 2 of 23 shown" where the list is limited; "Rivers 2" where it shows every one (P5-T8f, DP253).
    some = [{"id": "a"}, {"id": "b"}, {"id": "report", "report": True}]
    assert session._heading_count("Rivers", some, 23) == "Rivers, 2 of 23 shown"
    assert session._heading_count("Rivers", some[:2], 2) == "Rivers 2"
