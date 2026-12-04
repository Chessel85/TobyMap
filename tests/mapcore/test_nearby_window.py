"""Nearby and Contained by match the map window (P4-T17az, NAV-13, INF-3, DP230).

Nearby looks in the map window, not a circle of the scale distance, and never lists a feature wholly outside it. A
feature counts when any part of it is in the window, on the map's own projection: its size, scale and, with
heading-up, its turn. The window test is render.window.Window; Store.in_window applies it to a feature.
"""
import math

import pytest

from mapcore.geo import geodesy
from mapcore.render import globe, scene
from mapcore.render.window import Window
from mapcore.session import MapSession
from mapcore.store.store import Near

STATION = (50.9074977, -1.4142289)


class _World:
    def __init__(self, lat, lon, zoom_m, heading=0.0, orientation="cardinal"):
        self.lat, self.lon, self.zoom_m, self.heading, self.orientation = lat, lon, zoom_m, heading, orientation


def window(lat=51.0, lon=-1.0, zoom_m=10_000.0, width=800, height=600, heading=0.0, heading_up=False):
    return Window.of(_World(lat, lon, zoom_m, heading), width, height, heading_up)


def toward(lat, lon, bearing, metres):
    move = geodesy.step_geodesic(lat, lon, bearing, metres)
    return move.lat, move.lon


# The window itself -------------------------------------------------------------------------------------------------

def test_the_scale_distance_is_the_nearest_edge_of_an_800_by_600_window():
    """The scale distance is drawn 300 pixels from the centre (scene.ZOOM_RADIUS_PX), half of 600."""
    w = window()
    assert w.inner_m == pytest.approx(10_000.0, rel=0.02) and w.inner_m < 10_000.0
    corner = math.asin(math.hypot(400, 300) / 300 * math.sin(10_000.0 / geodesy.R_MEAN_M)) * geodesy.R_MEAN_M
    assert w.reach_m == pytest.approx(corner, rel=0.02) and w.reach_m > corner


def test_a_point_beyond_the_scale_distance_is_in_the_window_across_but_not_up_and_down():
    w = window()
    assert w.contains(*toward(51.0, -1.0, 90.0, 12_500.0))      # 375 pixels east: inside 400
    assert w.contains(*toward(51.0, -1.0, 270.0, 12_500.0))
    assert not w.contains(*toward(51.0, -1.0, 0.0, 12_500.0))   # 375 pixels north: beyond 300
    assert not w.contains(*toward(51.0, -1.0, 180.0, 12_500.0))
    assert w.contains(*toward(51.0, -1.0, 45.0, 13_000.0))      # towards the corner
    assert not w.contains(*toward(51.0, -1.0, 90.0, 14_000.0))  # beyond the edge


def test_heading_up_turns_the_window():
    """Facing east with heading-up, east is at the top, so the window's long side runs north and south."""
    w = window(heading=90.0, heading_up=True)
    assert w.view.up == 90.0
    assert w.contains(*toward(51.0, -1.0, 0.0, 12_500.0))
    assert not w.contains(*toward(51.0, -1.0, 90.0, 12_500.0))


def test_a_wide_window_sees_the_whole_hemisphere_and_nothing_behind():
    w = window(zoom_m=10_000_000.0, width=1600, height=1600)
    assert w.reach_m == pytest.approx(math.pi / 2 * geodesy.R_MEAN_M, rel=0.02)
    assert w.contains(-51.0, 179.0) is False and w.contains(0.0, 60.0)
    assert w.boxes == [(-180.0, w.boxes[0][1], 180.0, 90.0)], "the north pole is in view"


def test_the_window_reach_in_latitude_and_longitude_crosses_the_180_degree_line():
    w = window(lat=-16.5, lon=179.95, zoom_m=25_000.0)
    assert len(w.boxes) == 2
    assert w.box_may_meet((-179.99, -16.6, -179.9, -16.4))
    assert w.box_may_meet((179.0, -16.6, -179.0, -16.4)), "a box across the line"
    assert not w.box_may_meet((-179.0, -16.6, -178.5, -16.4))
    assert not w.box_may_meet((179.9, -20.0, 180.0, -19.5))


def test_a_line_through_the_corner_meets_the_window_though_its_ends_are_outside():
    import shapely

    w = window()   # 13.3 kilometres to each side, 10 up and down

    def at(east_km, north_km):
        return toward(51.0, -1.0, math.degrees(math.atan2(east_km, north_km)), math.hypot(east_km, north_km) * 1000)

    a, b = at(12.0, 10.8), at(14.0, 8.8)   # above the window, and right of it; between, it cuts the corner
    assert not w.contains(*a) and not w.contains(*b) and w.contains(*at(13.0, 9.8))
    line = shapely.LineString([(a[1], a[0]), (b[1], b[0])])
    assert w.meets([line])
    far = shapely.LineString([(lon + 0.5, lat) for lat, lon in (a, b)])
    assert not w.meets([far])


