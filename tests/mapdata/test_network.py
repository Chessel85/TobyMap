"""The network stage: roads and paths as junctions and links, from the points ways share (P5-T1c, design
docs/plan/p5-t1-design.md sections 2.1, 3 and 4; NAV-5, NAV-6, DMT-1). The made-up network town (P5-T1b) has every
case at a known place; made-up ways test the joining rules; the real samples test the stage on real data, and the
regional test pack runs it as a stage."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import shapely

from mapcore.geo.geodesy import distance_m
from mapdata.stages import network as nw
from mapdata.stages import osm_source
from mapdata.stages.osm_source import RawSamples

REPO = Path(__file__).resolve().parents[2]
SAMPLES = REPO / "tests" / "samples"
CFG = nw.load_settings()
ROADS = CFG["roads"]
# Winchester's High Street, as in test_streets.
HIGH_STREET = [8186389, 38325309, 145127583, 199232139, 1165278378, 1165278379]


def _network(records, geoms, way_feature=None) -> nw.Network:
    ways = [(r, g) for r, g in zip(records, geoms) if r["net"] == "roads"]
    return nw.build_network(nw.ways_from([r for r, _g in ways], [g for _r, g in ways]), ROADS, CFG, way_feature)


def _read(path: Path):
    got = list(nw.read(RawSamples(path), CFG))
    return [r for r, _g in got], [g for _r, g in got]


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("make_network_samples", REPO / "tools" / "make_network_samples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def town():
    return _network(*_read(SAMPLES / "network"))


@pytest.fixture(scope="module")
def real():
    records, geoms = _read(SAMPLES / "osm-raw")
    return _network(records, geoms), records, geoms


def junction_at(net: nw.Network, tool, x: float, y: float) -> int:
    lon, lat = tool.at(x, y)
    hit = np.flatnonzero((net.junction_x == round(lon * nw.SCALE)) & (net.junction_y == round(lat * nw.SCALE)))
    assert len(hit) == 1, f"no junction at {x}, {y}"
    return int(hit[0]) + 1


def words(net: nw.Network, link: int) -> str:
    return nw._link_words(net, abs(link))


def kind(net: nw.Network, junction: int) -> str:
    return nw.JUNCTION_KINDS[net.junction_kind[junction - 1]]


def leaving(net: nw.Network, signed: int) -> float:
    """The bearing a link leaves a junction by, from its sign there."""
    k = abs(signed) - 1
    return net.link_leave[k] / 10 if signed > 0 else (net.link_arrive[k] / 10 + 180) % 360


def links_named(net: nw.Network, name: str) -> list[int]:
    return [k + 1 for k in range(net.links) if words(net, k + 1) == name]


# The tags -------------------------------------------------------------------------------------------------------

def test_the_queries_are_ones_the_samples_understand():
    assert osm_source.parse_query(nw.roads_query(ROADS))
    assert osm_source.parse_query(CFG["points_query"])


@pytest.mark.parametrize("tags, found", [
    ({"highway": "primary_link"}, ("primary", "road")),
    ({"highway": "motorway"}, ("motorway", "road")),
    ({"highway": "residential"}, ("residential", "road")),
    ({"highway": "service"}, ("service", "service")),
    ({"highway": "busway"}, ("busway", "service")),
    ({"highway": "pedestrian"}, ("pedestrian", "path")),
    ({"highway": "footway"}, ("footway", "path")),
    ({"highway": "track"}, ("track", "path")),
    ({"highway": "service", "service": "driveway"}, None),
    ({"highway": "footway", "footway": "sidewalk"}, None),
    ({"highway": "platform"}, None),
])
def test_each_highway_value_has_its_kind_and_class(tags, found):
    assert nw.classify(tags, ROADS) == found


def test_one_way_from_the_tags_the_roundabout_and_the_motorway():
    assert nw.one_way({"oneway": "yes"}, "residential", ROADS) == 1
    assert nw.one_way({"oneway": "-1"}, "residential", ROADS) == -1
    assert nw.one_way({"junction": "roundabout"}, "tertiary", ROADS) == 1
    assert nw.one_way({}, "motorway", ROADS) == 1
    assert nw.one_way({"oneway": "no"}, "motorway", ROADS) == 0
    assert nw.one_way({}, "residential", ROADS) == 0


def test_the_name_is_english_where_given():
    assert nw.name_of({"name": "Rue Haute", "name:en": "High Street"}) == "High Street"
    assert nw.name_of({"name": "Rue Haute"}) == "Rue Haute"


# The made-up town -----------------------------------------------------------------------------------------------

def test_a_three_road_junction_nav_5(town, tool):
    j = junction_at(town, tool, 350, 1000)
    assert kind(town, j) == "junction"
    at = town.links_at(j)
    assert sorted(words(town, s) for s in at) == ["Ash Road", "Beech Road", "Cedar Road"]
    for s in at:   # each with a dead end at its other end
        k = abs(s) - 1
        other = town.link_end[k] if s > 0 else town.link_start[k]
        assert kind(town, int(other)) == "dead end"


def test_a_junctions_links_are_in_clockwise_order(town, tool):
    at = town.links_at(junction_at(town, tool, 350, 1000))
    assert [words(town, s) for s in at] == ["Beech Road", "Cedar Road", "Ash Road"]   # north-east, south-east, west
    bearings = [leaving(town, s) for s in at]
    assert bearings == sorted(bearings)
    assert bearings == pytest.approx([45, 135, 270], abs=0.5)


def test_a_road_that_bends_arrives_facing_its_last_15_metres(town, tool):
    (k,) = links_named(town, "Bend Lane")
    assert town.link_leave[k - 1] / 10 == pytest.approx(90, abs=0.5)    # sets off east
    assert town.link_arrive[k - 1] / 10 == pytest.approx(0, abs=0.5)    # arrives facing north
    assert town.link_end[k - 1] == junction_at(town, tool, 1050, 1200)
    assert kind(town, junction_at(town, tool, 1050, 1200)) == "junction"


def test_a_bend_is_not_a_junction(town, tool):
    lon, lat = tool.at(1030, 905)
    assert not np.any((town.junction_x == round(lon * nw.SCALE)) & (town.junction_y == round(lat * nw.SCALE)))


def test_a_road_that_turns_at_a_junction_keeps_its_name_on_two_links(town, tool):
    at = town.links_at(junction_at(town, tool, 1750, 1000))
    assert sorted(words(town, s) for s in at) == ["Straight Road", "Turn Street", "Turn Street"]
    turn = [s for s in at if words(town, s) == "Turn Street"]
    assert sorted(leaving(town, s) for s in turn) == pytest.approx([143.1, 180], abs=0.5)


def test_a_road_across_a_bridge_split_by_openstreetmap_is_one_link(town, tool):
    first = [k for k in links_named(town, "Long Road") if town.link_start[k - 1] == junction_at(town, tool, 150, 2150)]
    assert len(first) == 1
    k = first[0]
    assert town.link_end[k - 1] == junction_at(town, tool, 1700, 2150)   # through the bridge to the footpath
    assert town.ways_of(k) == [9100000001, 9100000002, 9100000003]
    assert town.link_length_dm[k - 1] / 10 == pytest.approx(1550, abs=5)


def test_a_level_crossing_and_a_zebra_are_not_junctions_of_the_roads(town, tool):
    """The railway is not a road, so where Long Road shares a point with it the road goes on (design 5.4: stop
    points are never junctions)."""
    for x in (900, 2200):
        lon, lat = tool.at(x, 2150)
        assert not np.any((town.junction_x == round(lon * nw.SCALE)) & (town.junction_y == round(lat * nw.SCALE)))


def test_a_footpath_joining_a_road_is_said_by_its_kind(town, tool):
    at = town.links_at(junction_at(town, tool, 1700, 2150))
    assert sorted(words(town, s) for s in at) == ["Long Road", "Long Road", "footway"]
    (k,) = [abs(s) for s in at if words(town, s) == "footway"]
    assert nw.CLASSES[town.link_class[k - 1]] == "path"


def test_long_road_crosses_into_the_second_sample_and_ends_at_a_t_junction(town, tool):
    j = junction_at(town, tool, 3600, 2150)
    assert sorted(words(town, s) for s in town.links_at(j)) == ["Far Lane", "Far Lane", "Long Road"]


def test_a_one_way_street(town):
    (k,) = links_named(town, "Narrow Street")
    assert town.link_flags[k - 1] & nw.ONE_WAY_FORWARDS
    assert all(not town.link_flags[k - 1] for k in links_named(town, "Church Road"))


def test_a_dead_end(town, tool):
    (k,) = links_named(town, "Quiet Close")
    assert kind(town, int(town.link_end[k - 1])) == "dead end"
    assert town.link_end[k - 1] == junction_at(town, tool, 1850, 150)


def test_a_loop_is_a_link_whose_ends_are_one_junction(town, tool):
    (k,) = links_named(town, "Loop Road")
    j = junction_at(town, tool, 2700, 300)
    assert town.link_start[k - 1] == town.link_end[k - 1] == j
    assert sorted(town.links_at(j)) == sorted([k, -k, *[s for s in town.links_at(j) if abs(s) != k]])
    assert len(town.links_at(j)) == 3
    assert town.link_length_dm[k - 1] / 10 == pytest.approx(624.9, abs=1)   # 16 sides round a circle of 100 m


def test_a_roundabouts_ring_is_cut_at_its_exits_and_one_way(town, tool):
    ring = [k for k in range(1, town.links + 1) if town.link_flags[k - 1] & nw.ROUNDABOUT]
    assert len(ring) == 4
    assert all(town.link_flags[k - 1] & nw.ONE_WAY_FORWARDS for k in ring)
    for x, y in ((1350, 370), (1370, 350), (1350, 330), (1330, 350)):
        assert kind(town, junction_at(town, tool, x, y)) == "junction"


def test_a_dual_carriageways_two_sides_are_one_way_in_opposite_directions(town):
    sides = [k for k in links_named(town, "Bypass") if town.link_flags[k - 1] & nw.ONE_WAY_FORWARDS]
    assert len(sides) == 4   # each carriageway cut where Cross Road crosses it
    east = [k for k in sides if 45 < town.link_leave[k - 1] / 10 < 135]
    west = [k for k in sides if 225 < town.link_leave[k - 1] / 10 < 315]
    assert len(east) == 2 and len(west) == 2


def test_a_staggered_crossroads_is_two_junctions_15_metres_apart(town, tool):
    """Merging them into one is P5-T1d's."""
    a, b = junction_at(town, tool, 2600, 1000), junction_at(town, tool, 2615, 1000)
    (k,) = [abs(s) for s in town.links_at(a) if abs(s) in [abs(t) for t in town.links_at(b)]]
    assert town.link_length_dm[k - 1] / 10 == pytest.approx(15, abs=0.2)


