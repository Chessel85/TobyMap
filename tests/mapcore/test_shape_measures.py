"""The measure of an area's shape, for shape mode (P6-T25; DP331 to DP334, TCH-5).

Made-up shapes with known answers, near the equator where a degree is about 111 kilometres each way: a square, a
long rectangle at 30 degrees, an L, a ring of islands, and a shape across the 180 degree line, which must measure
the same as the same shape at 0 degrees. Then the test pack's outlines, read by Store.outline."""
import math

import pytest
import shapely
from shapely import affinity

from mapcore.packs.pack import open_packs
from mapcore.shape import measures as M
from mapcore.store.store import Store

SQUARE = [shapely.box(0, 0, 1, 1)]
# A 4 by 1 degree rectangle, its long side turned from east to 30 degrees clockwise from north.
RECT_30 = [affinity.rotate(shapely.box(-2, -0.5, 2, 0.5), 60, origin=(0, 0))]
L_SHAPE = [shapely.Polygon([(0, 0), (3, 0), (3, 1), (1, 1), (1, 3), (0, 3)])]
RING = [shapely.box(2 * math.cos(a) - 0.1, 2 * math.sin(a) - 0.1, 2 * math.cos(a) + 0.1, 2 * math.sin(a) + 0.1)
        for a in [i * math.pi / 6 for i in range(12)]]
# The same 1 by 1 degree square, once cut by the 180 degree line, as a pack holds it, and once at 0 degrees.
ACROSS = [shapely.box(179.5, -17, 180, -16), shapely.box(-180, -17, -179.5, -16)]
AT_ZERO = [shapely.box(-0.5, -17, 0.5, -16)]


def measured(geoms, choice="whole", part=None, neighbours=()):
    return M.measure(M.prepare(geoms, list(neighbours)), choice, part)


def words(m):
    return {d["key"]: d["words"] for d in M.describe(m)}


# Each measure's number -----------------------------------------------------------------------------------------

def test_a_square_is_round_compact_and_solid():
    m = measured(SQUARE)
    assert m.parts == 1 and m.area_km2 == pytest.approx(12_365, rel=0.01)
    assert m.ratio == pytest.approx(1.0, abs=0.01)
    assert m.compact == pytest.approx(math.pi / 4, abs=0.01)   # a square's Polsby-Popper score
    assert m.solid == pytest.approx(1.0, abs=0.001) and m.convex == pytest.approx(1.0, abs=0.01)


def test_a_long_rectangle_at_30_degrees_is_4_times_as_long_running_north_north_east():
    m = measured(RECT_30)
    assert m.ratio == pytest.approx(4.0, rel=0.01)
    assert m.long_bearing == pytest.approx(30.0, abs=0.5)
    assert m.long_m == pytest.approx(4 * 111_000, rel=0.01) and m.short_m == pytest.approx(111_000, rel=0.01)
    assert m.compact == pytest.approx(4 * math.pi * 4 / 100, abs=0.01)   # 4 pi A / P squared, A 4 and P 10


def test_an_l_has_bays():
    m = measured(L_SHAPE)
    assert m.solid == pytest.approx(5 / 7, abs=0.01)   # 5 squares of a hull of 7


def test_a_ring_of_islands_has_12_parts_and_fills_little_of_its_hull():
    m = measured(RING)
    assert m.parts == 12 and m.parts_total == 12
    assert m.solid < 0.1 and m.convex <= 1.0


def test_a_shape_across_the_180_degree_line_measures_as_the_same_shape_at_0_degrees():
    a, b = measured(ACROSS), measured(AT_ZERO)
    assert a.parts == 1   # the two halves the pack holds are one part
    for name in ("area_km2", "long_m", "short_m", "compact", "solid", "convex"):
        assert getattr(a, name) == pytest.approx(getattr(b, name), rel=0.01), name
    assert abs(a.centre_lon) == pytest.approx(180.0, abs=0.05)


def test_a_jagged_coast_is_less_smooth_than_a_straight_one():
    # A square whose south side is a saw with teeth a fortieth of its side deep and wide.
    n = 40
    saw = [(i / n * 2, (0.05 if i % 2 else 0.0)) for i in range(n + 1)]
    jagged = [shapely.Polygon(saw + [(2, 2), (0, 2)])]
    assert measured(jagged).convex < measured([shapely.box(0, 0, 2, 2)]).convex - 0.05


# The choice of parts ---------------------------------------------------------------------------------------------

