"""The trial stage river-areas: keeping the stretches of a river's water that are wide enough."""
import shapely

from mapdata.stages import river_areas as ra

M = 1 / 110574


def test_only_the_stretch_wide_enough_is_kept():
    narrow = shapely.box(0, 0, 0.3, 200 * M)
    wide = shapely.box(0.3, 0, 0.9, 1000 * M)
    got = ra.wide_part(shapely.union_all([narrow, wide]), 500)
    assert len(shapely.get_parts(got)) == 1   # joined across the grid squares
    assert abs(got.bounds[0] - 0.3) < 0.003 and got.bounds[2] > 0.899
    assert abs(ra.km2(got) / ra.km2(wide) - 1) < 0.02


def test_a_river_nowhere_wide_enough_gives_nothing():
    assert ra.wide_part(shapely.box(0, 0, 0.3, 200 * M), 500).is_empty


def test_small_parts_go_and_small_islands_are_filled():
    big = shapely.box(0, 0, 0.1, 0.1).difference(shapely.box(0.01, 0.01, 0.011, 0.011))
    big = big.difference(shapely.box(0.04, 0.04, 0.07, 0.07))
    got = ra.tidy(shapely.union_all([big, shapely.box(0.5, 0, 0.501, 0.001)]), 1, 1)
    assert len(shapely.get_parts(got)) == 1
    assert shapely.get_num_interior_rings(shapely.get_parts(got)[0]) == 1


def test_only_water_tagged_as_a_river_counts():
    assert ra.is_river({"natural": "water", "water": "river"})
    assert ra.is_river({"waterway": "riverbank"})
    assert not ra.is_river({"natural": "water"}) and not ra.is_river({"natural": "water", "water": "reservoir"})
