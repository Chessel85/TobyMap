"""Hierarchy mode in the core (P3-T6a; NAV-4, NAV-11, LOC-4, DP70, DP77).

M switches between stepping and hierarchy mode (the PO's key list, in place of 1 and 2). In hierarchy
mode Up goes to the area that holds the current feature, Down lists what it holds, and Left and Right go
round its neighbours. The test pack has no continents, so "up" from Hampshire ends at the United Kingdom.
Brockenhurst station is inside both Hampshire and the New Forest National Park, neither inside the other,
which gives the ambiguous up.
"""
import pytest

from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}
FRANCE = {"lat": 47.0, "lon": 2.5, "zoom_m": 100000, "step_m": 1000}


def session(test_pack, place, **extra):
    s = MapSession(packs=[test_pack], saved_state=dict(place, **extra))
    s.start()
    s.run("mode.toggle")
    return s


def said(r) -> str:
    return " ".join(a["text"] for a in r.announcements)


@pytest.fixture
def hants(test_pack):
    s = session(test_pack, HAMPSHIRE)
    yield s
    s.store.close()


# Switching mode (NAV-11) --------------------------------------------------------------------------

def test_m_enters_and_leaves_hierarchy_mode_without_moving(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    before = (s.world.lat, s.world.lon, s.world.zoom_m)
    r = s.press("M", "map")
    assert said(r) == "Hierarchy mode. Hampshire." and s.world.movement_mode == "hierarchy"
    assert s.toggles()["mode.toggle"] is True
    assert "Hierarchy mode." in said(s.run("where.heading"))
    assert said(s.press("M", "map")) == "Stepping mode."
    assert (s.world.lat, s.world.lon, s.world.zoom_m) == before
    s.store.close()


def test_the_arrows_step_again_in_stepping_mode(hants):
    hants.run("mode.toggle")
    lat = hants.world.lat
    hants.run("move.north")
    hants.release()
    assert hants.world.lat > lat


def test_a_held_arrow_does_not_repeat_in_hierarchy_mode(hants):
    before = (hants.world.lat, hants.world.lon)
    assert hants.run("move.north", held=True, repeat=True).announcements == []
    assert (hants.world.lat, hants.world.lon) == before and hants.holding is None


# Up (NAV-4) ---------------------------------------------------------------------------------------

def test_up_from_hampshire_goes_to_england_then_the_united_kingdom_with_no_menu(hants):
    r = hants.run("move.north")
    assert r.dialog is None and said(r).startswith("England. View ")
    assert hants.current_feature.name == "England"
    england = hants.store.feature(hants.current_feature.id)
    lon, lat = england.record["point"]
    assert (hants.world.lat, hants.world.lon) == pytest.approx((lat, lon), abs=1e-6)
    hants.run("move.north")
    assert hants.current_feature.name == "United Kingdom"
    r = hants.run("move.north")   # nothing holds it in the test pack
    assert r.earcons == ["blocked"] and said(r) == "Nothing holds United Kingdom."
    assert hants.current_feature.name == "United Kingdom"


def test_up_uses_only_layers_that_are_on(hants):
    hants.run("layers.set", layer="regions", field="on", value=False)
    hants.run("move.north")
    assert hants.current_feature.name == "United Kingdom"


def test_moving_zooms_to_fit_and_details_and_the_map_follow(hants):
    hants.run("move.north")
    zoom = hants.world.zoom_m
    assert 100_000 <= zoom <= 1_000_000   # England, from 1 km
    assert hants.details().startswith("England\n")
    hants.panel()
    assert hants.scene(800, 600) is not None


def test_alt_comma_comes_back_with_the_zoom_and_the_feature(hants):
    hants.run("move.north")
    hants.run("move.north")
    assert hants.current_feature.name == "United Kingdom"
    hants.run("history.back")
    assert hants.current_feature.name == "England"
    hants.run("history.back")
    assert hants.world.zoom_m == 1000 and hants.current_feature.name == "Hampshire"
    hants.run("history.forward")
    assert hants.current_feature.name == "England"


# Down (NAV-4, INF-4, DP70) --------------------------------------------------------------------------

def down_kinds(s):
    r = s.run("move.south")
    assert r.dialog is not None and r.dialog["kind"] == "choose" and r.dialog["go"] == "hierarchy.choose"
    return r.dialog["lines"]


def test_down_lists_the_kinds_inside_with_counts_then_their_features(test_pack):
    s = session(test_pack, HAMPSHIRE, zoom_m=100000)
    kinds = down_kinds(s)
    assert "Railway stations 1" in kinds
    # Only partly inside, so not listed (P3-T29c): the River Itchen and the New Forest National Park.
    assert not any(k.startswith(("Rivers", "National parks")) for k in kinds)
    r = s.run("hierarchy.choose", index=kinds.index("Railway stations 1"))
    assert r.dialog["title"] == "Railway stations in Hampshire" and r.dialog["lines"][0].startswith("Brockenhurst, ")
    r = s.run("hierarchy.choose", index=0)
    assert said(r) == "Brockenhurst. View 200 kilometres." and s.current_feature.name == "Brockenhurst"
    assert s.world.zoom_m == 100000   # a place keeps the zoom
    s.store.close()


def test_down_from_england_lists_its_counties(test_pack):
    """Up fits England at a zoom beyond the Counties layer's zoom range (100 km in the test pack); Down
    still lists the counties, as the PO chose (DP188)."""
    s = session(test_pack, HAMPSHIRE, zoom_m=1000)
    s.run("move.north")
    assert s.world.zoom_m > 100000
    kinds = down_kinds(s)
    counties = next(k for k in kinds if k.startswith("Second-level divisions "))
    r = s.run("hierarchy.choose", index=kinds.index(counties))
    assert any(line.startswith("Hampshire, ") for line in r.dialog["lines"])
    s.store.close()


def test_down_from_a_county_with_no_national_park_does_not_list_national_parks(test_pack):
    s = session(test_pack, {"lat": 51.25, "lon": -0.45, "zoom_m": 100000, "step_m": 1000})   # Surrey
    assert s.current_feature.name == "Surrey"
    r = s.run("move.south")
    lines = r.dialog["lines"] if r.dialog else []
    assert not any(line.startswith("National parks") for line in lines)
    s.store.close()


def test_the_park_does_not_list_england_as_inside_it(test_pack):
    s = session(test_pack, HAMPSHIRE, zoom_m=1_000_000)
    park = next(i for i, *_ in s.store.relationships(s.current_feature.id)["overlaps"])
    s.set_current_feature(park)
    r = s.run("move.south")
    lines = r.dialog["lines"] if r.dialog else []
    assert not any(line.startswith(("First-level divisions", "Countries")) for line in lines)
    s.store.close()


# The ambiguous up (NAV-4) -----------------------------------------------------------------------------

def to_brockenhurst(test_pack):
    s = session(test_pack, HAMPSHIRE, zoom_m=100000)
    kinds = down_kinds(s)
    s.run("hierarchy.choose", index=kinds.index("Railway stations 1"))
    s.run("hierarchy.choose", index=0)
    return s


def test_up_from_a_place_in_hampshire_and_the_new_forest_offers_both(test_pack):
    s = to_brockenhurst(test_pack)
    before = (s.world.lat, s.world.lon)
    r = s.run("move.north")
    assert "ambiguous_up" in r.earcons
    assert r.dialog["kind"] == "choose" and r.dialog["cancel"] == "Cancel"
    # Smallest first, each with its type.
    assert r.dialog["lines"] == ["New Forest National Park, national park", "Hampshire, county of England"]
    assert (s.world.lat, s.world.lon) == before   # Cancel runs nothing, so you stay
    r = s.run("hierarchy.choose", index=0)
    assert s.current_feature.name == "New Forest National Park" and said(r).startswith("New Forest National Park.")
    s.store.close()


def test_a_parent_in_a_layer_switched_off_is_not_offered(test_pack):
    s = to_brockenhurst(test_pack)
    s.run("layers.set", layer="national_parks", field="on", value=False)
    r = s.run("move.north")
    assert r.dialog is None and s.current_feature.name == "Hampshire"
    s.store.close()


# Left and Right: the neighbours, clockwise from ahead (NAV-4, INF-2) ------------------------------------

def neighbours(s, key="move.east"):
    """Go round the neighbours once, and give each one's name and the bearing of its nearest point from where you
    started, as Bordering says it (P3-T32m)."""
    start = (s.world.lat, s.world.lon)
    out, first = [], None
    while True:
        r = s.run(key)
        name = s.current_feature.name
        if name == first:
            return out
        first = first or name
        bearing = s.store.measure(s.current_feature, *start).bearing_deg
        out.append((name, bearing, said(r)))


@pytest.mark.parametrize("orientation, heading", [("north-fixed", 0.0), ("cardinal", 90.0), ("free", 200.0)])
def test_the_neighbours_of_france_clockwise_from_ahead(test_pack, orientation, heading):
    s = session(test_pack, FRANCE, orientation=orientation, heading=heading)
    assert s.current_feature.name == "France"
    found = neighbours(s)
    names = [n for n, *_ in found]
    assert {"Spain", "Belgium", "Germany"} <= set(names)
    ahead = 0.0 if orientation == "north-fixed" else heading
    turns = [(b - ahead) % 360.0 for _, b, _ in found]
    assert turns == sorted(turns)
    s.store.close()


def test_a_neighbour_is_said_with_its_direction_border_and_zoom(test_pack):
    s = session(test_pack, FRANCE)
    spain = next(text for name, _, text in neighbours(s) if name == "Spain")
    assert spain.startswith("Spain, south") and ", shared border " in spain and ". View " in spain


def test_left_goes_round_the_other_way(test_pack):
    s = session(test_pack, FRANCE)
    right = [n for n, *_ in neighbours(s)]
    s.store.close()
    s = session(test_pack, FRANCE)
    assert [n for n, *_ in neighbours(s, "move.west")] == right[::-1]
    s.store.close()


def test_switzerland_has_its_five_neighbours(test_pack):
    s = session(test_pack, {"lat": 46.8, "lon": 8.2, "zoom_m": 100000, "step_m": 1000})
    assert sorted(n for n, *_ in neighbours(s)) == ["Austria", "France", "Germany", "Italy", "Liechtenstein"]
    s.store.close()


# What Down's lines count, and "partly in" (P3-T25, DP204) ------------------------------------------------------

def shown_kinds(s) -> list:
    """(layer, the features in the view, Down's line) for every kind but cities and towns, which Down lists whatever
    the view (P6-T123, test_contains_towns)."""
    kinds = [(k, v) for k, v in s._contained(s.current_feature).items() if k != "towns"]
    lines = [line for line in down_kinds(s) if not line.startswith("Cities and towns")]
    assert len(kinds) == len(lines)
    return [(k, v, line) for (k, v), line in zip(kinds, lines)]


def test_a_line_says_how_many_are_shown_and_how_many_are_inside_in_all(continents_pack):
    """When the size rule leaves some out at the zoom (DP188), the line says both: "Islands: 11 shown at this
    zoom, 109,292 in all" for Europe on the world pack."""
    s = session(continents_pack, {"lat": 46.95, "lon": 7.45, "zoom_m": 100000, "step_m": 10000})
    s._hierarchy_go(s.store.feature("continent:europe"), "Europe")   # at the zoom that fits it
    from mapcore.session import CONTAINS_KIND

    counts = s.store.relationships(s.current_feature.id)["held"]   # only those wholly inside (item 4a)
    both = 0
    for layer_id, areas, line in shown_kinds(s):
        name = s.layers.get(layer_id).name
        # Bays and straits that are only places count with the seas, bays and straits (P3-T29c).
        total = sum(counts.get(x, 0) for x in (layer_id, *(x for x, k in CONTAINS_KIND.items() if k == layer_id)))
        if total > len(areas):
            assert line == f"{name}: {len(areas):,} shown at this zoom level, {total:,} in all"
            both += 1
        else:
            assert line == f"{name} {len(areas)}"
    assert both, "the test pack has a kind the size rule thins at Europe's zoom"
    s.store.close()


def wholly_inside(s, layer_id):
    """The features of a layer wholly inside the current feature, by their stored "in", whatever the zoom."""
    current = s.current_feature
    return [f for f in s.store.browse(layer_id, current.id) if current.id in s.store.relationships(f.id).get("in", ())]


@pytest.mark.parametrize("where, name", [("continent:europe", "Europe"), ("osm:r58447", "England"),
                                         ("osm:r172799", "Hampshire")])
def test_in_all_counts_only_what_is_wholly_inside(continents_pack, where, name):
    """Item 4a of the plan 2 ledger: Down lists only what is wholly inside (P3-T29c), so "in all" counts the
    same: Europe's countries leave out those only partly in it, and Hampshire's the national park and river only partly in it."""
    from mapcore.session import CONTAINS_KIND

    s = session(continents_pack, {"lat": 46.95, "lon": 7.45, "zoom_m": 100000, "step_m": 10000})
    s._hierarchy_go(s.store.feature(where), name)
    for layer_id, areas, line in shown_kinds(s):
        layer_name = s.layers.get(layer_id).name
        total = sum(len(wholly_inside(s, x)) for x in (layer_id, *(x for x, k in CONTAINS_KIND.items() if k == layer_id)))
        assert total >= len(areas), (layer_id, total, len(areas))
        assert line == (f"{layer_name}: {len(areas):,} shown at this zoom level, {total:,} in all" if total > len(areas)
                        else f"{layer_name} {len(areas)}")
    s.store.close()


def test_a_pack_without_held_counts_says_its_counts_as_before(continents_pack):
    """A pack written before item 4a has no "held": Down's "in all" is its "counts", as before, until rebuilt."""
    from mapcore.session import CONTAINS_KIND

    s = session(continents_pack, {"lat": 46.95, "lon": 7.45, "zoom_m": 100000, "step_m": 10000})
    s._hierarchy_go(s.store.feature("continent:europe"), "Europe")
    stored = s.store.relationships
    s.store.relationships = lambda i: {k: v for k, v in stored(i).items() if k != "held"}
    counts = s.store.relationships(s.current_feature.id)["counts"]
    for layer_id, areas, line in shown_kinds(s):
        total = sum(counts.get(x, 0) for x in (layer_id, *(x for x, k in CONTAINS_KIND.items() if k == layer_id)))
        if total > len(areas):
            assert line.endswith(f"{total:,} in all")
    s.store.close()


def test_a_feature_only_partly_inside_is_not_listed(test_pack):
    """P3-T29c (changes P3-T25b): the New Forest National Park is only partly in Hampshire, so Down does not list
    it, as Contains does not (it goes to Overlapping, P3-T29e); a station wholly inside is listed, with no "partly"."""
    s = session(test_pack, HAMPSHIRE, zoom_m=100000)
    kinds = down_kinds(s)
    assert not any(k.startswith("National parks") for k in kinds)
    r = s.run("hierarchy.choose", index=kinds.index("Railway stations 1"))
    assert "partly" not in r.dialog["lines"][0]
    s.store.close()


# Enter on the map: Left and Right go round the feature you are on (P3-T28o, NAV-4) ---------------------------

def test_enter_makes_the_feature_you_are_on_the_one_left_and_right_go_round(test_pack):
    s = session(test_pack, {"lat": 46.8, "lon": 8.2, "zoom_m": 100000, "step_m": 1000})
    s.run("move.east")
    neighbour = s.current_feature.name
    assert neighbour != "Switzerland"
    # Without Enter, the next Right goes on round Switzerland's neighbours.
    r = s.press("Enter", "map")
    assert said(r) == ""
    s.run("move.east")
    assert s._across["name"] == neighbour
    s.store.close()


def test_enter_without_hierarchy_mode_or_a_current_feature_is_as_before(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    assert said(s.press("Enter", "map")).startswith("Nothing to go to.")
    s.store.close()


def test_enter_in_hierarchy_mode_keeps_you_where_you_are(hants):
    before = (hants.world.lat, hants.world.lon, hants.world.zoom_m)
    r = hants.press("Enter", "map")
    assert said(r) == ""
    assert (hants.world.lat, hants.world.lon, hants.world.zoom_m) == before


def test_enter_while_look_around_plays_still_goes_to_the_item(test_pack):
    # Near Southampton Central, at 50 km, where look around has items (as in test_look_around.py).
    s = session(test_pack, {"lat": 50.9074977, "lon": -1.4442289, "zoom_m": 50000, "step_m": 1000})
    r = s.run("look.around")
    assert r.scan and r.scan["items"]
    s.scan_item(0)
    r = s.press("Enter", "map")
    assert not said(r).startswith("Nothing to go to")
    s.store.close()
