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


# Awkward places (P5-T1d) ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def tidied(town):
    return nw.tidy(town, CFG)


@pytest.fixture(scope="module")
def real_tidied(real):
    return nw.tidy(real[0], CFG)


def _tidy(*ways, minis=()):
    return nw.tidy(_net(*ways), CFG, minis)


def junctions_of(net: nw.Network, kind_name: str) -> list[int]:
    return [j for j in range(1, net.junctions + 1) if kind(net, j) == kind_name]


def near(net: nw.Network, tool, x: float, y: float, within_m: float = 1) -> int:
    """The junction within within_m of a place in the made-up town."""
    lon, lat = tool.at(x, y)
    d = [distance_m(lat, lon, net.junction_y[j] / nw.SCALE, net.junction_x[j] / nw.SCALE)
         for j in range(net.junctions)]
    j = int(np.argmin(d))
    assert d[j] <= within_m, f"no junction near {x}, {y}"
    return j + 1


def test_a_staggered_crossroads_is_one_junction_at_the_middle(tidied, tool):
    net, report = tidied
    j = near(net, tool, 2607.5, 1000, 0.1)
    assert kind(net, j) == "merged"
    assert sorted(words(net, s) for s in net.links_at(j)) == ["Market Street", "Market Street", "North Lane",
                                                               "South Lane"]
    assert [round(leaving(net, s)) for s in net.links_at(j)] == [0, 90, 180, 270]   # the real roads' bearings
    (entry,) = [m for m in report["merged_junctions"] if "North Lane" in m["roads"]]
    assert entry["junctions"] == 2 and entry["links_dropped"] == [{"road": "Market Street", "metres": 15.0}]


def test_a_link_to_a_merged_junction_is_carried_on_to_it(tidied, town):
    net, _r = tidied
    (before,) = links_named(town, "North Lane")
    (after,) = links_named(net, "North Lane")
    assert net.link_length_dm[after - 1] - town.link_length_dm[before - 1] == pytest.approx(75, abs=1)   # 7.5 m
    off = net.offsets(net.shape_count)
    assert np.all(net.shape_x[off[:-1]] == net.junction_x[net.link_start - 1])
    assert np.all(net.shape_y[off[1:] - 1] == net.junction_y[net.link_end - 1])


def test_a_roundabout_is_one_junction_with_its_exits_in_the_order_the_traffic_goes(tidied, tool):
    net, report = tidied
    (j,) = junctions_of(net, "roundabout")
    assert j == near(net, tool, 1350, 350, 0.5)
    assert [words(net, s) for s in net.links_at(j)] == ["North Avenue", "East Avenue", "South Avenue", "West Avenue"]
    assert not np.any(net.link_flags & nw.ROUNDABOUT)
    (north,) = links_named(net, "North Avenue")
    assert net.link_length_dm[north - 1] / 10 == pytest.approx(230 + 20, abs=0.5)   # from the ring's middle
    (entry,) = report["roundabouts"]
    assert entry["traffic_goes"] == "clockwise" and entry["ring_links"] == 4
    assert entry["metres_across"] == pytest.approx(40, abs=1)


def test_the_two_carriageways_of_a_dual_carriageway_are_partners(tidied):
    net, report = tidied
    sides = [k for k in links_named(net, "Bypass") if net.link_flags[k - 1] & nw.ONE_WAY_FORWARDS]
    assert len(sides) == 4
    for k in sides:
        p = int(net.link_partner[k - 1])
        assert p in sides and net.link_partner[p - 1] == k
        east = 45 < net.link_leave[k - 1] / 10 < 135
        assert east != (45 < net.link_leave[p - 1] / 10 < 135)
    assert all(net.link_partner[k - 1] == 0 for k in range(1, net.links + 1) if k not in sides)
    assert [p["road"] for p in report["pairs"]] == ["Bypass", "Bypass"]


def test_a_road_across_a_dual_carriageway_meets_both_at_one_junction(tidied, tool):
    net, _r = tidied
    j = near(net, tool, 500, 350, 0.5)
    assert kind(net, j) == "merged"
    assert sorted(words(net, s) for s in net.links_at(j)) == ["Bypass"] * 4 + ["Cross Road"] * 2
    for x in (250, 850):   # where the single road splits into the pair: a junction of three, passed through later
        assert sorted(words(net, s) for s in net.links_at(near(net, tool, x, 350, 0.1))) == ["Bypass"] * 3