def test_a_links_length_is_on_the_ellipsoid(town):
    (k,) = links_named(town, "Ash Road")
    (x1, y1), (x2, y2) = town.shape(k)
    assert town.link_length_dm[k - 1] / 10 == pytest.approx(distance_m(y1, x1, y2, x2), abs=0.06)


# Joining and name change points, with made-up ways --------------------------------------------------------------

M = 1 / 111_320


def _way(n, pts, **tags):
    tags.setdefault("highway", "residential")
    k, c = nw.classify(tags, ROADS)
    return {"id": f"osm:w{n}", "net": "roads", "kind": k, "class": c, **tags}, \
        shapely.LineString([(-1.3 + x * M / 0.63, 51.0 + y * M) for x, y in pts])


def _net(*ways):
    return _network([r for r, _g in ways], [g for _r, g in ways])


def test_ways_of_one_name_end_to_end_are_one_link_even_drawn_against_each_other():
    net = _net(_way(1, [(0, 0), (100, 0)], name="Hill Lane"), _way(2, [(200, 0), (100, 0)], name="Hill Lane"))
    assert net.links == 1 and net.junctions == 2
    assert net.ways_of(1) == [1, 2]
    assert net.link_length_dm[0] / 10 == pytest.approx(200, abs=0.5)


def test_where_only_the_name_changes_is_a_name_change_point():
    net = _net(_way(1, [(0, 0), (100, 0)], name="Hill Lane"), _way(2, [(100, 0), (200, 0)], name="Mill Lane"))
    assert net.links == 2
    middle = [j for j in range(1, net.junctions + 1) if kind(net, j) == "name change point"]
    assert len(middle) == 1 and len(net.links_at(middle[0])) == 2