def test_the_window_is_the_one_the_map_is_drawn_from():
    world = _World(50.0, 10.0, 50_000.0, heading=30.0)
    w = Window.of(world, 1000, 500, heading_up=True)
    assert w.view == scene.view_for(world, 1000, 500, True)
    lat, lon = toward(50.0, 10.0, 70.0, 60_000.0)
    x, y = globe.to_screen(w.view, 1000, 500, lat, lon)
    assert w.contains(lat, lon) == (0 <= x <= 1000 and 0 <= y <= 500)


# Nearby --------------------------------------------------------------------------------------------------------------

def make(test_pack, size, zoom_m=5000, **settings):
    s = MapSession(packs=[test_pack], settings={"values": {"nearby_count": 30, **settings}},
                   saved_state={"lat": STATION[0], "lon": STATION[1], "zoom_m": zoom_m, "step_m": 1000})
    s.start()
    s.map_size = size
    return s


def nearby_ids(s):
    return [i["id"] for i in next(g for g in s.panel() if g["id"] == "nearby")["items"]]


LAKE = "osm:r10303325"   # 7.4 kilometres north-west of the station: 305 pixels west and 327 north at 5 kilometres


def test_nearby_lists_a_feature_beyond_the_scale_distance_that_is_in_the_window(test_pack):
    """At 5 kilometres the scale distance is 300 pixels from the centre. The lake, 7.4 kilometres away, was beyond the
    circle Nearby looked in; in a window 800 pixels high it is in view, so it is listed."""
    s = make(test_pack, (800, 800))
    try:
        assert LAKE in nearby_ids(s)
    finally:
        s.store.close()


def test_nearby_never_lists_a_feature_wholly_outside_the_window(test_pack):
    """In a window 600 pixels high the lake is 27 pixels above the top: left out. Every item listed has some part in
    the window."""
    s = make(test_pack, (800, 600))
    try:
        ids = nearby_ids(s)
        assert LAKE not in ids
        w = s._window()
        for identifier in ids:
            area, lat, lon = s._spots[("nearby", identifier)]
            distance = geodesy.distance_m(s.world.lat, s.world.lon, lat, lon)
            assert s.store.in_window(Near(area, distance, 0.0, lat, lon, False), w), identifier
    finally:
        s.store.close()


def test_nearby_follows_the_window_size_and_its_turn(test_pack):
    """The window size reaches the core (map_size), and Nearby is made again when it changes; with heading-up the
    window turns with you: facing north-west, the lake is straight ahead, 7.4 kilometres up a window 800 by 600."""
    s = make(test_pack, (800, 600))
    try:
        assert LAKE not in nearby_ids(s)
        s.map_size = (800, 800)
        assert LAKE in nearby_ids(s)
        s.map_size = (600, 1000)
        assert LAKE not in nearby_ids(s), "305 pixels west, beyond the 300 of a window 600 wide"
    finally:
        s.store.close()


def test_the_shell_says_the_map_size_and_the_panel_is_made_again(test_pack):
    """The shells say the map's size before the first panel and whenever it changes (map_resized), not only when the
    map is drawn: the panel and look around then list from the same window. The same size again changes nothing."""
    s = make(test_pack, (800, 600))
    try:
        assert LAKE not in nearby_ids(s)
        r = s.map_resized(800, 800)
        assert r.panel_stale and s.map_size == (800, 800)
        assert LAKE in nearby_ids(s)
        assert not s.map_resized(800, 800).panel_stale
        assert not s.map_resized(0, 0).panel_stale and s.map_size == (800, 800), "a map not yet laid out"
    finally:
        s.store.close()


def test_look_around_plays_what_nearby_lists(test_pack):
    s = make(test_pack, (800, 800))
    try:
        r = s.press("L", "map")
        assert LAKE in [i["id"] for i in r.scan["items"]]
    finally:
        s.store.close()


# Contained by (DP230) ------------------------------------------------------------------------------------------------

def contained_ids(s) -> set[str]:
    from mapcore import report as report_mod

    items = next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")["items"]
    return {c["id"] for h in items for c in h.get("children") or () if not report_mod.is_report_line(c["id"])}


def test_contained_by_lists_only_what_has_some_part_in_the_window(test_pack):
    """Hampshire at Winchester, at 50 kilometres: the window 800 by 600 holds one feature inside Hampshire, which has
    some part in it; a window 300 pixels square, the scale distance 150 pixels from the centre, holds none."""
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 50000, "step_m": 1000})
    s.start()
    try:
        assert s.current_feature.id == "osm:r172799"
        s.map_size = (800, 600)
        listed = contained_ids(s)
        assert len(listed) == 1
        w = s._window()
        for identifier in listed:
            near = s.store.measure(s.store.feature(identifier), s.world.lat, s.world.lon)
            assert near is not None and s.store.in_window(near, w), identifier
        s.map_size = (300, 300)
        assert contained_ids(s) == set()
    finally:
        s.store.close()