def test_other_places_are_as_they_were(tidied, town, tool):
    net, _r = tidied
    j = junction_at(net, tool, 350, 1000)
    assert kind(net, j) == "junction"
    assert [words(net, s) for s in net.links_at(j)] == ["Beech Road", "Cedar Road", "Ash Road"]
    (k,) = links_named(net, "Loop Road")
    assert net.link_start[k - 1] == net.link_end[k - 1]
    assert net.links == town.links - 4 - 2   # the ring, and the two short links


def test_a_dead_end_is_never_merged():
    net, report = _tidy(_way(1, [(-100, 0), (0, 0), (100, 0)], name="Main Road"),
                        _way(2, [(0, 0), (0, 10)], name="Short Close"))
    assert net.links == 3 and not report["merged_junctions"]
    assert len(junctions_of(net, "dead end")) == 3


def test_junctions_near_each_other_but_not_joined_are_not_merged():
    net, report = _tidy(_way(1, [(-100, 0), (0, 0), (100, 0)], name="A"), _way(2, [(0, 0), (0, -100)], name="B"),
                        _way(3, [(-100, 10), (5, 10), (100, 10)], name="C"), _way(4, [(5, 10), (5, 100)], name="D"))
    assert not report["merged_junctions"] and len(junctions_of(net, "junction")) == 2


def test_a_chain_of_short_links_stops_at_50_metres_across_and_is_listed():
    """Side roads every 15 metres along a main road: the merging stops before a junction would be over 50 m."""
    main = _way(1, [(-100, 0)] + [(x, 0) for x in range(0, 91, 15)] + [(190, 0)], name="Main Road")
    sides = [_way(10 + i, [(x, 0), (x, 100 if i % 2 else -100)], name=f"Side {i}")
             for i, x in enumerate(range(0, 91, 15))]
    net, report = _tidy(main, *sides)
    assert report["merges_stopped"]
    assert sum(m["junctions"] for m in report["merged_junctions"]) == 7
    assert all(m["junctions"] <= 4 for m in report["merged_junctions"])   # 3 links of 15 m: 45 m across
    assert all(s["metres_across"] > 50 for s in report["merges_stopped"])
    assert len(junctions_of(net, "merged")) == len(report["merged_junctions"]) == 2


def test_a_link_between_carriageways_up_to_40_metres_apart_merges_its_ends():
    net, report = _tidy(
        _way(1, [(0, 0), (200, 0), (400, 0)], name="Wide Way", oneway="yes"),
        _way(2, [(400, 30), (200, 30), (0, 30)], name="Wide Way", oneway="yes"),
        _way(3, [(200, -100), (200, 0), (200, 30), (200, 130)], name="Gap Road"))
    assert len(report["pairs"]) == 2
    (m,) = report["merged_junctions"]
    assert m["links_dropped"] == [{"road": "Gap Road", "metres": 30.0}]
    (j,) = junctions_of(net, "merged")
    assert len(net.links_at(j)) == 6


def test_two_one_way_streets_of_one_name_in_the_same_direction_are_not_partners():
    net, report = _tidy(_way(1, [(0, 0), (300, 0)], name="One Way", oneway="yes"),
                        _way(2, [(0, 20), (300, 20)], name="One Way", oneway="yes"))
    assert not report["pairs"] and not np.any(net.link_partner)


def test_a_one_way_street_beyond_the_end_of_another_is_not_its_partner():
    net, report = _tidy(_way(1, [(0, 0), (300, 0)], name="Long Way", oneway="yes"),
                        _way(2, [(330, 10), (310, 10)], name="Long Way", oneway="yes"))
    assert not report["pairs"]


def test_a_ring_over_120_metres_across_is_kept_and_listed():
    ring = [(100 * np.sin(np.radians(a)), 100 * np.cos(np.radians(a))) for a in range(0, 360, 30)]
    ring = ring + [ring[0]]
    net, report = _tidy(_way(1, ring, highway="primary", junction="roundabout"),
                        _way(2, [ring[0], (0, 300)], name="North Road"), _way(3, [ring[3], (300, 0)], name="East Road"),
                        _way(4, [ring[6], (0, -300)], name="South Road"))
    assert not report["roundabouts"] and len(report["large_rings_kept"]) == 1
    assert report["large_rings_kept"][0]["metres_across"] == pytest.approx(200, abs=2)
    assert np.count_nonzero(net.link_flags & nw.ROUNDABOUT) == 3


def test_a_roundabout_that_does_not_close_is_kept_and_listed():
    net, report = _tidy(_way(1, [(0, 20), (20, 0), (0, -20)], highway="primary", junction="roundabout"),
                        _way(2, [(0, 20), (0, 100)], name="North Road"), _way(3, [(20, 0), (100, 0)], name="East Road"),
                        _way(4, [(0, -20), (0, -100)], name="South Road"))
    assert not report["roundabouts"] and len(report["roundabouts_not_closed"]) == 1