def test_one_way_pieces_join_only_where_their_directions_agree():
    same = _net(_way(1, [(0, 0), (100, 0)], name="A", oneway="yes"), _way(2, [(100, 0), (200, 0)], name="A",
                                                                          oneway="yes"))
    assert same.links == 1 and same.link_flags[0] & nw.ONE_WAY_FORWARDS
    reversed_ = _net(_way(1, [(0, 0), (100, 0)], name="A", oneway="yes"), _way(2, [(200, 0), (100, 0)], name="A",
                                                                               oneway="-1"))
    assert reversed_.links == 1
    against = _net(_way(1, [(0, 0), (100, 0)], name="A", oneway="yes"), _way(2, [(200, 0), (100, 0)], name="A",
                                                                             oneway="yes"))
    assert against.links == 2
    assert [kind(against, j) for j in range(1, 4)].count("name change point") == 1


def test_a_link_drawn_backwards_is_one_way_backwards_where_its_lowest_way_runs_forwards():
    net = _net(_way(1, [(0, 0), (100, 0)], name="A", oneway="-1"))
    assert net.link_flags[0] & nw.ONE_WAY_BACKWARDS


def test_a_ring_with_no_junction_starts_at_its_most_northerly_point():
    pts = [(0, 0), (100, 0), (100, 100), (50, 150), (0, 100), (0, 0)]
    net = _net(_way(1, pts[:3], name="Ring Road"), _way(2, pts[2:], name="Ring Road"))
    assert net.links == 1 and net.rings == 1 and net.junctions == 1
    assert kind(net, 1) == "name change point"
    assert net.link_start[0] == net.link_end[0] == 1
    north = net.shape(1)[0]
    assert north[1] == pytest.approx(51.0 + 150 * M, abs=1e-7)


