"""What the main route of a road, a railway or a river passes, in shape mode (P6-T97; TCH-5): countries, regions and
counties on each side of it, and towns near it, on a drive, a trace and in the Information panel."""
from types import SimpleNamespace

import pytest
import shapely

from mapcore.shape import along as A
from mapcore.shape import line as L
from tests.mapcore.test_shape_line import choose, go_on, town   # noqa: F401  (town is a fixture)


class World:
    """A made-up world: areas as boxes, (layer, name, west, south, east, north), and towns, (name, lat, lon, people)."""

    def __init__(self, areas, towns=(), layers=("towns",)):
        self.areas = areas
        self.towns = towns
        self.packs = [SimpleNamespace(layers=[{"id": i} for i in layers])]

    def at(self, lat, lon, layers=None):
        return [SimpleNamespace(id=f"{layer}:{name}", name=name, layer=layer) for layer, name, w, s, e, n in self.areas
                if w <= lon < e and s <= lat < n and layer in layers]

    def points_by_box(self, south, west, north, east, layer):
        def inside(lon):
            return west <= lon <= east if west <= east else lon >= west or lon <= east
        return [(SimpleNamespace(id=name, name=name, record={"type": "town", "population": people}), lat, lon)
                for name, lat, lon, people in self.towns
                if layer == "towns" and south <= lat <= north and inside(lon)]


def marks(world, *points, kind="river"):
    steps = A.look(world, L.prepare([shapely.LineString(points)], kind))
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value


def said(found, how="drive"):
    return [m.words(how) for m in found]


ALAND, BLAND = ("countries", "Aland", 0, 0, 1, 10), ("countries", "Bland", 1, 0, 10, 10)


def test_a_change_of_country_is_said_where_it_is_and_the_start_names_where_you_are():
    county = ("counties", "Ashire", 0, 0, 1, 10)
    found = marks(World([ALAND, BLAND, county, ("counties", "Bshire", 1, 0, 10, 10)]), (0.5, 5), (2.0, 5))
    assert said(found) == ["Ashire, Aland.", "Bland."]   # the country alone, not its county as well
    assert found[1].along_m == pytest.approx(55_000, rel=0.03)


def test_a_river_that_is_the_border_has_a_country_on_each_side_at_every_bend():
    # It flows north, weaving over the border by 200 metres, then leaves it.
    weave = [(1.0 + (0.002 if i % 2 else -0.002), 1 + i * 0.02) for i in range(60)]
    found = marks(World([ALAND, BLAND]), *weave, (1.5, 2.3), (2.5, 2.4))
    assert said(found) == ["Aland on the left, Bland on the right.", "Bland on both sides."]
    assert said(found, "list")[0] == "Aland to the west, Bland to the east."
    assert said(found, "trace") == ["Aland and Bland.", "Bland."]


def test_with_sea_or_no_pack_on_one_side_the_other_side_is_said():
    assert said(marks(World([ALAND]), (1.0, 1.0), (1.0, 2.0))) == ["Aland."]
    assert marks(World([]), (1.0, 1.0), (1.0, 2.0)) == []


def test_a_town_is_passed_when_near_for_its_size_and_said_with_its_side():
    towns = [("Onit", 5.0, 0.2, 9_000), ("Bigleft", 5.07, 0.4, 500_000), ("Smallfar", 5.07, 0.5, 900),
             ("Right", 4.96, 0.6, 50_000)]
    found = marks(World([ALAND], towns), (0.0, 5), (0.9, 5))
    assert said(found) == ["Aland.", "Onit.", "Bigleft on the left.", "Right on the right."]
    assert said(found, "list")[2:] == ["Bigleft to the north.", "Right to the south."]
    assert said(found, "trace") == ["Aland.", "Onit.", "Bigleft.", "Right."]


def test_a_town_and_the_county_of_its_name_are_said_once():
    counties = [("counties", "Ashire", 0, 0, 0.4, 10), ("counties", "Onit", 0.4, 0, 1, 10)]
    found = marks(World(counties, [("Onit", 5.0, 0.42, 200_000)]), (0.0, 5), (0.9, 5))
    assert said(found) == ["Ashire.", "Onit."] and found[1].weight == 200_000


def test_across_the_180_degree_line():
    west, east = ("countries", "Westland", 170, -10, 181, 10), ("countries", "Eastland", -181, -10, -170, 10)
    found = marks(World([west, east], [("Farton", 0.0, -179.5, 9_000)]), (179.0, 0), (180.0, 0))
    assert said(found)[0] == "Westland."
    found = marks(World([west, east], [("Farton", 0.0, -179.995, 9_000)]), (179.0, 0), (180.0, 0))
    assert "Farton." in said(found)


def test_the_plan_keeps_the_weightiest_and_nothing_is_said_over_another():
    wanted = [(t, w, f"Place number {t}.") for t, w in ((0, 5), (1, 50), (2, 9), (10, 1), (19.9, 99))]
    got = A.plan(wanted, 20.0, 1.0, 0.0)
    texts = [t for _a, t in got]
    assert "Place number 1." in texts and "Place number 10." in texts and "Place number 0." not in texts
    assert texts[-1] == "Place number 19.9."                       # at the very end: said a little before it
    for (a, text), (b, _t) in zip(got, got[1:]):
        assert b >= a + A.seconds(text, 1.0) - 1e-9
    assert len(A.plan(wanted, 20.0, 3.0, 0.0)) >= len(got)         # a faster voice says no less


def test_shape_mode_looks_along_a_road_after_its_measures_and_lists_what_it_passes(town):   # noqa: F811
    assert town.shape.along is None and "Along the main route: still being worked out." in str(town.panel())
    job = town.crossed_job()
    town.crossed_finish(job, town.crossed_search(job))
    assert town.shape.along is not None
    s = town.shape
    route = L.shapely.LineString(s.shape.line.route)
    middle = route.interpolate(0.5, normalized=True)
    s.along = [A.Mark(0.0, tuple(s.shape.line.route[0]), 9.0, "Ashire", "Ashire", country="Aland"),
               A.Mark(route.length / 2, (middle.x, middle.y), 5.0, "", "", place="Midton", side=-1, bearing=0.0)]
    town._panel_cache = None
    item = next(i for g in town.panel() for i in g["items"] if i["id"] == "shape:measure:along")
    assert item["label"] == "Along the main route, 2 items"
    assert item["children"][0]["label"] == "Start: Ashire, Aland."
    assert item["children"][1]["label"].endswith(": Midton to the north.")
    for way, expected in (("drive", ["Ashire, Aland.", "Midton on the left."]), ("trace", ["Ashire.", "Midton."])):
        choose(town, way)
        town.press("Space")
        assert [t for t in go_on(town) if "route" not in t] == expected, way


def test_a_result_for_a_line_left_since_is_dropped(town):   # noqa: F811
    job = town.crossed_job()
    town.press("Ctrl+I")
    town.press("Ctrl+I")
    town.crossed_finish(job, ["old"])
    assert town.shape.along != ["old"]
