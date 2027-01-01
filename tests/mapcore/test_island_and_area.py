"""P4-T17ab (R3, the PO's notes on checklist steps 14.4 and 14.9): an island and a political area of one name that
are the same land, such as the Isle of Wight the island and the county, are one place to the user. Where kinds are
said, both are said, "island and county of England"; search finds it under either kind.

The test pack has the Isle of Wight county but not the island, so the island is made up here and joined to the
county by the stored relationship "same", as the build joins them."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from mapcore.session import MapSession
from mapcore.store.store import Found

COUNTY = "osm:r154350"   # the Isle of Wight, the county, in the test pack
ISLAND = "test:island"
GROUP = "test:group"


@pytest.fixture
def wight(test_pack, monkeypatch):
    s = MapSession(packs=[test_pack], saved_state={"lat": 50.67, "lon": -1.30, "zoom_m": 5000, "step_m": 100})
    s.start()
    county = s.store.feature(COUNTY)
    assert county is not None and county.name == "Isle of Wight"
    made = {
        ISLAND: SimpleNamespace(id=ISLAND, name="Isle of Wight", layer="islands", rank=5, area_km2=369.0,
                                record={"id": ISLAND, "layer": "islands", "bbox": [-1.59, 50.57, -1.07, 50.77]}),
        GROUP: SimpleNamespace(id=GROUP, name="Wight Isles", layer="island-groups", rank=4, area_km2=400.0,
                               record={"id": GROUP, "layer": "island-groups", "bbox": [-1.6, 50.5, -1.0, 50.8]}),
    }
    same = {COUNTY: [ISLAND, GROUP], ISLAND: [COUNTY], GROUP: [COUNTY]}
    feature, relationships, layer_of = s.store.feature, s.store.relationships, s.store.layer_of
    monkeypatch.setattr(s.store, "feature", lambda i: made[i] if i in made else feature(i))
    monkeypatch.setattr(s.store, "layer_of", lambda i: made[i].layer if i in made else layer_of(i))
    monkeypatch.setattr(s.store, "relationships",
                        lambda i: {**relationships(i), "same": same[i]} if i in same else relationships(i))
    box_like = s.store.box_like   # the made-up island is in no feature table: the county's box is said to have one
    monkeypatch.setattr(s.store, "box_like", lambda box, layers: box == county.record["bbox"] or box_like(box, layers))
    s.made = made
    yield s
    s.store.close()


def test_the_county_and_the_island_are_each_said_with_both_kinds(wight):
    county = wight.store.feature(COUNTY)
    assert wight._type_text(county) == "island and county of England"
    assert wight._type_text(wight.made[ISLAND]) == "island and county of England"


def test_an_area_of_another_name_is_not_joined(wight):
    # Wight Isles is the same land in this made-up case, but not the same name: it keeps its own kind.
    assert wight._type_text(wight.made[GROUP]) == "group of islands"


def test_details_say_both_kinds(wight):
    wight.selected = COUNTY
    lines = wight.details()
    assert "Type: island and county of England" in lines


def test_a_layer_that_is_off_is_not_said_as_a_kind(wight, monkeypatch):
    get = wight.layers.get   # the test pack has no islands layer: one stands in, switched off
    monkeypatch.setattr(wight.layers, "get", lambda i: SimpleNamespace(on=False) if i == "islands" else get(i))
    assert wight._type_text(wight.store.feature(COUNTY)) == "county of England"


def test_search_says_the_one_result_with_both_kinds(wight):
    labels = [r["label"] for r in wight.search("Isle of Wight", limit=3)]
    assert labels[0] == "Isle of Wight, England, United Kingdom, island and county of England"


def test_search_narrowed_to_islands_finds_it_through_the_county(wight):
    """The search index holds the county alone, as the build lists the same land once; narrowed to the islands, the
    island is found in its place, going to the island."""
    r = wight.run("search.query", text="Isle of Wight", scope="layer:islands")
    assert r.found["lines"][:1] == ["Isle of Wight, England, United Kingdom, island and county of England"]
    assert r.found["ids"][:1] == [ISLAND]


def test_search_narrowed_to_counties_still_finds_the_county(wight):
    r = wight.run("search.query", text="Isle of Wight", scope="layer:counties")
    assert r.found["ids"][:1] == [COUNTY]


def test_search_with_counties_off_finds_the_island(wight, monkeypatch):
    wight.run("layers.set", layer="counties", field="on", value=False)
    active = wight.layers.active   # the test pack has no islands layer: it is counted as on
    monkeypatch.setattr(wight.layers, "active", lambda: active() | {"islands"})
    found = wight.search("Isle of Wight", limit=3)
    assert found[0]["id"] == ISLAND and found[0]["label"] == "Isle of Wight, England, United Kingdom, island"


def test_a_result_of_a_layer_not_asked_for_with_no_partner_is_left_out(wight, monkeypatch):
    """Asking the store for the political layers too, to find an island through its county, never lets another
    county into a search narrowed to the islands."""
    other = Found(0, "osm:r58447", "England", "regions", 9, 52.0, -1.0, "England, United Kingdom", "", 0, 1.0)
    monkeypatch.setattr(wight.store, "search", lambda *a, **k: [other])
    assert wight.search("England", layers={"islands"}) == []


def test_box_like_finds_a_feature_of_nearly_the_same_box_from_the_feature_table(test_pack):
    """The check made before a political area's relationships are read: the test pack has no islands, so its
    counties stand in."""
    from mapcore.store.store import Store

    store = Store(test_pack)
    try:
        wight = store.feature(COUNTY).record["bbox"]
        assert store.box_like(wight, ("counties",))
        w, s, e, n = wight   # moved half its width east: the county reaches out of it, past the margin
        assert not store.box_like([w + (e - w) / 2, s, e + (e - w) / 2, n], ("counties",))
        assert not store.box_like([-40.0, 30.0, -39.0, 31.0], ("counties",))   # the open Atlantic
        assert not store.box_like(wight, ("islands",))   # no such layer in the test pack
    finally:
        store.close()