def test_the_choice_of_parts():
    big = shapely.box(0, 0, 4, 4)
    close = shapely.box(4.1, 0, 4.3, 0.2)
    far = shapely.box(10, 10, 10.5, 10.5)
    shape = M.prepare([far, big, close], [])
    assert [p.number for p in shape.parts] == [1, 2, 3]
    assert shape.parts[0].area_km2 > shape.parts[1].area_km2 > shape.parts[2].area_km2
    assert [p.geom.area for p in M.chosen_parts(shape, "whole")] == [p.geom.area for p in shape.parts]
    assert len(M.chosen_parts(shape, "largest")) == 1
    assert M.chosen_parts(shape, "part", 9) == shape.parts[:1]   # a part not there: the largest
    assert [p.number for p in M.chosen_parts(shape, "part", 2)] == [2]
    m = M.measure(shape, "part", 2)
    assert m.parts == 1 and m.parts_total == 3 and m.part == 2
    assert M.measure(shape, "largest").area_km2 < M.measure(shape, "whole").area_km2


def test_a_geos_that_refuses_many_parts_together_measures_them_part_by_part(monkeypatch):
    # Pyodide's GEOS 3.12.1 refuses to simplify Canada's 295 parts together at a quarter of the tolerance ("encountered
    # NaN/Inf numbers"), though each alone is fine. Stood in for here: the measures are the same as with a GEOS that
    # does not.
    expected = measured(RING)
    simplify = shapely.simplify

    def refusing(geom, *args, **kwargs):
        if shapely.get_type_id(geom) == 6:
            raise shapely.errors.GEOSException("IllegalArgumentException: encountered NaN/Inf numbers")
        return simplify(geom, *args, **kwargs)

    monkeypatch.setattr(shapely, "simplify", refusing)
    m = measured(RING)
    assert m.parts == expected.parts == 12
    assert m.compact == pytest.approx(expected.compact, rel=0.01)
    assert m.convex == pytest.approx(expected.convex, rel=0.01)


def test_no_parts_measures_nothing():
    assert M.measure(M.prepare([], [])) is None


# The approved words ------------------------------------------------------------------------------------------------

def test_the_words_for_each_shape():
    """P6-T73: Tall or wide, and Shape and outline, are the only measures."""
    assert words(measured(SQUARE)) == {"long": "About as wide as it is tall.",
                                       "character": "Compact and blocky, with smooth borders."}
    assert words(measured(RECT_30)) == {"long": "About 1.4 times as tall as it is wide.",
                                        "character": "Long and narrow, with smooth borders."}
    assert words(measured(L_SHAPE))["character"] == (
        "Roughly as wide as it is tall, with smooth borders. It fills only 71 percent of a "
        "band stretched round it, so it has deep bays or gaps.")
    assert words(measured(RING))["character"].startswith("Sprawling and broken up, ")


def test_the_numbers_for_the_panel():
    said = M.describe(measured(SQUARE))
    assert [d["title"] for d in said] == ["Tall or wide", "Shape and outline"]
    nums = {d["key"]: d["numbers"] for d in said}
    assert nums["long"][:2] == ["Width, east to west: 110 kilometres.", "Height, north to south: 110 kilometres."]
    # The optimised bounding box is there for every shape, even one it adds nothing to (P6-T70).
    assert len(nums["long"]) == 6 and nums["long"][-1] == "Optimised bounding box ratio, height to width: 1.00."
    assert nums["character"] == ["Compactness: 0.79. A circle is 1.",
                                 "Solidity: 1.00. A shape with no bays or gaps is 1.",
                                 "Smoothness: 1.00. An edge with no indents is 1."]


def test_miles_when_chosen():
    assert "miles" in M.describe(measured(SQUARE), "imperial")[0]["numbers"][0]


def test_tall_or_wide_is_with_north_at_the_top():
    """P6-T68; P6-T70: the sentence says nothing of a slant."""
    tall, wide = measured([shapely.box(0, 0, 1, 1.6)]), measured([shapely.box(0, 0, 3, 1)])
    assert words(tall)["long"] == "About 1.6 times as tall as it is wide."
    assert words(wide)["long"] == "About 3 times as wide as it is tall."


