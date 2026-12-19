"""P6-T11: an area's width and height in Details (DP312; INF-1).

From the area's bounding box, all its parts together; the width along the box's middle latitude, so it is not
stretched towards the poles; a box across the 180 degree line measured the short way round. Said just after the
area line: "About 47 kilometres east to west and 42 kilometres north to south."
"""
from __future__ import annotations

import math

import pytest

from mapcore.geo import geodesy
from mapcore.session import MapSession


def _details_of(pack, lat, lon, name):
    s = MapSession(packs=[pack], saved_state={"lat": lat, "lon": lon, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        area = next(a for a in s.store.at(lat, lon) if a.name == name)
        s.run("panel.select", item=area.id)
        return s.details().splitlines(), s
    finally:
        s.store.close()


# The measure -------------------------------------------------------------------------------------------------------

def test_near_the_equator_a_degree_each_way_is_about_111_kilometres():
    width, height = geodesy.box_size_m([32.5, -0.5, 33.5, 0.5])
    assert width == pytest.approx(111_320, rel=0.001) and height == pytest.approx(110_570, rel=0.001)


def test_far_north_the_width_is_along_the_middle_latitude():
    # A Norwegian county's sized box, 60 to 62 north: a degree of longitude at 61 north is about 54 kilometres.
    width, height = geodesy.box_size_m([8.0, 60.0, 10.0, 62.0])
    assert width == pytest.approx(2 * geodesy.parallel_radius_m(61.0) * math.pi / 180, rel=1e-9)
    assert width == pytest.approx(108_200, rel=0.002) and height == pytest.approx(222_900, rel=0.002)


def test_across_the_180_degree_line_it_is_measured_the_short_way_round():
    # West greater than east (AD-17): Fiji's box, 177 east to 178.3 west, is 4.7 degrees wide, not 355.
    width, _height = geodesy.box_size_m([177.0286183, -19.2161346, -178.2856339, -15.7099801])
    assert 490_000 < width < 510_000


# Details -----------------------------------------------------------------------------------------------------------

def test_details_says_width_and_height_just_after_the_area(test_pack):
    lines, _s = _details_of(test_pack, 51.06, -1.31, "Hampshire")
    i = lines.index("Area: 3,700 square kilometres")
    assert lines[i + 1] == "About 86 kilometres east to west and 75 kilometres north to south."


def test_near_the_equator(test_pack):
    lines, _s = _details_of(test_pack, 0.5, 33.0, "Uganda")
    assert "About 610 kilometres east to west and 630 kilometres north to south." in lines


def test_far_north(test_pack):
    lines, _s = _details_of(test_pack, 60.5, 8.5, "Norway")
    assert "About 1,030 kilometres east to west and 2,520 kilometres north to south." in lines


def test_across_the_180_degree_line(test_pack):
    lines, _s = _details_of(test_pack, -17.8, 178.0, "Fiji")
    assert "About 500 kilometres east to west and 390 kilometres north to south." in lines
    lines, _s = _details_of(test_pack, 65.0, 178.0, "Chukotka Autonomous Okrug")
    assert "About 690 kilometres east to west and 450 kilometres north to south." in lines


def test_in_the_units_you_have_chosen(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        s.settings.set("units", "imperial")
        assert "About 54 miles east to west and 47 miles north to south." in s.details().splitlines()
    finally:
        s.store.close()


def test_a_line_or_a_place_has_no_width_and_height(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 100})
    s.start()
    try:
        near = s.store.nearby(s.world.lat, s.world.lon, 200_000, limit=50, exclude={a.id for a in s.areas})
        line = next(n.area for n in near if s._geometry(n.area) != "area")
        s.run("panel.select", item=line.id)
        assert not any(t.endswith("north to south.") for t in s.details().splitlines())
    finally:
        s.store.close()