def test_an_anticlockwise_roundabout_lists_its_exits_anticlockwise():
    ring = [(20 * np.sin(np.radians(-a)), 20 * np.cos(np.radians(-a))) for a in range(0, 360, 30)]
    ring = ring + [ring[0]]
    net, report = _tidy(_way(1, ring, highway="primary", junction="roundabout"),
                        _way(2, [ring[0], (0, 300)], name="North Road"), _way(3, [ring[3], (-300, 0)], name="West Road"),
                        _way(4, [ring[6], (0, -300)], name="South Road"), _way(5, [ring[9], (300, 0)], name="East Road"))
    (j,) = junctions_of(net, "roundabout")
    assert [words(net, s) for s in net.links_at(j)] == ["North Road", "West Road", "South Road", "East Road"]
    assert report["roundabouts"][0]["traffic_goes"] == "anticlockwise"


@pytest.mark.parametrize("keeps_left, order", [(True, ["N", "E", "S", "W"]), (False, ["N", "W", "S", "E"])])
def test_a_mini_roundabout_goes_round_the_way_the_traffic_keeps(keeps_left, order):
    ways = [_way(1, [(0, 0), (0, 100)], name="N"), _way(2, [(0, 0), (100, 0)], name="E"),
            _way(3, [(0, 0), (0, -100)], name="S"), _way(4, [(0, 0), (-100, 0)], name="W")]
    centre = (round(-1.3 * nw.SCALE), round(51.0 * nw.SCALE), keeps_left)
    net, report = _tidy(*ways, minis=[centre])
    (j,) = junctions_of(net, "mini roundabout")
    assert [words(net, s) for s in net.links_at(j)] == order
    assert report["mini_roundabouts"][0]["traffic_goes"] == ("clockwise" if keeps_left else "anticlockwise")


def test_after_tidying_every_junction_is_of_its_kind_by_the_links_at_it(real_tidied):
    net, report = real_tidied
    count, kinds = net.junction_count, net.junction_kind
    assert np.all(count[kinds == nw.DEAD_END] == 1)
    assert np.all(count[kinds == nw.NAME_CHANGE] == 2)
    assert np.all(count[kinds == nw.JUNCTION] >= 3)
    assert np.all(count[kinds == nw.MERGED] >= 2)
    assert np.all(count[kinds == nw.ROUNDABOUT_J] >= 1)
    assert count.sum() == 2 * net.links
    assert np.count_nonzero(kinds == nw.ROUNDABOUT_J) == len(report["roundabouts"]) >= 3
    assert np.count_nonzero(kinds == nw.MERGED) == len(report["merged_junctions"]) > 100


def test_after_tidying_every_links_shape_ends_at_its_junctions_and_partners_are_one_way(real_tidied):
    net, _r = real_tidied
    off = net.offsets(net.shape_count)
    assert np.all(net.shape_x[off[:-1]] == net.junction_x[net.link_start - 1])
    assert np.all(net.shape_y[off[:-1]] == net.junction_y[net.link_start - 1])
    assert np.all(net.shape_x[off[1:] - 1] == net.junction_x[net.link_end - 1])
    assert np.all(net.shape_y[off[1:] - 1] == net.junction_y[net.link_end - 1])
    paired = np.flatnonzero(net.link_partner)
    assert len(paired)
    assert np.all(net.link_flags[paired] & (nw.ONE_WAY_FORWARDS | nw.ONE_WAY_BACKWARDS))
    assert np.all(net.link_partner[paired] <= net.links)


def test_tidied_twice_the_files_are_the_same(real, real_tidied, tmp_path):
    nw.save_network(tmp_path, "roads", real_tidied[0])
    again, _r = nw.tidy(real[0], CFG)
    (tmp_path / "again").mkdir()
    nw.save_network(tmp_path / "again", "roads", again)
    for name in ("network-roads.json", "network-roads.bin"):
        assert (tmp_path / name).read_bytes() == (tmp_path / "again" / name).read_bytes()


def test_the_stage_lists_every_merge_pair_and_roundabout(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))["roads"]
    for key in ("roundabouts", "roundabouts_not_closed", "large_rings_kept", "pairs", "merged_junctions",
                "merges_stopped", "mini_roundabouts"):
        assert report["counts"][key] == len(report[key])
    assert report["roundabouts"] and report["merged_junctions"] and report["pairs"]
    net = nw.load_network(folder, "roads")
    assert np.count_nonzero(net.junction_kind == nw.MERGED) == len(report["merged_junctions"])
