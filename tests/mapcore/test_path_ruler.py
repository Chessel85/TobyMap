"""Measuring along a move's path (P5-T13q; NFR-1).

A search along a long path, such as a move round a county's border, measures hundreds of crossings along it, so
the path is made ready once, as a PathRuler, and each measure gives what measuring the plain list of points gives.
"""
from __future__ import annotations

import math

import pytest

from mapcore.store.store import PathRuler, _along_m, _closest_m

PATH = [(50.84, -0.94), (50.90, -0.90), (51.00, -0.85), (51.08, -0.75), (51.10, -0.76)]


def _by_hand(path, lat, lon):
    """The nearest point of each segment in a flat view round the point, as the store measures, worked out one
    segment at a time."""
    r = 6_371_008.8
    q_lat, q_lon = math.radians(lat), math.radians(lon)
    best, along, before = None, 0.0, 0.0
    for (a_lat, a_lon), (b_lat, b_lon) in zip(path, path[1:]):
        a = (math.radians(a_lat), math.radians(a_lon))
        b = (math.radians(b_lat), math.radians(b_lon))
        seg = 2 * math.asin(math.sqrt(math.sin((b[0] - a[0]) / 2) ** 2
                                      + math.cos(a[0]) * math.cos(b[0]) * math.sin((b[1] - a[1]) / 2) ** 2))
        ax, ay = (a[1] - q_lon) * math.cos(q_lat), a[0] - q_lat
        dx, dy = (b[1] - a[1]) * math.cos(q_lat), b[0] - a[0]
        length2 = dx * dx + dy * dy
        t = min(1.0, max(0.0, -(ax * dx + ay * dy) / length2)) if length2 else 0.0
        d = math.hypot(ax + t * dx, ay + t * dy)
        if best is None or d < best:
            best, along = d, before + t * seg
        before += seg
    return best * r, along * r


@pytest.mark.parametrize("lat, lon", [(50.84, -0.94), (50.95, -0.86), (51.05, -0.70), (51.10, -0.76), (50.5, -1.2)])
def test_a_ruler_measures_as_the_list_of_points_does(lat, lon):
    ruler = PathRuler(PATH)
    closest, along = ruler.closest_m(lat, lon)
    assert (closest, along) == pytest.approx(_closest_m(PATH, lat, lon), rel=1e-9, abs=1e-6)
    assert (closest, along) == pytest.approx(_by_hand(PATH, lat, lon), rel=1e-6, abs=1e-3)
    assert _along_m(ruler, lat, lon) == pytest.approx(along)


def test_the_end_of_the_path_is_its_whole_length_along():
    ruler = PathRuler(PATH)
    whole = _by_hand(PATH, *PATH[-1])[1]
    assert ruler.closest_m(*PATH[-1]) == pytest.approx((0.0, whole), abs=1e-3)
    assert ruler.closest_m(*PATH[0]) == pytest.approx((0.0, 0.0), abs=1e-6)


def test_many_points_measured_together_as_one_at_a_time():
    """The crossings of a move are measured along it all together (P5-T13q), in batches small enough for the
    browser's memory, however long the path."""
    import numpy as np

    rng = np.random.default_rng(3)
    lats = rng.uniform(50.8, 51.2, 300)
    lons = rng.uniform(-1.0, -0.7, 300)
    ruler = PathRuler(PATH)
    one_by_one = [ruler.closest_m(a, o)[1] for a, o in zip(lats, lons)]
    assert ruler.along_many(lats, lons) == pytest.approx(one_by_one, rel=1e-9, abs=1e-6)
    assert ruler.along_many(lats, lons, cells=5) == pytest.approx(one_by_one, rel=1e-9, abs=1e-6)
    assert len(ruler.along_many([], [])) == 0
