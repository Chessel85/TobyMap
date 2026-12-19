"""At, On and Near (P6-T21, DP315, LOC-5, LOC-1, ANN-1).

Space and each step say first the visible point you are at, else the visible line you are on, else the most
significant visible point or line within the near distance, set by the scale; then the areas, as before. Nothing is
kept from the step before, and a step says it only when it changes. It replaces the town you are near (P3-T28p).
"""
from types import SimpleNamespace

import pytest

from mapcore.describe import describer, say, words
from mapcore.session import MapSession

STATION = (50.9074977, -1.4142289)   # Southampton Central, a station point in the test pack
ITCHEN = (50.9021023, -1.3871933)    # a point on the River Itchen's line
BETWEEN = (50.9, -1.4)               # 1.3 km from the station, 931 metres from the river
NEWPORT = (50.7003707, -1.2952039)   # Newport on the Isle of Wight, a town
ON_NORTH_AVENUE = (50.7935, -1.5189024)   # the network test pack: on North Avenue, north of the roundabout
BY_BYPASS = (50.7950, -1.5250)       # 229 metres from the Bypass, a main road, among streets


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


# The rule, on made-up features ------------------------------------------------------------------------------------

def _feature(name, layer, kind=None, shown_from_km=None, population=None):
    record = {"id": f"{layer}:{name}", "layer": layer, "type": kind}
    if shown_from_km is not None:
        record["shown_from_km"] = shown_from_km
    if population is not None:
        record["population"] = population
    return SimpleNamespace(name=name, id=record["id"], layer=layer, record=record)


def _near(feature, metres):
    return SimpleNamespace(area=feature, distance_m=metres)


GEOMETRY = {"villages": "point", "services": "point", "towns": "point", "roads": "line", "streets": "line",
            "rivers": "line"}
WIDEST = {"villages": 25_000.0, "services": 2_500.0, "towns": 250_000.0, "roads": 250_000.0, "streets": 5_000.0,
          "rivers": 250_000.0}


def pick(nears, on_m=100.0, near_m=5_000.0, **kw):
    return describer.at_on_near(nears, lambda a: GEOMETRY[a.layer], WIDEST.get, on_m=on_m, near_m=near_m, **kw)


def test_the_approved_words():
    assert say("place.at", name="St Marys Church", place="Hampshire, England") == "At St Marys Church. Hampshire, England"
    assert say("place.on", name="the M3", place="Hampshire, England") == "On the M3. Hampshire, England"
    assert say("place.near", name="Fletching", place="East Sussex, England") == "Near Fletching. East Sussex, England"
    assert say("place.at_alone", name="St Marys Church") == "At St Marys Church"
    assert say("place.on_alone", name="the M3") == "On the M3"
    assert say("place.near_alone", name="Fletching") == "Near Fletching"


def test_road_numbers_and_rivers_take_the():
    for name, said in [("M3", "the M3"), ("A27", "the A27"), ("A3(M)", "the A3(M)"), ("I-64", "the I-64"),
                       ("US 31", "the US 31"), ("River Itchen", "the River Itchen"), ("Isle of Wight",
                       "the Isle of Wight"), ("Spring Road", "Spring Road"), ("Fletching", "Fletching"),
                       ("St Marys Church", "St Marys Church"), ("Winchester", "Winchester")]:
        assert words.name_after_at(name) == said


def test_a_point_you_are_at_comes_before_a_line_you_are_on_and_that_before_near():
    church = _feature("St Marys Church", "services", "church")
    m3 = _feature("M3", "roads", "motorway")
    town = _feature("Eastleigh", "towns", "town", population=25_000)
    spot = pick([_near(church, 0.5), _near(m3, 40), _near(town, 2_000)])
    assert (spot.kind, spot.area) == ("at", church)
    spot = pick([_near(church, 30), _near(m3, 40), _near(town, 2_000)])
    assert (spot.kind, spot.area) == ("on", m3)
    spot = pick([_near(church, 30), _near(m3, 400), _near(town, 2_000)])
    assert (spot.kind, spot.area) == ("near", town)
    assert describer.spot_text(spot, "Hampshire") == "Near Eastleigh. Hampshire"


def test_a_village_a_church_and_a_road_are_each_chosen_when_most_significant():
    """The most significant is the one drawn from the widest scale (its shown from scale)."""
    fletching = _feature("Fletching", "villages", "village", shown_from_km=10)
    church = _feature("St Marys Church", "services", "church", shown_from_km=2.5)
    m3 = _feature("M3", "roads", "motorway", shown_from_km=250)
    assert pick([_near(fletching, 900), _near(church, 50), _near(m3, 3_000)]).area is m3
    assert pick([_near(fletching, 900), _near(church, 50)]).area is fletching
    assert pick([_near(church, 50), _near(_feature("Lane", "streets", "residential street", 1), 20)], on_m=3).area is church


