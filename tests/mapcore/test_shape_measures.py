"""The measures of an area's shape, for shape mode (P6-T25; DP331 to DP334, TCH-5).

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
    assert m.slice_widths == pytest.approx([111_000] * 10, rel=0.01)
    assert all(v == pytest.approx(0.5, abs=0.01) for v in m.halves.values())
    # The widest circle is the square's own width, at its middle.
    assert m.widest_m == pytest.approx(111_000, rel=0.02)
    assert (m.widest_lat, m.widest_lon) == pytest.approx((0.5, 0.5), abs=0.02)


def test_a_long_rectangle_at_30_degrees_is_4_times_as_long_running_north_north_east():
    m = measured(RECT_30)
    assert m.ratio == pytest.approx(4.0, rel=0.01)
    assert m.long_bearing == pytest.approx(30.0, abs=0.5)
    assert m.long_m == pytest.approx(4 * 111_000, rel=0.01) and m.short_m == pytest.approx(111_000, rel=0.01)
    assert m.slice_widths == pytest.approx([111_000] * 10, rel=0.02)
    assert m.compact == pytest.approx(4 * math.pi * 4 / 100, abs=0.01)   # 4 pi A / P squared, A 4 and P 10


def test_an_l_has_bays_tapers_and_leans_south_west():
    m = measured(L_SHAPE)
    assert m.solid == pytest.approx(5 / 7, abs=0.01)   # 5 squares of a hull of 7
    assert m.halves["west"] == pytest.approx(0.7, abs=0.01) and m.halves["south"] == pytest.approx(0.7, abs=0.01)
    widths = m.slice_widths
    assert max(widths) == pytest.approx(3 * 111_000, rel=0.02) and min(widths) == pytest.approx(111_000, rel=0.02)


def test_a_ring_of_islands_has_12_parts_and_fills_little_of_its_hull():
    m = measured(RING)
    assert m.parts == 12 and m.parts_total == 12
    assert m.largest_share == pytest.approx(1 / 12, abs=0.01)
    assert m.solid < 0.1 and m.convex <= 1.0
    assert m.bands == [(100.0, 1000.0, 11)]   # each about 22 by 22 kilometres
    assert 0.0 in m.slice_widths   # slices across the middle of the ring miss every island


def test_a_shape_across_the_180_degree_line_measures_as_the_same_shape_at_0_degrees():
    a, b = measured(ACROSS), measured(AT_ZERO)
    assert a.parts == 1   # the two halves the pack holds are one part
    for name in ("area_km2", "long_m", "short_m", "compact", "solid", "convex", "widest_m"):
        assert getattr(a, name) == pytest.approx(getattr(b, name), rel=0.01), name
    assert a.widest_lon == pytest.approx(180.0, abs=0.05) or a.widest_lon == pytest.approx(-180.0, abs=0.05)


def test_the_coast_and_the_land_border_are_measured_apart():
    land = [shapely.box(0, 0, 2, 2)]
    neighbour = [shapely.box(2, 0, 4, 2)]   # its east side is a land border, the rest coast
    m = measured(land, neighbours=neighbour)
    assert m.coast_share == pytest.approx(0.75, abs=0.03)
    assert m.coast_wiggle == pytest.approx(1.0, abs=0.02) and m.border_wiggle == pytest.approx(1.0, abs=0.02)
    assert measured(land).coast_share == 0.0 or measured(land).border_wiggle is None   # with none, all coast
    unknown = M.measure(M.prepare(land, None))
    assert unknown.coast_share is None


def test_a_jagged_coast_is_longer_than_its_smoothed_copy():
    # A square whose south side is a saw with teeth a fortieth of its side deep and wide.
    n = 40
    saw = [(i / n * 2, (0.05 if i % 2 else 0.0)) for i in range(n + 1)]
    jagged = [shapely.Polygon(saw + [(2, 2), (0, 2)])]
    m = measured(jagged)
    assert m.coast_wiggle > measured([shapely.box(0, 0, 2, 2)]).coast_wiggle + 0.05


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
    assert m.slice_widths == pytest.approx(expected.slice_widths, rel=0.01)
    assert m.halves == pytest.approx(expected.halves, abs=0.01)


def test_a_slice_narrower_than_the_tolerance_has_no_land_and_counts_have_commas():
    # Found writing the batch 3 checklist: Scotland's slices holding only Rockall said "narrowest in the south-west,
    # about 0 metres", and a count of islands was "6666".
    import dataclasses
    m = measured(RECT_30)
    widths = [5.0, 0.0, 0.0, 24000.0, 230000.0, 360000.0, 260000.0, 67000.0, 950.0, 17000.0]
    m = dataclasses.replace(m, slice_widths=widths, tolerance_m=4000.0)
    text = M.taper_words(m)
    assert "about 0 metres" not in text and "about 17 kilometres" in text
    assert text.endswith("Some slices across it have no land.")
    m = dataclasses.replace(m, parts=6803, largest_share=0.87, bands=[(0.0, 1.0, 6666)])
    assert M.fragment_words(m) == ("6,803 parts. The largest is 87 percent of the area. "
                                   "Others: 6,666 under 1 square kilometre.")


def test_no_parts_measures_nothing():
    assert M.measure(M.prepare([], [])) is None


# The approved words ------------------------------------------------------------------------------------------------

def test_the_words_for_a_square():
    said = words(measured(SQUARE, neighbours=[]))
    assert said == {
        "long": "About as wide as it is tall.",
        "character": "Compact and blocky, with smooth borders.",
        "taper": "About the same width all along, about 110 kilometres.",
        "balance": "Its area is spread fairly evenly.",
        "fragments": "One part.",
        "wiggle": "All coast, fairly straight.",
        "widest": "At its widest, a circle 110 kilometres across fits inside.",
    }


def test_the_words_for_the_long_rectangle_and_the_l():
    said = words(measured(RECT_30))
    assert said["long"] == "About 1.4 times as tall as it is wide."
    assert said["character"] == "Long and narrow, with smooth borders."
    said = words(measured(L_SHAPE))
    assert said["character"] == ("Roughly as wide as it is tall, with smooth borders. It fills only 71 percent of a "
                                 "band stretched round it, so it has deep bays or gaps.")
    assert said["balance"] == ("About 70 percent of its area is in the southern half, and 70 percent in the "
                               "western half.")
    assert said["taper"] in ("Widest in the west, about 330 kilometres, narrowing to 110 kilometres in the east.",
                             "Widest in the south, about 330 kilometres, narrowing to 110 kilometres in the north.")


def test_the_words_for_the_ring_of_islands():
    said = words(measured(RING))
    assert said["fragments"] == ("12 parts. The largest is 8 percent of the area. "
                                 "Others: 11 of 100 to 1,000 square kilometres.")
    assert said["taper"].endswith("Some slices across it have no land.")
    assert said["character"].startswith("Sprawling and broken up, ")


def test_the_coast_and_border_words():
    m = measured([shapely.box(0, 0, 2, 2)], neighbours=[shapely.box(2, 0, 4, 2)])
    assert words(m)["wiggle"] == "The coast is fairly straight; the land border is fairly straight."
    inland = measured([shapely.box(0, 0, 2, 2)], neighbours=[shapely.box(-2, -2, 4, 0), shapely.box(-2, 2, 4, 4),
                                                             shapely.box(-2, 0, 0, 2), shapely.box(2, 0, 4, 2)])
    assert words(inland)["wiggle"] == "No coast; the border is fairly straight."
    assert words(M.measure(M.prepare([shapely.box(0, 0, 2, 2)], None)))["wiggle"] == "The outline is fairly straight."


def test_the_numbers_for_the_panel():
    m = measured(SQUARE, neighbours=[])
    nums = {d["key"]: d["numbers"] for d in M.describe(m)}
    assert nums["long"][:2] == ["Width, east to west: 110 kilometres.", "Height, north to south: 110 kilometres."]
    # The optimised bounding box is there for every shape, even one it adds nothing to (P6-T70).
    assert len(nums["long"]) == 6 and nums["long"][-1] == "Optimised bounding box ratio, height to width: 1.00."
    assert nums["character"] == ["Compactness: 0.79. A circle is 1.",
                                 "Solidity: 1.00. A shape with no bays or gaps is 1.",
                                 "Smoothness: 1.00. An edge with no indents is 1."]
    assert len(nums["taper"]) == 10 and nums["taper"][1] == "Slice 2 of 10: 110 kilometres."
    assert nums["taper"][0].startswith("Slice 1 of 10, the ") and " end: " in nums["taper"][-1]
    assert nums["balance"] == [f"{h} half: 50 percent." for h in ("Northern", "Southern", "Western", "Eastern")]
    assert nums["fragments"] == ["Area: 12,400 square kilometres.", "Parts: 1.",
                                 "Largest part: 100 percent of the area."]
    assert nums["wiggle"] == ["Coast: 1.00 times as long as if it were smooth.", "No land border.",
                              "Whole outline: 1.00 times as long as if it were smooth."]
    assert nums["widest"][0] == "Circle: 110 kilometres across."
    assert nums["widest"][1].startswith("Centre of the circle: ")
    assert [d["title"] for d in M.describe(m)] == ["Tall or wide", "Compact, solid and smooth", "Tapering",
                                                   "Balance", "Parts", "Coast and border", "Widest point"]


def test_miles_when_chosen():
    said = words(measured(SQUARE))
    assert "kilometres" in said["widest"]
    m = measured(SQUARE)
    assert "miles" in M.widest_words(m, "imperial")
    assert "square miles" in M.numbers(m, "imperial")["fragments"][0]


def test_tall_or_wide_is_with_north_at_the_top():
    """P6-T68; P6-T70: the sentence says nothing of a slant."""
    tall, wide = measured([shapely.box(0, 0, 1, 1.6)]), measured([shapely.box(0, 0, 3, 1)])
    assert words(tall)["long"] == "About 1.6 times as tall as it is wide."
    assert words(wide)["long"] == "About 3 times as wide as it is tall."


def test_the_optimised_bounding_box_is_under_the_height():
    """P6-T70: its angle, width, height and ratio, a line each. Its height is its long side."""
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
    assert len(M.describe(m)) == 7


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
