"""The made-up network town (P5-T1b, design docs/plan/p5-t1-design.md section 9): the files are the tool's, byte for
byte, and each case is drawn as the design says, checked from the shared points alone, as the network stage will
find them. A point counts 1 where it is a way's end and 2 where it is in a way's middle (design 4.1)."""
from __future__ import annotations

import importlib.util
import math
from collections import Counter
from pathlib import Path

import pytest

from mapdata.stages.osm_source import RawSamples

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("make_network_samples", REPO / "tools" / "make_network_samples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def town():
    return RawSamples(REPO / "tests" / "samples" / "network")


def key(coords) -> tuple[int, int]:
    return round(coords[0] * 1e7), round(coords[1] * 1e7)


def weights(objects) -> Counter:
    w = Counter()
    for o in objects:
        cs = list(o.shape.coords)
        for i, c in enumerate(cs):
            w[key(c)] += 1 if i in (0, len(cs) - 1) else 2
    return w


def metres(a, b) -> float:
    lat = math.radians((a[1] + b[1]) / 2)
    return math.hypot((b[0] - a[0]) * 111_320 * math.cos(lat), (b[1] - a[1]) * 111_230)


def bearing(a, b) -> float:
    lat = math.radians((a[1] + b[1]) / 2)
    return math.degrees(math.atan2((b[0] - a[0]) * math.cos(lat), b[1] - a[1])) % 360


def ways(town, *, kind: str, name: str | None = None) -> list:
    return [o for o in town.objects if o.kind == "way" and kind in o.tags and (name is None or o.tags.get("name") == name)]


def nodes(town, **tags) -> list:
    return [o for o in town.objects if o.kind == "node" and all(o.tags.get(k) == v for k, v in tags.items())]


def test_files_are_the_tools_byte_for_byte(tool):
    for path, text in tool.files().items():
        assert path.read_bytes() == text.encode("utf-8"), f"{path.name} differs: run tools/make_network_samples.py"


def test_boxes_are_whole_pack_tiles_side_by_side(tool):
    west, east = tool.BOXES["network-west"], tool.BOXES["network-east"]
    assert west[2] == east[0] and west[1] == east[1] and west[3] == east[3]
    assert west == (-1.53809, 50.78979, -1.49414, 50.81177)


def test_long_road_crosses_into_the_east_sample_and_far_lane_is_only_there(tool, town):
    west, east = tool.BOXES["network-west"], tool.BOXES["network-east"]
    long_road = ways(town, kind="highway", name="Long Road")
    xs = [c[0] for o in long_road for c in o.shape.coords]
    assert min(xs) < west[2] < max(xs) < east[2]
    text_east = (REPO / "tests" / "samples" / "network" / "network-east.geojson").read_text(encoding="utf-8")
    text_west = (REPO / "tests" / "samples" / "network" / "network-west.geojson").read_text(encoding="utf-8")
    assert "Far Lane" in text_east and "Far Lane" not in text_west
    far = ways(town, kind="highway", name="Far Lane")[0]
    roads = weights(ways(town, kind="highway"))
    assert roads[key(long_road[-1].shape.coords[-1])] == 3   # a T-junction with Far Lane
    assert key(long_road[-1].shape.coords[-1]) in {key(c) for c in far.shape.coords}


def test_three_road_junction(town):
    roads = weights(ways(town, kind="highway"))
    ash = ways(town, kind="highway", name="Ash Road")[0]
    j = key(ash.shape.coords[-1])
    assert roads[j] == 3
    for name in ("Beech Road", "Cedar Road"):
        cs = list(ways(town, kind="highway", name=name)[0].shape.coords)
        assert key(cs[0]) == j and roads[key(cs[-1])] == 1   # a dead end at the other end
    assert roads[key(ash.shape.coords[0])] == 1


def test_bend_lane_arrives_facing_north(town):
    cs = list(ways(town, kind="highway", name="Bend Lane")[0].shape.coords)
    assert bearing(cs[0], cs[1]) == pytest.approx(90, abs=1)        # sets off east
    end = cs[-1]
    back = next(c for c in reversed(cs) if metres(c, end) >= 15)     # the last 15 metres of the real road
    assert bearing(back, end) == pytest.approx(0, abs=1) or bearing(back, end) == pytest.approx(360, abs=1)
    assert weights(ways(town, kind="highway"))[key(end)] == 3        # a T with Top Road


def test_turn_street_turns_sharply_keeping_its_name(town):
    cs = list(ways(town, kind="highway", name="Turn Street")[0].shape.coords)
    j = cs[1]
    assert weights(ways(town, kind="highway"))[key(j)] == 3
    turn = (bearing(j, cs[2]) - bearing(cs[0], j)) % 360
    assert 120 <= turn <= 165                                        # sharply right
    straight = list(ways(town, kind="highway", name="Straight Road")[0].shape.coords)
    assert key(straight[0]) == key(j) and bearing(straight[0], straight[1]) == pytest.approx(0, abs=1)


def test_staggered_crossroads_15_metres_apart(town):
    roads = weights(ways(town, kind="highway"))
    north = list(ways(town, kind="highway", name="North Lane")[0].shape.coords)[-1]
    south = list(ways(town, kind="highway", name="South Lane")[0].shape.coords)[0]
    assert roads[key(north)] == 3 and roads[key(south)] == 3
    assert metres(north, south) == pytest.approx(15, abs=0.5)


def test_dual_carriageway_and_cross_road(town):
    bypass = ways(town, kind="highway", name="Bypass")
    one_way = [o for o in bypass if o.tags.get("oneway") == "yes"]
    assert len(one_way) == 2
    a, b = (list(o.shape.coords) for o in one_way)
    assert key(a[0]) == key(b[-1]) and key(a[-1]) == key(b[0])     # opposite ways between the same two forks
    roads = weights(ways(town, kind="highway"))
    assert roads[key(a[0])] == 3 and roads[key(a[-1])] == 3
    cross = list(ways(town, kind="highway", name="Cross Road")[0].shape.coords)
    assert roads[key(cross[1])] == 4 and roads[key(cross[2])] == 4  # crossing each carriageway at a shared point
    assert metres(cross[1], cross[2]) == pytest.approx(16, abs=0.5)


def test_roundabout_with_four_exits_drawn_clockwise(town):
    ring = [o for o in ways(town, kind="highway") if o.tags.get("junction") == "roundabout"]
    assert len(ring) == 1
    cs = list(ring[0].shape.coords)
    assert key(cs[0]) == key(cs[-1])
    area2 = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(cs, cs[1:]))
    assert area2 < 0                                                 # clockwise, as traffic goes in Great Britain
    on_ring = {key(c) for c in cs}
    roads = weights(ways(town, kind="highway"))
    exits = [o for o in ways(town, kind="highway") if o.tags.get("name", "").endswith("Avenue")]
    assert sorted(o.tags["name"] for o in exits) == ["East Avenue", "North Avenue", "South Avenue", "West Avenue"]
    for o in exits:
        start = key(o.shape.coords[0])
        assert start in on_ring and roads[start] == 3