def test_a_way_that_crosses_another_at_a_shared_point_makes_a_four_way_junction():
    net = _net(_way(1, [(-100, 0), (0, 0), (100, 0)], name="A"), _way(2, [(0, -100), (0, 0), (0, 100)], name="B"))
    assert net.links == 4
    (j,) = [j for j in range(1, net.junctions + 1) if kind(net, j) == "junction"]
    assert [round(leaving(net, s)) for s in net.links_at(j)] == [0, 90, 180, 270]


def test_crossing_without_a_shared_point_is_no_junction():
    """A bridge: the lines cross but share no point (design 3.1)."""
    net = _net(_way(1, [(-100, 0), (100, 0)], name="A"), _way(2, [(0, -100), (0, 100)], name="B"))
    assert net.links == 2 and all(kind(net, j) == "dead end" for j in range(1, 5))


def test_repeated_points_and_a_way_of_one_point_are_ignored():
    net = _net(_way(1, [(0, 0), (0, 0), (100, 0), (100, 0)], name="A"), _way(2, [(300, 0), (300, 0)], name="B"))
    assert net.links == 1 and net.link_length_dm[0] / 10 == pytest.approx(100, abs=0.5)


def test_the_feature_comes_from_the_ways():
    net = _network(*zip(_way(1, [(0, 0), (100, 0)], name="A"), _way(2, [(100, 0), (200, 0)], name="A")),
                   way_feature={2: "osm:w2"})
    assert net.feature_ids == ["osm:w2"] and net.link_feature[0] == 0


def test_a_link_with_no_ways_known_takes_the_nearest_feature_of_its_name_or_number():
    net = _net(_way(1, [(0, 0), (500, 0)], highway="trunk", ref="A34"))
    near = [{"id": "osm:w9", "layer": "roads", "name": "A34", "ref": "A34"},
            {"id": "osm:w8", "layer": "roads", "name": "A33", "ref": "A33"}]
    lines = [shapely.LineString([(-1.3, 51.0 + 2 * M), (-1.3 + 500 * M / 0.63, 51.0 + 2 * M)]),
             shapely.LineString([(-1.3, 51.0 + 1 * M), (-1.3 + 500 * M / 0.63, 51.0 + 1 * M)])]
    assert nw.features_by_nearness(net, near, lines, 5) == 1
    assert net.feature_ids[net.link_feature[0]] == "osm:w9"


def test_a_dead_end_just_short_of_another_road_is_listed():
    net = _net(_way(1, [(-100, 0), (100, 0)], name="Main Road"), _way(2, [(0, 2), (0, 100)], name="Short Road"))
    near = nw.dead_ends_near_a_link(net, 3)
    assert [(n["name"], n["near"]) for n in near] == [("Short Road", "Main Road")]
    assert near[0]["metres"] == pytest.approx(2, abs=0.1)