def test_without_a_shown_from_scale_the_layers_widest_scale_counts_then_the_road_class():
    lane = _feature("Bend Lane", "streets", "residential street")
    avenue = _feature("North Avenue", "streets", "tertiary road")
    village = _feature("Fletching", "villages", "village")
    assert pick([_near(lane, 10), _near(avenue, 150)], on_m=3).area is avenue         # same layer: the higher class
    assert pick([_near(lane, 10), _near(avenue, 150), _near(village, 900)], on_m=3).area is village   # 25 beats 5 km
    m3, town = _feature("M3", "roads", "motorway"), _feature("Eastleigh", "towns", "town", population=25_000)
    assert pick([_near(m3, 400), _near(town, 2_000)]).area is town   # the class does not put a road before a town


def test_a_tie_goes_to_the_larger_population_then_to_the_nearer():
    a = _feature("Twyford", "villages", "village", shown_from_km=10, population=1_500)
    b = _feature("Owslebury", "villages", "village", shown_from_km=10, population=800)
    c = _feature("Morestead", "villages", "village", shown_from_km=10)
    d = _feature("Hazeley", "villages", "village", shown_from_km=10)
    assert pick([_near(b, 100), _near(a, 900)]).area is a
    assert pick([_near(d, 900), _near(c, 300)]).area is c


def test_beyond_the_near_distance_nothing_is_said():
    town = _feature("Eastleigh", "towns", "town")
    assert pick([_near(town, 5_001)]) is None
    assert pick([]) is None


def test_nothing_is_said_twice():
    """Not the current feature said as "here", nor a feature with the name of an area said."""
    church = _feature("St Marys Church", "services", "church")
    paris = _feature("Paris", "towns", "city")
    assert pick([_near(church, 0.0)], leave_out={church.id}) is None
    assert pick([_near(paris, 1_000)], said_names=["Paris", "Île-de-France", "France"]) is None
    assert pick([_near(paris, 1_000)], said_names=["Île-de-France", "France"]).area is paris


def test_a_feature_named_only_by_its_type_is_never_said():
    unnamed = _feature("Tertiary road", "streets", "tertiary road")
    stream = _feature("Unnamed stream", "rivers", "stream")
    lane = _feature("Bend Lane", "streets", "residential street")
    assert pick([_near(unnamed, 0.0), _near(stream, 5.0)]) is None
    assert pick([_near(unnamed, 0.0), _near(lane, 300)]).area is lane


def test_a_step_says_it_only_when_it_changes_and_a_change_of_kind_is_a_change():
    m3 = _feature("M3", "roads", "motorway")
    hampshire = SimpleNamespace(name="Hampshire", id="a:h", layer="counties", record={})
    england = SimpleNamespace(name="England", id="a:e", layer="countries", record={})
    here = [hampshire, england]
    near_m3, on_m3 = describer.Spot("near", m3, 400), describer.Spot("on", m3, 10)
    say_it = describer.announcement
    assert say_it(here, here, old_near=near_m3, new_near=on_m3) == "On the M3"
    assert say_it(here, here, old_near=on_m3, new_near=on_m3) is None
    assert say_it(here, here, old_near=on_m3, new_near=None) is None
    assert say_it([england], here, old_near=None, new_near=near_m3) == "Near the M3. Hampshire"
    assert say_it([england], here, say_area="smallest", new_near=on_m3) == "On the M3"
    assert say_it(here, here, say_area="whole", old_near=near_m3, new_near=on_m3) == "On the M3. Hampshire, England"
    assert say_it(here, here, say_area="off", new_near=on_m3) is None


def test_stepping_off_a_feature_to_near_it_says_nothing():
    """Stepping off a road or river, or away from a point, to near the same feature tells you nothing new, as
    stepping from On to nothing does not, so only the tick plays (ANN-2: a river crossed is never spoken).
    Near another feature is still said."""
    m3 = _feature("M3", "roads", "motorway")
    church = _feature("St Marys Church", "services", "church")
    lane = _feature("Bend Lane", "streets", "residential street")
    here = [SimpleNamespace(name="Hampshire", id="a:h", layer="counties", record={})]
    say_it = describer.announcement
    assert say_it(here, here, old_near=describer.Spot("on", m3, 10), new_near=describer.Spot("near", m3, 400)) is None
    assert say_it(here, here, old_near=describer.Spot("at", church, 5),
                  new_near=describer.Spot("near", church, 300)) is None
    assert say_it(here, here, old_near=describer.Spot("on", m3, 10),
                  new_near=describer.Spot("near", lane, 300)) == "Near Bend Lane"


# On the test pack ---------------------------------------------------------------------------------------------------

@pytest.fixture
def at(test_pack):
    sessions = []

    def make(lat, lon, zoom_m=25000, step_m=1000, pack=None):
        s = MapSession(packs=[pack or test_pack], saved_state={"lat": lat, "lon": lon, "zoom_m": zoom_m,
                                                               "step_m": step_m})
        s.start()
        sessions.append(s)
        return s
    yield make
    for s in sessions:
        s.store.close()


def test_space_at_a_point_that_is_not_the_current_feature_says_at(at):
    s = at(*STATION)
    assert s.current_feature.id != "osm:n638908005"
    assert spoken(s.press("Space")) == ["At Southampton Central. " + s._place_text()]