def test_one_way_street_and_dead_end_on_church_road(town):
    roads = weights(ways(town, kind="highway"))
    narrow = ways(town, kind="highway", name="Narrow Street")[0]
    assert narrow.tags.get("oneway") == "yes"
    assert roads[key(narrow.shape.coords[0])] == 3 and roads[key(narrow.shape.coords[-1])] == 3
    close = list(ways(town, kind="highway", name="Quiet Close")[0].shape.coords)
    assert roads[key(close[-1])] == 1
    assert key(nodes(town, highway="turning_circle")[0].shape.coords[0]) == key(close[-1])


def test_loop_comes_back_to_its_junction(town):
    loop = list(ways(town, kind="highway", name="Loop Road")[0].shape.coords)
    stem = list(ways(town, kind="highway", name="Stem Road")[0].shape.coords)
    assert key(loop[0]) == key(loop[-1]) == key(stem[-1])
    assert weights(ways(town, kind="highway"))[key(stem[-1])] == 3


def test_long_road_stop_points(town):
    long_road = ways(town, kind="highway", name="Long Road")
    on_road = {key(c) for o in long_road for c in o.shape.coords}
    roads = weights(ways(town, kind="highway"))
    zebra = nodes(town, highway="crossing")[0]
    assert key(zebra.shape.coords[0]) in on_road and roads[key(zebra.shape.coords[0])] == 2   # not a junction
    stop = nodes(town, highway="bus_stop")[0]
    assert key(stop.shape.coords[0]) not in on_road                  # beside the road, not on it
    nearest = [o.shape.interpolate(o.shape.project(stop.shape)) for o in long_road]
    assert min(metres(stop.shape.coords[0], p.coords[0]) for p in nearest) == pytest.approx(12, abs=0.5)   # under 25
    bridge = [o for o in long_road if o.tags.get("bridge") == "yes"]
    assert len(bridge) == 1
    footpath = ways(town, kind="highway")
    footpath = [o for o in footpath if o.tags.get("highway") == "footway"][0]
    assert "name" not in footpath.tags and roads[key(footpath.shape.coords[0])] == 3


def test_bridge_over_the_little_river_and_the_confluence(town):
    little = ways(town, kind="waterway", name="Little River")[0]
    long_road = ways(town, kind="highway", name="Long Road")
    bridge = [o for o in long_road if o.tags.get("bridge") == "yes"][0]
    assert little.shape.crosses(bridge.shape)
    assert not {key(c) for c in little.shape.coords} & {key(c) for o in long_road for c in o.shape.coords}
    water = weights(ways(town, kind="waterway"))
    assert water[key(little.shape.coords[-1])] == 3                   # flows into the Wide River
    assert bearing(little.shape.coords[0], little.shape.coords[-1]) == pytest.approx(180, abs=1)   # drawn downstream


def test_level_crossing_and_station(town):
    rail = ways(town, kind="railway", name="Heath Railway")[0]
    level = nodes(town, railway="level_crossing")[0]
    shared = {key(c) for c in rail.shape.coords} & {key(c) for o in ways(town, kind="highway", name="Long Road")
                                                   for c in o.shape.coords}
    assert shared == {key(level.shape.coords[0])}
    station = nodes(town, railway="station")[0]
    assert station.tags["name"] == "Heathfield"
    assert rail.shape.distance(station.shape) * 70_000 < 150
