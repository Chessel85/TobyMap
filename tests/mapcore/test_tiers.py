"""Tiers, and constituent countries (P3-T17, DP165; NAV-4, LOC-2, LOC-3, VIS-1).

England, Scotland, Wales and Northern Ireland are constituent countries of the United
Kingdom, a tier between country and county, though OSM gives them level 4 as it does the
French regions. Each area's tier is in its record, from the tiers record of the writing
stage. Details says it; the order of the areas at a point uses it; and the regions are
not painted on the map unless "Draw the borders of regions" is on.
"""
import pytest

from mapcore.session import MapSession
from mapcore.store.store import Area, most_specific_first

BASINGSTOKE = {"lat": 51.27, "lon": -1.09, "zoom_m": 25000, "step_m": 25000}   # Hampshire, England
ENGLAND, BRITTANY, HAMPSHIRE, UK = "osm:r58447", "osm:r102740", "osm:r172799", "osm:r62149"


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(BASINGSTOKE))
    s.start()
    yield s
    s.store.close()


def details_type(session, item):
    session.set_current_feature(item)
    return next(line for line in session.details().splitlines() if line.startswith("Type: "))


def test_each_area_has_its_tier_and_the_pack_lists_the_tiers(session):
    assert session.store.tiers == ["country", "constituent_country", "region", "county", "district", "parish"]
    tier = {i: session.store.feature(i).record["tier"] for i in (UK, ENGLAND, BRITTANY, HAMPSHIRE)}
    assert tier == {UK: "country", ENGLAND: "constituent_country", BRITTANY: "region", HAMPSHIRE: "county"}


def test_in_hampshire_within_lists_hampshire_england_and_the_united_kingdom_in_order(session):
    # The test pack has no continents layer; on the world pack Europe follows (mapdata inspect).
    session.panel_sorts["within"] = "natural"   # smallest first
    within = [i["name"] for g in session.panel() if g["id"] == "within" for i in g["items"]]
    assert within == ["Hampshire", "England", "United Kingdom"]
    assert spoken(session.press("Space")) == ["Hampshire, England, United Kingdom"]


def test_englands_details_say_constituent_country_of_the_united_kingdom(session):
    assert details_type(session, ENGLAND) == "Type: constituent country of the United Kingdom"


def test_brittanys_details_say_region_of_france(session):
    assert details_type(session, BRITTANY) == "Type: region of France"


def test_hampshires_details_say_county_of_england(session):
    assert details_type(session, HAMPSHIRE) == "Type: county of England"


def test_a_countrys_details_say_country(session):
    assert details_type(session, UK) == "Type: country"


def test_a_pack_without_tiers_says_the_layers_word(session):
    rec = dict(session.store.feature(ENGLAND).record)
    rec.pop("tier")
    assert session._type_text(Area(0, 0, rec)) == "first-level division"


@pytest.mark.parametrize("name, said", [
    ("United Kingdom", "the United Kingdom"), ("United States", "the United States"), ("France", "France"),
    ("Isle of Wight", "the Isle of Wight"), ("The Gambia", "the Gambia"), ("Solomon Islands", "the Solomon Islands"),
    ("England", "England"), ("Netherlands", "the Netherlands"),
])
def test_a_name_after_of_takes_the_where_it_should(name, said):
    from mapcore.describe import words

    assert words.name_after_of(name) == said


def test_where_two_tiers_share_a_rank_the_lower_tier_comes_first():
    tiers = ["country", "constituent_country", "region", "county", "district", "parish"]

    def area(i, tier, km2):
        return Area(0, 0, {"id": i, "layer": "regions", "rank": 4, "area_km2": km2, "tier": tier,
                           "names": {"en": i}})
    big_region = area("a region", "region", 200_000.0)
    small_cc = area("a constituent country", "constituent_country", 10_000.0)
    no_tier = area("an old area", None, 1.0)
    assert [a.id for a in most_specific_first([small_cc, no_tier, big_region], tiers)] == [
        "a region", "a constituent country", "an old area"]
    # With no tiers, the smallest first, as before.
    assert [a.id for a in most_specific_first([small_cc, no_tier, big_region])] == [
        "an old area", "a constituent country", "a region"]


# The regions in the political view (VIS-1, DP165, P3-T23, DP198) ----------------------------------------

def _at(session, zoom_m):
    session.world.zoom_index = session.world.zoom_list.index(zoom_m)
    session.areas = session._here()   # as a zoom command does


def test_draw_the_borders_of_regions_is_gone(session):
    # The most detailed of the countries, regions and counties shown has the colours (DP198).
    assert "map_region_borders" not in session.settings.values


def test_the_regions_are_painted_in_colours_over_their_country_with_the_country_borders_thicker(session):
    _at(session, 500000)   # England is the current area here, as the counties' zoom range is passed
    assert session.areas[0].id == ENGLAND
    frame = session.scene(800, 600)
    regions = {a for a in frame["shape_area"] if session.store.feature(a).layer == "regions"}
    assert ENGLAND in regions and len(regions) > 1
    from mapcore.render.scene import CLEAR_STYLE, OCEAN_STYLE, THICK_OUTLINE, THIN_OUTLINE

    colours = {frame["shape_style"][i] for i, a in enumerate(frame["shape_area"]) if a in regions}
    assert colours and all(0 <= c < OCEAN_STYLE for c in colours), "filled in the land colours"
    assert CLEAR_STYLE not in colours
    # Painted after their countries, so over them.
    first_region = min(i for i, a in enumerate(frame["shape_area"]) if a in regions)
    last_country = max(i for i, a in enumerate(frame["shape_area"]) if session.store.feature(a).layer == "countries")
    assert last_country < first_region
    # The outlines: the countries' thicker, and drawn last.
    style_of = dict(zip(frame["outline_shapes"].tolist(), frame["outline_style"].tolist()))
    layer_of = [session.store.feature(a).layer for a in frame["shape_area"]]
    assert {style_of[i] for i, l in enumerate(layer_of) if l == "countries" and i in style_of} == {THICK_OUTLINE}
    assert {style_of[i] for i, l in enumerate(layer_of) if l == "regions" and i in style_of} == {THIN_OUTLINE}
    assert frame["outline_styles"][THICK_OUTLINE]["width"] > frame["outline_styles"][THIN_OUTLINE]["width"]
    assert list(frame["outline_style"]) == sorted(frame["outline_style"])
    assert frame["current"] and all(frame["shape_area"][i] == ENGLAND for i in frame["current"])
    assert session._place_text() == "England, United Kingdom"   # after At, On or Near, when there is one (P6-T21)
    assert spoken(session.press("Space"))[0].endswith("England, United Kingdom")


def test_with_region_borders_off_a_region_in_shape_mode_is_still_painted(session):
    from mapcore.shape.mode import ShapeMode

    _at(session, 500000)
    session.shape = ShapeMode(area=session.store.feature(BRITTANY), gen=1)   # shape mode on Brittany (P6-T26)
    session.shape.fit(800, 600)
    frame = session.scene(800, 600)
    from mapcore.render.scene import CLEAR_STYLE

    assert BRITTANY in frame["shape_area"]
    assert {frame["shape_style"][i] for i, a in enumerate(frame["shape_area"]) if a == BRITTANY} != {CLEAR_STYLE}


def test_the_regions_layer_is_called_first_level_divisions(session):
    assert session.layers.get("regions").name == "First-level divisions"