def test_space_on_a_river_says_on(at):
    s = at(*ITCHEN)
    assert spoken(s.press("Space")) == ["On the River Itchen. " + s._place_text()]


def test_space_elsewhere_says_the_most_significant_feature_near(at):
    """The test pack's stations layer has no scale limit, so a station is more significant than the river."""
    s = at(*BETWEEN)
    assert spoken(s.press("Space")) == ["Near Southampton Central. " + s._place_text()]


def test_a_feature_whose_layer_is_off_is_never_said(at):
    s = at(*BETWEEN)
    s.run("layers.set", layer="stations", field="on", value=False)
    assert spoken(s.press("Space")) == ["Near the River Itchen. " + s._place_text()]
    s.run("layers.set", layer="rivers", field="on", value=False)
    assert spoken(s.press("Space")) == [s._place_text()]


def test_a_feature_out_of_its_layers_scale_range_is_never_said(at):
    s = at(*ITCHEN, zoom_m=500000, step_m=10000)   # beyond the rivers' 250 km
    assert not spoken(s.press("Space"))[0].startswith("On")


def test_the_near_distance_grows_with_the_scale(at):
    s = at(*BETWEEN, zoom_m=1000, step_m=50)   # 200 metres: nothing near
    assert spoken(s.press("Space")) == [s._place_text()]
    s = at(*BETWEEN, zoom_m=5000, step_m=250)   # 1 km: the river, 931 metres away
    assert spoken(s.press("Space"))[0].startswith("Near the River Itchen. ")
    s = at(*BETWEEN, zoom_m=25000)              # 5 km: the station too, more significant
    assert spoken(s.press("Space"))[0].startswith("Near Southampton Central. ")


def test_a_town_is_near_within_the_near_distance(at):
    s = at(NEWPORT[0] + 0.01, NEWPORT[1])   # 1.1 km north of Newport
    assert spoken(s.press("Space")) == ["Near Newport. " + s._place_text()]


def test_the_current_feature_said_as_here_is_not_said_again(at):
    s = at(*STATION)
    s.set_current_feature("osm:n638908005")
    said = spoken(s.press("Space"))[0]
    assert said.startswith("Southampton Central, here. ")
    assert "At Southampton" not in said and "Near Southampton Central" not in said


def test_a_step_says_the_highest_scoring_feature_and_changes_as_soon_as_another_scores_higher(at):
    s = at(50.9, -1.38, zoom_m=5000, step_m=250)   # only the river within 1 km, 345 metres away
    assert s.near is not None and s.near.area.name == "River Itchen"
    s.world.lat, s.world.lon = 50.903, -1.405                           # the station comes within reach, 820 m
    assert spoken(s._arrived(s._moved()))[0].startswith("Near Southampton Central")
    s.world.lon -= 0.0005                                               # still the highest: not said again
    assert not any("Southampton Central" in t for t in spoken(s._arrived(s._moved())))
    s.world.lat, s.world.lon = STATION                                  # at it: a change of kind
    assert spoken(s._arrived(s._moved()))[0].startswith("At Southampton Central")


def test_go_to_says_it_as_space_does(at):
    s = at(NEWPORT[0] + 0.3, NEWPORT[1] + 0.3)
    r = s.run("goto.set", text=f"{NEWPORT[0] + 0.01},{NEWPORT[1]}")
    assert spoken(r) == ["Near Newport. " + s._place_text()]
    assert spoken(s.press("Space")) == spoken(r)


# On the network test pack: streets and main roads -----------------------------------------------------------------

def test_space_on_a_street_says_on(at, test_network_pack):
    s = at(*ON_NORTH_AVENUE, zoom_m=1000, step_m=50, pack=test_network_pack)
    assert spoken(s.press("Space")) == ["On North Avenue. " + s._place_text()]


def test_a_main_road_is_more_significant_than_the_streets_round_it(at, test_network_pack):
    s = at(*BY_BYPASS, zoom_m=2500, step_m=100, pack=test_network_pack)
    assert spoken(s.press("Space")) == ["Near Bypass. " + s._place_text()]


def test_streets_are_not_near_beyond_their_scale_range(at, test_network_pack):
    s = at(*ON_NORTH_AVENUE, zoom_m=10000, step_m=500, pack=test_network_pack)   # streets end at 5 km
    said = spoken(s.press("Space"))[0]
    assert "North Avenue" not in said


# The band index (P6-T21d) ------------------------------------------------------------------------------------------

def test_the_band_index_gives_the_rows_the_full_look_gives(test_pack, test_network_pack):
    from mapcore.store.store import Store

    store = Store([test_pack, test_network_pack])
    try:
        for index in store._indexes:
            _numbers, boxes = index.boxes
            for lat in (-89.99, -45.0, 0.0, 50.79, 50.9, 51.06, 89.99):
                for radius_m in (0.0, 3.0, 200.0, 5_000.0, 50_000.0, 2_000_000.0):
                    assert index.rows_within(lat, Store._lat_reach_deg(radius_m)).tolist() \
                        == Store._rows_within(boxes, lat, radius_m).tolist(), (lat, radius_m)
    finally:
        store.close()
