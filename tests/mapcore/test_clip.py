"""Cutting shapes to a rectangle never fails on a shape whose outline crosses itself (P5-T2t, VIS-1)."""
import numpy as np
import shapely

from mapcore.geo.clip import clip_by_rect

# A made-up outline crossing itself, on which GEOS's own clip_by_rect throws for this rectangle.
CROSSED = shapely.Polygon([(4, 0), (0, 4), (4, 1), (0, 1), (0, 4), (4, 0)])
BOX = (1, 1, 3, 3)


def test_geos_itself_throws_on_the_crossed_outline():
    try:
        shapely.clip_by_rect(CROSSED, *BOX)
    except shapely.errors.GEOSException:
        return
    raise AssertionError("GEOS no longer throws: this test's shape no longer shows the fault")


def test_a_chunk_with_a_crossed_outline_is_still_cut_and_the_others_unchanged():
    square = shapely.box(0, 0, 2, 2)
    out = clip_by_rect(np.array([square, CROSSED, square], object), *BOX)
    assert len(out) == 3
    assert out[0].equals(shapely.box(1, 1, 2, 2)) and out[2].equals(out[0])
    assert not out[1].is_empty   # repaired and cut, not left out
    assert shapely.box(*BOX).buffer(1e-9).contains(out[1])


def test_one_shape_alone():
    assert not clip_by_rect(CROSSED, *BOX).is_empty
    assert clip_by_rect(shapely.box(0, 0, 2, 2), *BOX).equals(shapely.box(1, 1, 2, 2))
