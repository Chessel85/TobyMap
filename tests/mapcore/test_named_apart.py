"""Two areas of one name (DP242, the PO, 4 December 2026; one rule, P5-T8b, DP249, 14 December 2026).

Malta the country keeps its name, as people say it, and holds Malta the island: Within lists "Malta, island" and
"Malta, country", with their kinds. Space says a name once in the place, however many areas have it and whether or
not they are the same land: "Port Region, Malta, Maltese Islands", as at St Peter Port it says Guernsey once.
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


def test_space_says_a_name_once_and_keeps_the_first_id(session):
    said = session._said_apart([PORT, COUNTRY, ISLAND])
    assert [a.name for a in said] == ["Port Region", "Malta"]
    assert [a.id for a in said] == ["osm:r1", "osm:r365307"]


def test_malta_and_guernsey_are_said_by_one_rule(session):
    # Guernsey's island and region are the same land and the country is the region's parent; Malta's island is not
    # the same land as its country. Both are said once (P5-T8b, DP249).
    spp = area("osm:r12346049", "St Peter Port", "county", "counties", 8.0)
    region = area("osm:r1711291", "Guernsey", "region", "regions", 65.0, parent="osm:r270009")
    country = area("osm:r270009", "Guernsey", "country", "countries", 79.0)
    island = area("osm:r3064410", "Guernsey", "island", "islands", 64.0)
    assert [a.name for a in session._said_apart([spp, region, country, island])] == ["St Peter Port", "Guernsey"]
    assert [a.name for a in session._said_apart([PORT, COUNTRY, ISLAND])] == ["Port Region", "Malta"]


def test_a_name_is_said_once_whatever_its_case(session):
    hawaii = area("osm:r166563", "Hawaii", "state of the United States", "regions", 28311.0)
    other = area("osm:r9", "HAWAII", "island", "islands", 10432.0)
    assert [a.id for a in session._said_apart([hawaii, other])] == ["osm:r166563"]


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