# The real samples -----------------------------------------------------------------------------------------------

def test_every_junction_is_of_its_kind_by_the_links_at_it(real):
    net, _r, _g = real
    count = net.junction_count
    kinds = net.junction_kind
    assert np.all(count[kinds == nw.DEAD_END] == 1)
    assert np.all(count[kinds == nw.NAME_CHANGE] == 2)
    assert np.all(count[kinds == nw.JUNCTION] >= 3)
    assert count.sum() == 2 * net.links


def test_every_links_shape_ends_at_its_junctions(real):
    net, _r, _g = real
    off = net.offsets(net.shape_count)
    assert np.all(net.shape_x[off[:-1]] == net.junction_x[net.link_start - 1])
    assert np.all(net.shape_y[off[:-1]] == net.junction_y[net.link_start - 1])
    assert np.all(net.shape_x[off[1:] - 1] == net.junction_x[net.link_end - 1])
    assert np.all(net.shape_y[off[1:] - 1] == net.junction_y[net.link_end - 1])


def test_every_way_is_in_one_link_or_more_and_none_is_lost(real):
    net, records, _g = real
    read = {int(r["id"].rpartition("w")[2]) for r in records if r["net"] == "roads"}
    assert set(net.way_ids.tolist()) == read


def test_the_links_measure_the_ways_read(real):
    net, records, geoms = real
    ways = nw.ways_from([r for r in records if r["net"] == "roads"],
                        [g for r, g in zip(records, geoms) if r["net"] == "roads"])
    total = 0.0
    for a, b in zip(ways.offsets[:-1].tolist(), ways.offsets[1:].tolist()):
        dx, dy = nw._step_metres(ways.x[a:b], ways.y[a:b])
        total += float(np.hypot(dx, dy).sum())
    assert net.link_length_dm.sum() / 10 == pytest.approx(total, rel=1e-5)


def test_high_streets_links_are_its_ways(real):
    net, _r, _g = real
    mine = [k for k in range(1, net.links + 1) if set(net.ways_of(k)) & set(HIGH_STREET)]
    assert mine and all(words(net, k) == "High Street" for k in mine)


def test_built_twice_the_files_are_the_same(real, tmp_path):
    net, records, geoms = real
    nw.save_network(tmp_path, "roads", net)
    again = _network(records, geoms)
    (tmp_path / "again").mkdir()
    nw.save_network(tmp_path / "again", "roads", again)
    for name in ("network-roads.json", "network-roads.bin"):
        assert (tmp_path / name).read_bytes() == (tmp_path / "again" / name).read_bytes()
    back = nw.load_network(tmp_path, "roads")
    for key in nw.COLUMNS:
        assert np.array_equal(getattr(back, key), getattr(net, key)), key
    assert back.names == net.names and back.feature_ids == net.feature_ids


# The stage in the regional test pack ----------------------------------------------------------------------------

def _stage_folder(test_region_pack, kind_name):
    work = Path(test_region_pack).parents[2] / "working" / "test-region"
    return next(f for f in sorted(work.iterdir()) if f.name.split("-", 1)[1].startswith(f"{kind_name}-"))


def test_the_stage_writes_the_network_with_each_links_feature(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    net = nw.load_network(folder, "roads")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))["roads"]
    assert report["counts"]["links"] == net.links > 1000
    assert report["counts"]["links_with_a_feature"] > 0.9 * net.links
    points = json.loads((folder / nw.POINTS).read_text(encoding="utf-8"))["points"]
    assert any(p.get("highway") == "bus_stop" for p in points)
    high = [k for k in range(1, net.links + 1) if set(net.ways_of(k)) & set(HIGH_STREET)]
    fids = {net.feature_ids[net.link_feature[k - 1]] for k in high}
    assert len(fids) == 1
    streets = _stage_folder(test_region_pack, "osm-streets")
    ways = json.loads((streets / "ways.json").read_text(encoding="utf-8"))["ways"]
    records = json.loads((folder / "features.json").read_text(encoding="utf-8"))["records"]
    (fid,) = fids
    mine = next(r for r in records if r["id"] == fid)
    assert mine["name"] == "High Street"
    assert set(HIGH_STREET) <= set(ways.get(fid) or ways[next(a for a in mine.get("aliases", []) if a in ways)])