def test_the_optimised_bounding_box_is_under_the_height():
    """P6-T70: its angle, width, height and ratio, a line each. This shape is tall, so its height is its long side."""
    m = measured(RECT_30)
    d = lambda metres: M.words_mod.distance_text(metres, "metric")   # noqa: E731
    assert M.numbers(m)["long"] == [
        f"Width, east to west: {d(m.width_m)}.", f"Height, north to south: {d(m.height_m)}.",
        "Optimised bounding box angle: 30 degrees east of north, from north-north-east to south-south-west.",
        f"Optimised bounding box width: {d(m.short_m)}.", f"Optimised bounding box height: {d(m.long_m)}.",
        "Optimised bounding box ratio, height to width: 4.00."]
    # Turned the other way, the angle is west of north, and its northern end is still said first.
    other = measured([affinity.rotate(g, 60, origin=(0, 0)) for g in RECT_30])
    assert "30 degrees west of north, from north-north-west to south-south-east." in M.numbers(other)["long"][2]


def test_a_wide_areas_optimised_bounding_box_is_wide_too():
    """P6-T74: the box with north at the top decides which side is the height, so a wide area nearly east to west,
    as Micronesia is, lies at 10 degrees and not 80."""
    m = measured([affinity.rotate(shapely.box(-2, -0.5, 2, 0.5), -10, origin=(0, 0))])
    d = lambda metres: M.words_mod.distance_text(metres, "metric")   # noqa: E731
    assert m.width_m > m.height_m
    assert M.numbers(m)["long"][2:] == [
        "Optimised bounding box angle: 10 degrees east of north, from north to south.",
        f"Optimised bounding box width: {d(m.long_m)}.", f"Optimised bounding box height: {d(m.short_m)}.",
        "Optimised bounding box ratio, height to width: 0.25."]
    thin = measured([shapely.box(0, 0, 10, 0.3)])
    assert M.numbers(thin)["long"][-1] == "Optimised bounding box ratio, height to width: 0.030."


@pytest.mark.parametrize("bearing, said", [
    (0, "0 degrees from north"), (179.8, "0 degrees from north"), (1, "1 degree east of north"),
    (179, "1 degree west of north"), (90, "90 degrees east of north"), (134, "46 degrees west of north")])
def test_the_angle_is_the_shorter_way_from_north(bearing, said):
    assert M._angle_words(bearing) == said


# The test pack's outlines ------------------------------------------------------------------------------------------

@pytest.fixture
def store(test_pack):
    packs, _failed = open_packs([test_pack])
    s = Store(packs)
    yield s
    s.close()


def test_fiji_from_the_test_pack_is_one_compact_group_across_the_180_degree_line(store):
    fiji = next(a for a in store.at(-16.5, 179.99) if a.layer == "countries")
    geoms, tolerance = store.outline(fiji)
    assert geoms and tolerance == 0.0
    shape = M.prepare(geoms, [])
    m = M.measure(shape)
    assert m.parts > 1 and m.area_km2 == pytest.approx(fiji.area_km2, rel=0.05)
    assert m.long_m < 1_000_000   # one group, not two halves at opposite sides of the world
    largest = M.measure(shape, "largest")
    assert largest.parts == 1 and largest.area_km2 < m.area_km2
    assert len(M.describe(m)) == 2


def test_a_drawing_level_is_read_when_its_tolerance_is_allowed(store):
    fiji = next(a for a in store.at(-16.5, 179.99) if a.layer == "countries")
    _exact, none = store.outline(fiji)
    coarse, tolerance = store.outline(fiji, 1e9)
    assert none == 0.0
    if tolerance:   # the test pack draws countries at some level
        assert coarse and tolerance > 0


def test_the_box_round_chosen_parts():
    """P6-T30: the view is fitted to the chosen parts' box, the short way round across the 180 degree line."""
    shape = M.prepare([shapely.box(10, 20, 12, 21), shapely.box(30, -5, 30.5, -4)], [])
    west, south, east, north = M.box_of(shape, shape.parts[:1])
    assert (west, south, east, north) == pytest.approx((10, 20, 12, 21), abs=1e-4)
    west, south, east, north = M.box_of(shape, shape.parts)
    assert (west, south, east, north) == pytest.approx((10, -5, 30.5, 21), abs=1e-4)
    across = M.prepare([shapely.box(178, -18, 180, -16), shapely.box(-180, -17, -179, -16.5)], [])
    west, south, east, north = M.box_of(across, across.parts)
    assert west == pytest.approx(178, abs=1e-4) and east == pytest.approx(-179, abs=1e-4)
    assert (south, north) == pytest.approx((-18, -16), abs=1e-4)
