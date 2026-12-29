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


def test_a_mini_roundabout_keeps_left_in_a_country_whose_code_only_the_osm_areas_stage_has(tmp_path):
    """P5-T13a: the join stage does not carry a country's ISO code on, so the countries layer the network stage reads
    has none, and every mini roundabout was taken to keep right, Southampton's too. The code comes from the
    osm-areas stage's records, by the country's identifier."""
    from mapdata.pipeline import features

    land = shapely.box(-6.0, 50.0, 2.0, 56.0)
    previous, areas = tmp_path / "previous", tmp_path / "areas"
    previous.mkdir()
    areas.mkdir()
    features.save(previous, [{"id": "osm:r62149", "layer": "countries", "name": "United Kingdom"}], [land])
    features.save(areas, [{"id": "osm:r62149", "iso": "GB", "kind": "country", "level": 2,
                           "name": "United Kingdom"}], [land])
    point = [({"highway": "mini_roundabout"}, shapely.Point(-1.3672, 50.9106))]
    cfg = {"keep_left": ["GB"]}
    (before,) = nw.mini_roundabouts(point, previous, cfg)
    assert before[2] is False   # without the osm-areas stage's records, the code is not known
    (after,) = nw.mini_roundabouts(point, previous, cfg, areas)
    assert after[2] is True
    assert after[:2] == (round(-1.3672 * nw.SCALE), round(50.9106 * nw.SCALE))


def test_a_mini_roundabout_keeps_left_in_a_territory_with_no_country_code(tmp_path):
    """P6-T80: Hong Kong, Norfolk Island and others are cut out of their country by the build, so no stage has a
    code for them, and their mini roundabouts were taken to keep right. They are listed by identifier."""
    from mapdata.pipeline import features

    features.save(tmp_path, [{"id": "part:osm:r20044132", "layer": "countries", "name": "Hong Kong"},
                             {"id": "part:osm:r306001", "layer": "countries", "name": "Guam"}],
                  [shapely.box(113.0, 22.0, 115.0, 23.0), shapely.box(144.0, 13.0, 145.0, 14.0)])
    points = [({"highway": "mini_roundabout"}, shapely.Point(114.1, 22.4)),
              ({"highway": "mini_roundabout"}, shapely.Point(144.8, 13.4))]
    hong_kong, guam = nw.mini_roundabouts(points, tmp_path, CFG)
    assert hong_kong[2] is True and guam[2] is False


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


# Stop points (P5-T1e) -------------------------------------------------------------------------------------------

def _town_parts():
    got = list(nw.read(RawSamples(SAMPLES / "network"), CFG))
    ways_r = [(r, g) for r, g in got if r["net"] == "roads"]
    points = [(r, g) for r, g in got if r["net"] == "points"]
    return ways_r, points


def _stopped(ways_r, points, network_type="roads", way_feature=None, **kw):
    ways = nw.ways_from([r for r, _g in ways_r], [g for _r, g in ways_r])
    net, _ = nw.tidy(nw.build_network(ways, ROADS, CFG, way_feature), CFG)
    return nw.stop_points(net, network_type, ways, points, CFG, **kw)


@pytest.fixture(scope="module")
def town_stops():
    return _stopped(*_town_parts())


def stops_of(net: nw.Network, category: str) -> list[int]:
    return [i for i in range(net.stops) if nw.STOP_CATEGORIES[net.stop_category[i]] == category]


def _along(net: nw.Network, i: int) -> float:
    return net.stop_along_dm[i] / 10


@pytest.mark.parametrize("tags, found", [
    ({"highway": "bus_stop"}, "bus stop"),
    ({"highway": "crossing", "crossing": "zebra"}, "pedestrian crossing"),
    ({"highway": "crossing", "crossing": "no"}, None),
    ({"railway": "level_crossing"}, "level crossing"),
    ({"railway": "crossing", "highway": "crossing"}, "level crossing"),
    ({"railway": "station"}, "station"),
    ({"railway": "halt"}, "station"),
    ({"public_transport": "station"}, "station"),
    ({"highway": "turning_circle"}, None),
    ({"highway": "mini_roundabout"}, None),
])
def test_each_tagged_point_has_its_category(tags, found):
    c = nw.point_category(tags)
    assert (None if c is None else nw.STOP_CATEGORIES[c]) == found


@pytest.mark.parametrize("tags, found", [
    ({"bridge": "yes"}, "bridge"), ({"bridge": "viaduct"}, "bridge"), ({"bridge": "no"}, None),
    ({"tunnel": "yes"}, "tunnel"), ({"tunnel": "building_passage"}, None), ({}, None),
])
def test_a_bridge_or_tunnel_from_its_ways_tags(tags, found):
    c = nw.section_category(tags, CFG["stops"])
    assert (None if c is None else nw.STOP_CATEGORIES[c]) == found


def test_a_bus_stop_beside_the_road_is_on_it_at_its_distance_along(town_stops, tool):
    net, report = town_stops
    (i,) = stops_of(net, "bus stop")
    k = int(net.stop_link[i])
    assert words(net, k) == "Long Road"
    # Long Road's first link runs east from its dead end at x 150; the stop is beside it at x 600.
    assert kind(net, int(net.link_start[k - 1])) == "dead end"
    assert _along(net, i) == pytest.approx(450, rel=0.005)
    assert nw.stop_words_of(net, i) == "Heath Corner"
    assert report["placed"]["bus stop"] == 1


def test_a_zebra_crossing_is_on_its_road_with_its_kind(town_stops):
    net, _report = town_stops
    (i,) = stops_of(net, "pedestrian crossing")
    assert words(net, int(net.stop_link[i])) == "Long Road"
    assert _along(net, i) == pytest.approx(750, rel=0.005)
    assert nw.stop_words_of(net, i) == "zebra"


def test_a_bridge_is_at_its_middle_with_its_length(town_stops):
    net, _report = town_stops
    (i,) = stops_of(net, "bridge")
    assert words(net, int(net.stop_link[i])) == "Long Road"
    assert _along(net, i) == pytest.approx(1150, rel=0.005)
    assert net.stop_length_dm[i] / 10 == pytest.approx(20, rel=0.01)
    assert nw.stop_words_of(net, i) == ""   # nothing says what it goes over without the line-crossings stage


def test_a_level_crossing_is_on_the_road_link_beyond_the_footpath(town_stops):
    net, _report = town_stops
    (i,) = stops_of(net, "level crossing")
    k = int(net.stop_link[i])
    assert words(net, k) == "Long Road"
    assert _along(net, i) == pytest.approx(500, rel=0.005)


def test_stop_points_change_no_junction_and_stations_are_left_to_the_railways(town, town_stops):
    net, report = town_stops
    plain, _ = nw.tidy(town, CFG)
    assert net.junctions == plain.junctions and np.array_equal(net.junction_links, plain.junction_links)
    assert report["for_other_networks"] == 1 and not stops_of(net, "station")
    assert report["not_placed"] == {}


def test_a_bridge_and_a_level_crossing_are_named_by_what_crosses_them(tool):
    ways_r, points = _town_parts()
    long_ways = {int(str(r["id"]).rpartition("w")[2]) for r, _g in ways_r if r.get("name") == "Long Road"}
    crossings = [
        {"a": "osm:w-long", "b": "osm:w-little", "at": tool.at(1300, 2150), "kind": "bridge", "relation": "crosses",
         "by": "osm:w-long"},
        # A bridge of the river would not name the road's bridge: the road is not on it.
        {"a": "osm:w-long", "b": "osm:w-other", "at": tool.at(1302, 2150), "kind": "bridge", "relation": "crosses",
         "by": "osm:w-other"},
        {"a": "osm:w-rail", "b": "osm:w-long", "at": tool.at(2200, 2150), "kind": "level crossing",
         "relation": "crosses", "by": None},
    ]
    names = {"osm:w-little": "Little River", "osm:w-rail": "Heath Railway", "osm:w-other": "Other"}
    net, report = _stopped(ways_r, points, way_feature={w: "osm:w-long" for w in long_ways}, crossings=crossings,
                           feature_names=names)
    (b,) = stops_of(net, "bridge")
    (lc,) = stops_of(net, "level crossing")
    assert nw.stop_words_of(net, b) == "Little River"
    assert nw.stop_words_of(net, lc) == "Heath Railway"
    assert report["named_by_a_crossing"] == 2


def test_a_bus_stop_is_its_point_of_interest_with_its_name(tool):
    ways_r, points = _town_parts()
    stop = next(r["id"] for r, _g in points if r.get("highway") == "bus_stop")
    net, _report = _stopped(ways_r, points, feature_of={"osm:n-alias": "osm:n-stop", stop: "osm:n-stop"},
                            feature_names={"osm:n-stop": "Heath Corner (Stop A)"})
    (i,) = stops_of(net, "bus stop")
    assert net.feature_ids[net.stop_feature[i]] == "osm:n-stop"
    assert nw.stop_words_of(net, i) == "Heath Corner (Stop A)"


def _point(n, x, y, **tags):
    return {"id": f"osm:n{n}", "net": "points", **tags}, shapely.Point(-1.3 + x * M / 0.63, 51.0 + y * M)


def test_a_bus_stop_with_no_road_within_25_metres_is_listed():
    ways = [_way(1, [(0, 0), (200, 0)], name="Hill Lane")]
    points = [_point(1, 100, 40, highway="bus_stop", name="Far Stop"), _point(2, 50, 20, highway="bus_stop")]
    net, report = _stopped(ways, points)
    assert [nw.STOP_CATEGORIES[c] for c in net.stop_category] == ["bus stop"]
    assert _along(net, 0) == pytest.approx(50, abs=0.5)
    assert report["not_placed"] == {"bus stops with no link within 25 metres": 1}
    assert [p["name"] for p in report["not_placed_near"]] == ["Far Stop"]


def test_a_bus_stop_goes_on_a_road_not_a_nearer_footpath():
    ways = [_way(1, [(0, 0), (200, 0)], name="Hill Lane"),
            _way(2, [(0, 20), (200, 20)], highway="footway")]
    net, _report = _stopped(ways, [_point(1, 100, 15, highway="bus_stop")])
    assert words(net, int(net.stop_link[0])) == "Hill Lane"


def test_a_crossing_at_a_junction_or_on_a_footpath_only_is_not_a_stop_point():
    ways = [_way(1, [(0, 0), (100, 0), (150, 0), (200, 0)], name="Hill Lane"),
            _way(2, [(100, -100), (100, 0), (100, 100)], name="Cross Street"),
            _way(3, [(300, 0), (300, 100), (300, 200)], highway="footway")]
    points = [_point(1, 100, 0, highway="crossing", crossing="traffic_signals"),
              _point(2, 300, 100, highway="crossing", crossing="uncontrolled"),
              _point(3, 150, 0, highway="crossing", crossing="uncontrolled", crossing_ref="zebra")]
    net, report = _stopped(ways, points)
    assert net.stops == 1 and nw.stop_words_of(net, 0) == "zebra"
    assert words(net, int(net.stop_link[0])) == "Hill Lane"
    assert report["not_placed"] == {"pedestrian crossings at a junction": 1,
                                    "pedestrian crossings on no road or service link": 1}


def test_a_bridge_drawn_as_two_ways_is_one_bridge_and_two_bridges_are_two():
    ways = [_way(1, [(0, 0), (100, 0)], name="Hill Lane"),
            _way(2, [(100, 0), (115, 0)], name="Hill Lane", bridge="yes"),
            _way(3, [(115, 0), (130, 0)], name="Hill Lane", bridge="yes"),
            _way(4, [(130, 0), (300, 0)], name="Hill Lane"),
            _way(5, [(300, 0), (310, 0)], name="Hill Lane", tunnel="yes"),
            _way(6, [(310, 0), (400, 0)], name="Hill Lane")]
    net, _report = _stopped(ways, [])
    assert net.links == 1
    got = [(nw.STOP_CATEGORIES[c], round(a / 10), round(n / 10))
           for c, a, n in zip(net.stop_category, net.stop_along_dm, net.stop_length_dm)]
    assert got == [("bridge", 115, 30), ("tunnel", 305, 10)]


def test_the_distance_along_is_from_the_links_start_whichever_way_its_ways_are_drawn():
    ways = [_way(2, [(200, 0), (50, 0), (0, 0)], name="Hill Lane"), _way(1, [(200, 0), (260, 0)], name="Hill Lane")]
    net, _report = _stopped(ways, [_point(1, 50, 0, highway="crossing", crossing="zebra")])
    start = net.junction_x[net.link_start[0] - 1]
    from_start = 50 if start < net.junction_x[net.link_end[0] - 1] else 210
    assert _along(net, 0) == pytest.approx(from_start, abs=0.5)


def test_a_station_goes_on_the_nearest_link_of_the_railways_network():
    ways = [_way(1, [(0, 0), (400, 0)], name="Heath Railway")]
    points = [_point(1, 200, 100, railway="station", name="Heathfield"), _point(2, 200, 300, railway="halt")]
    net, report = _stopped(ways, points, network_type="railways")
    assert [nw.STOP_CATEGORIES[c] for c in net.stop_category] == ["station"]
    assert nw.stop_words_of(net, 0) == "Heathfield" and _along(net, 0) == pytest.approx(200, abs=0.5)
    assert report["not_placed"] == {"stations with no link within 150 metres": 1}


def test_the_real_samples_stop_points(real):
    _net0, records, geoms = real
    ways_r = [(r, g) for r, g in zip(records, geoms) if r["net"] == "roads"]
    points = [(r, g) for r, g in zip(records, geoms) if r["net"] == "points"]
    net, report = _stopped(ways_r, points)
    placed = report["placed"]
    assert placed["bus stop"] > 40 and placed["pedestrian crossing"] > 50 and placed["bridge"] > 40
    assert placed["level crossing"] >= 1 and placed["tunnel"] >= 1
    # Every stop point lies on its link, inside it, and the columns are in order.
    assert np.all(net.stop_along_dm <= net.link_length_dm[net.stop_link - 1])
    order = np.lexsort((net.stop_category, net.stop_along_dm, net.stop_link))
    assert np.array_equal(order, np.arange(net.stops))
    for i in range(net.stops):
        if nw.STOP_CATEGORIES[net.stop_category[i]] in ("pedestrian crossing", "level crossing"):
            k = int(net.stop_link[i])
            assert 0 < net.stop_along_dm[i] < net.link_length_dm[k - 1]
    again, _ = _stopped(ways_r, points)
    for key in ("stop_link", "stop_along_dm", "stop_category", "stop_words", "stop_feature", "stop_length_dm"):
        assert np.array_equal(getattr(net, key), getattr(again, key)), key


def test_the_stage_writes_the_stop_points(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    net = nw.load_network(folder, "roads")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))["roads"]
    assert report["counts"]["stop_points"] == net.stops > 100
    assert report["stop_points"]["placed"]["bus stop"] > 0
    assert report["counts"]["stop_points_by_category"]["bridge"] == report["stop_points"]["placed"]["bridge"]
    # A bus stop is its point of interest in the stops layer.
    records = {r["id"]: r for r in json.loads((folder / "features.json").read_text(encoding="utf-8"))["records"]}
    buses = [i for i in range(net.stops) if nw.STOP_CATEGORIES[net.stop_category[i]] == "bus stop"
             and net.stop_feature[i] >= 0]
    assert buses and all(records[net.feature_ids[net.stop_feature[i]]]["layer"] == "stops" for i in buses)


# Railways and waterways (P5-T1f) --------------------------------------------------------------------------------

def _of(n, pts, network_type, **tags):
    """A made-up way of the railways or waterways, with the kind and class networks_of gives it."""
    (found,) = [f for f in nw.networks_of(tags, CFG) if f[0] == network_type]
    return {"id": f"osm:w{n}", "net": network_type, "kind": found[1], "class": found[2], **tags}, \
        shapely.LineString([(-1.3 + x * M / 0.63, 51.0 + y * M) for x, y in pts])


def _built(network_type, ways, points=(), **kw):
    """A railways or waterways network of these ways, as the stage builds it: tidied (railways) or with its
    confluences and mouths (waterways, from kw's seas and lakes), then its stop points."""
    w = nw.ways_from([r for r, _g in ways], [g for _r, g in ways])
    net = nw.build_network(w, CFG[network_type], CFG, kw.pop("way_feature", None), network_type)
    if network_type == "waterways":
        net, meet = nw.rivers_meet(net, CFG["waterways"], kw.pop("seas", ()), kw.pop("lakes", ()))
    else:
        net, meet = nw.tidy(net, CFG, (), network_type)
    net, stops = nw.stop_points(net, network_type, w, list(points), CFG, **kw)
    return net, meet, stops


def _town_type(network_type, **kw):
    got = list(nw.read(RawSamples(SAMPLES / "network"), CFG))
    return _built(network_type, [(r, g) for r, g in got if r["net"] == network_type],
                  [(r, g) for r, g in got if r["net"] == "points"], **kw)


def test_the_railways_and_waterways_queries_are_ones_the_samples_understand():
    for q in (nw.railways_query(CFG["railways"]), nw.waterways_query(CFG["waterways"]), nw.query_of(CFG)):
        assert osm_source.parse_query(q)


@pytest.mark.parametrize("tags, found", [
    ({"railway": "rail", "usage": "main"}, [("railways", "rail", "railway")]),
    ({"railway": "tram"}, [("railways", "tram", "railway")]),
    ({"railway": "rail", "service": "siding"}, []),
    ({"railway": "disused"}, []),
    ({"railway": "abandoned"}, []),
    ({"waterway": "river"}, [("waterways", "river", "waterway")]),
    ({"waterway": "canal"}, [("waterways", "canal", "waterway")]),
    ({"waterway": "drain"}, [("waterways", "drain", "waterway")]),
    ({"waterway": "weir"}, []),
    ({"highway": "residential", "railway": "tram"},
     [("roads", "residential", "road"), ("railways", "tram", "railway")]),
])
def test_each_way_is_on_the_network_types_its_tags_say(tags, found):
    assert nw.networks_of(tags, CFG) == found


def test_the_heath_railway_is_one_link_with_its_level_crossing_and_station(tool):
    net, _meet, stops = _town_type("railways")
    assert net.links == 1 and words(net, 1) == "Heath Railway"
    assert net.link_class[0] == nw.CLASSES.index("railway") and net.link_flags[0] == 0
    assert net.link_length_dm[0] / 10 == pytest.approx(950, rel=0.005)
    assert [kind(net, j) for j in (1, 2)] == ["dead end", "dead end"]
    # Drawn from the north, so distances along are from its north end at y 2400.
    assert net.link_start[0] == junction_at(net, tool, 2200, 2400)
    got = {nw.STOP_CATEGORIES[c]: (round(a / 10), nw.stop_words_of(net, i))
           for i, (c, a) in enumerate(zip(net.stop_category, net.stop_along_dm))}
    assert got == {"level crossing": (250, ""), "station": (600, "Heathfield")}
    assert stops["not_placed"] == {}


def test_the_little_river_joins_the_wide_river_at_a_confluence(tool):
    net, meet, _stops = _town_type("waterways")
    j = junction_at(net, tool, 1300, 1500)
    assert kind(net, j) == "confluence"
    main = int(net.junction_main[j - 1])
    assert words(net, main) == "Wide River" and net.link_end[main - 1] == j   # the Wide River flowing in
    little = links_named(net, "Little River")
    assert len(little) == 1 and net.link_end[little[0] - 1] == j
    assert net.link_start[little[0] - 1] == junction_at(net, tool, 1300, 2400)   # its start is upstream
    assert np.all(net.link_flags & nw.FLOWS)
    assert meet["confluences"] == 1 and meet["main_river_by"] == {"name": 1, "size": 0, "length": 0}
    # The Wide River's end, far from any sea or lake, is not a mouth, and as a river it is listed.
    assert [e["waterway"] for e in meet["ends_not_mouths_listed"]] == ["Wide River"]
    assert np.all(net.junction_main[net.junction_kind != nw.CONFLUENCE] == 0)


def _water(n, pts, **tags):
    tags.setdefault("waterway", "stream")
    return _of(n, pts, "waterways", **tags)


def test_the_main_river_is_the_larger_failing_a_name_and_the_longer_failing_that():
    net, meet, _ = _built("waterways", [
        _water(1, [(0, 500), (0, 0)], waterway="river"), _water(2, [(-300, 300), (0, 0)]),
        _water(3, [(0, 0), (0, -100)], waterway="river"),
        _water(4, [(1000, 900), (1000, 0)]), _water(5, [(700, 300), (1000, 0)]), _water(6, [(1000, 0), (1000, -100)])])
    a = net.junction_main[net.junction_kind == nw.CONFLUENCE].tolist()
    assert sorted(net.ways_of(k) for k in a) == [[1], [4]]
    assert meet["main_river_by"] == {"name": 0, "size": 1, "length": 1}


def test_a_canal_does_not_flow_and_its_pieces_drawn_either_way_are_one_link():
    net, _meet, _ = _built("waterways", [_water(1, [(0, 0), (100, 0)], waterway="canal", name="Basin Cut"),
                                         _water(2, [(200, 0), (100, 0)], waterway="canal", name="Basin Cut")])
    assert net.links == 1 and net.link_flags[0] == 0


def test_two_streams_drawn_against_each_other_are_listed():
    net, meet, _ = _built("waterways", [_water(1, [(0, 0), (100, 0)], name="Mill Stream"),
                                        _water(2, [(200, 0), (100, 0)], name="Mill Stream")])
    assert net.links == 2
    assert [(d["both"], d["waterways"]) for d in meet["drawn_against_each_other"]] == \
        [("flow in", ["Mill Stream", "Mill Stream"])]


def _area(fid, name, layer, pts):
    return {"id": fid, "name": name, "layer": layer}, \
        shapely.Polygon([(-1.3 + x * M / 0.63, 51.0 + y * M) for x, y in pts])


def test_a_mouth_records_the_most_detailed_sea_and_an_end_in_a_lake_its_lake():
    ocean = _area("o", "North Atlantic Ocean", "oceans", [(-500, -3000), (3000, -3000), (3000, -50), (-500, -50)])
    channel = _area("s", "The Solent", "seas", [(-500, -1000), (3000, -1000), (3000, -50), (-500, -50)])
    lake = _area("l", "Mill Pond", "lakes", [(1900, 500), (2100, 500), (2100, 700), (1900, 700)])
    net, meet, _ = _built("waterways", [
        _water(1, [(0, 1000), (0, 0)], waterway="river", name="Little River"),     # 50 m from the sea: a mouth
        _water(2, [(1000, 1000), (1000, 200)], waterway="river", name="Dry River"),  # 250 m: not a mouth
        _water(3, [(2000, 1000), (2000, 600)], name="Pond Brook")],                  # into the pond
        seas=[(*ocean, 1), (*channel, 2)], lakes=[lake])
    mouths = {m["waterway"]: m["water"] for m in meet["mouths"]}
    assert mouths == {"Little River": "The Solent", "Pond Brook": "Mill Pond"}
    ends ={words(net, k + 1): int(net.link_end[k]) for k in range(net.links)}
    assert kind(net, ends["Little River"]) == kind(net, ends["Pond Brook"]) == "mouth"
    assert net.feature_ids[net.junction_water[ends["Little River"] - 1]] == "s"
    assert net.feature_ids[net.junction_water[ends["Pond Brook"] - 1]] == "l"
    assert kind(net, ends["Dry River"]) == "dead end" and net.junction_water[ends["Dry River"] - 1] == -1
    assert meet["ends_not_mouths"] == 1 and [e["waterway"] for e in meet["ends_not_mouths_listed"]] == ["Dry River"]


def test_the_two_tracks_of_a_railway_line_are_paired_whichever_way_they_are_drawn():
    net, meet, _ = _built("railways", [
        _of(1, [(0, 0), (1000, 0)], "railways", railway="rail", name="Heath Railway"),
        _of(2, [(0, 8), (1000, 8)], "railways", railway="rail", name="Heath Railway"),
        _of(3, [(0, 300), (1000, 300)], "railways", railway="rail", name="Other Line")])
    a, b = links_named(net, "Heath Railway")
    assert net.link_partner[a - 1] == b and net.link_partner[b - 1] == a
    assert net.link_partner[links_named(net, "Other Line")[0] - 1] == 0
    assert len(meet["pairs"]) == 1


def test_a_bridge_over_a_waterway_and_a_culvert_are_named_by_what_crosses_them():
    # Mill Brook flows south from y 1000 to 0, under Long Road's bridge at 400 and through a culvert under Far Lane
    # from 210 to 200; the road is on the bridge, the brook in the culvert.
    crossings = [{"a": "osm:w-road", "b": "osm:w-brook", "at": [-1.3, 51.0 + 400 * M], "kind": "bridge",
                  "relation": "crosses", "by": "osm:w-road"},
                 {"a": "osm:w-brook", "b": "osm:w-lane", "at": [-1.3, 51.0 + 205 * M], "kind": "culvert",
                  "relation": "crosses", "by": "osm:w-brook"}]
    ways = [_water(1, [(0, 1000), (0, 210)], name="Mill Brook"),
            _water(2, [(0, 210), (0, 200)], name="Mill Brook", tunnel="culvert"),
            _water(3, [(0, 200), (0, 0)], name="Mill Brook")]
    net, _meet, stops = _built("waterways", ways, way_feature={1: "osm:w-brook", 2: "osm:w-brook", 3: "osm:w-brook"},
                               crossings=crossings, feature_names={"osm:w-road": "Long Road", "osm:w-lane": "Far Lane"})
    assert net.links == 1
    got = sorted((nw.STOP_CATEGORIES[c], a / 10, nw.stop_words_of(net, i))
                 for i, (c, a) in enumerate(zip(net.stop_category, net.stop_along_dm)))
    assert [(c, w) for c, _a, w in got] == [("bridge", "Long Road"), ("culvert", "Far Lane")]
    assert [a for _c, a, _w in got] == [pytest.approx(600, abs=1.5), pytest.approx(795, abs=1.5)]
    assert stops["named_by_a_crossing"] == 2


def test_the_lymington_river_reaches_the_sea_beyond_hampshires_coast():
    """The real Lymington River, from the samples, against the sea outside Hampshire's real outline (the
    hampshire-wiltshire sample): its downstream end is a mouth."""
    got = list(nw.read(RawSamples(SAMPLES / "osm-raw"), CFG))
    ways = [(r, g) for r, g in got if r["net"] == "waterways"]
    data = json.loads((SAMPLES / "osm" / "hampshire-wiltshire.geojson").read_text(encoding="utf-8"))
    hants = next(shapely.geometry.shape(f["geometry"]) for f in data["features"]
                 if f["properties"].get("layer") == "counties" and f["properties"].get("name") == "Hampshire")
    sea = shapely.difference(shapely.box(-1.7, 50.6, -1.4, 50.8), hants)
    net, meet, _ = _built("waterways", ways, seas=[({"id": "sea", "name": "The Solent", "layer": "seas"}, sea, 2)])
    assert any(m["waterway"] == "Lymington River" and m["water"] == "The Solent" for m in meet["mouths"])
    assert meet["confluences"] > 50
    # Every link that flows runs downstream: no waterway's start is a mouth, and every confluence has one way out.
    look = nw._looker(net)
    for j in np.flatnonzero(net.junction_kind == nw.CONFLUENCE).tolist():
        outs = [s for s in look(j + 1) if s > 0 and net.link_flags[s - 1] & nw.FLOWS]
        assert len(outs) == 1 and net.junction_main[j] != outs[0]
    assert not np.any(net.junction_kind[net.link_start - 1] == nw.MOUTH)


def test_the_stage_writes_the_railways_and_waterways(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))
    rail = nw.load_network(folder, "railways")
    water = nw.load_network(folder, "waterways")
    assert report["railways"]["counts"]["links"] == rail.links > 0
    assert report["railways"]["counts"]["pairs"] >= 1
    stations = [i for i in range(rail.stops) if nw.STOP_CATEGORIES[rail.stop_category[i]] == "station"]
    assert [nw.stop_words_of(rail, i) for i in stations] == ["Brockenhurst"]
    assert report["waterways"]["counts"]["links"] == water.links > 100
    # Every waterway link has its feature, from the osm-waterways stage's ways.
    assert report["waterways"]["counts"]["links_with_a_feature"] == water.links
    assert np.count_nonzero(water.junction_kind == nw.CONFLUENCE) == report["waterways"]["confluences"] > 50
    mouths = report["waterways"]["mouths"]
    assert mouths and len(mouths) == np.count_nonzero(water.junction_kind == nw.MOUTH)
    assert {m["layer"] for m in mouths} <= {"oceans", "seas", "lakes"}
    for j in np.flatnonzero(water.junction_kind == nw.MOUTH).tolist():
        assert water.junction_water[j] >= 0


# The coastline (P5-T1g) -----------------------------------------------------------------------------------------

def _land_area(fid, layer, geom, name=None):
    return {"id": fid, "layer": layer, "name": name or fid}, geom


def _coast(lands, seas=None, waterways=None, near=None, frame=(-2.0, 50.0, -1.0, 51.0), sea=None):
    """The coastline of these land areas, with the sea all the rest of the frame (one ocean, unless seas are given)."""
    if sea is None:
        sea = shapely.difference(shapely.box(*frame), shapely.union_all([g for _r, g in lands]))
    if seas is None:
        seas = [({"id": "ocean", "layer": "oceans", "name": "The Ocean"}, sea, 1)]
    return nw.coastline(lands, [sea], seas, CFG, waterways, near)


def _land(net, link):
    return net.feature_ids[net.link_left[link - 1]]


def _sea(net, link):
    return net.feature_ids[net.link_right[link - 1]]


def test_an_island_of_two_counties_has_a_tripoint_where_each_border_reaches_the_coast():
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    net, report = _coast([west, east])
    assert net.links == 2 and net.junctions == 2
    assert [nw.JUNCTION_KINDS[k] for k in net.junction_kind] == ["tripoint", "tripoint"]
    assert sorted((int(x), int(y)) for x, y in zip(net.junction_x, net.junction_y)) == \
        [(-15_000_000, 504_000_000), (-15_000_000, 506_000_000)]
    assert sorted(_land(net, k) for k in (1, 2)) == ["east", "west"]
    assert {_sea(net, k) for k in (1, 2)} == {"ocean"}
    assert [len(t["areas"]) for t in report["tripoints"]] == [2, 2]
    assert np.array_equal(net.link_feature, net.link_left)


def test_a_coast_link_has_its_land_on_its_left():
    """Round an island with the land on the left is anticlockwise; so the west county's coast runs south down its
    west side, and leaves the northern tripoint heading west."""
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    net, _ = _coast([west, east])
    for k in (1, 2):
        line = shapely.LineString(net.shape(k))
        ring = shapely.LinearRing(list(line.coords) + [line.coords[0]])
        assert shapely.is_ccw(ring)
    k = next(k for k in (1, 2) if _land(net, k) == "west")
    start_y = net.junction_y[net.link_start[k - 1] - 1]
    assert start_y == 506_000_000 and net.link_leave[k - 1] == 2700


def test_an_island_with_no_border_is_a_loop_with_one_name_change_point_at_its_top():
    isle = _land_area("isle", "counties", shapely.Polygon([(-1.5, 50.5), (-1.4, 50.52), (-1.45, 50.6)]))
    net, _ = _coast([isle])
    assert net.links == 1 and net.junctions == 1 and net.rings == 1
    assert nw.JUNCTION_KINDS[net.junction_kind[0]] == "name change point"
    assert (net.junction_x[0], net.junction_y[0]) == (-14_500_000, 506_000_000)
    assert net.link_start[0] == net.link_end[0] == 1
    assert net.link_length_dm[0] > 0


def test_a_neighbours_sliver_on_the_shore_counts_as_sea_and_has_no_coast_of_its_own():
    """A bit of the east county, under 0.05 square kilometres, on the west county's shore: the west county's coast
    runs behind it, and the sliver makes no tripoints."""
    sliver = shapely.box(-1.56, 50.3995, -1.555, 50.4)          # about 350 by 55 metres
    west = _land_area("west", "counties", shapely.difference(shapely.box(-1.6, 50.4, -1.5, 50.6), sliver.buffer(0)))
    east = _land_area("east", "counties", shapely.union(shapely.box(-1.5, 50.4, -1.4, 50.6), sliver))
    net, report = _coast([west, east])
    assert len(report["tripoints"]) == 2
    assert net.links == 2


def test_two_areas_coasts_that_end_near_each_other_meet_at_the_middle():
    """Where two areas' outlines do not quite agree at the shore, their coasts' ends within end_m are joined at the
    middle of the two; ends of one area, or further apart, are not."""
    lines = [[np.array([[-1.6, 50.4], [-1.5, 50.4]]), False, 0],
             [np.array([[-1.5, 50.4003], [-1.4, 50.4003]]), False, 1],     # 33 metres north of the first's end
             [np.array([[-1.4, 50.4003], [-1.3, 50.4003]]), False, 1],     # the same area at its end
             [np.array([[-1.3, 50.4017], [-1.2, 50.4017]]), False, 2]]     # 156 metres from the last
    joins = nw._snap_ends(lines, 100)
    assert len(joins) == 1 and joins[0]["metres"] == pytest.approx(33.4, abs=0.5)
    assert np.array_equal(lines[0][0][-1], lines[1][0][0])
    assert lines[0][0][-1].tolist() == pytest.approx([-1.5, 50.40015])
    assert lines[2][0][-1].tolist() == [-1.3, 50.4003] and lines[3][0][0].tolist() == [-1.3, 50.4017]


def test_a_country_with_no_counties_gives_its_own_coast_and_one_with_counties_does_not():
    shire = _land_area("shire", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    home = _land_area("home", "countries", shapely.box(-1.6, 50.4, -1.5, 50.6))
    abroad = _land_area("abroad", "countries", shapely.box(-1.3, 50.4, -1.2, 50.6))
    net, report = _coast([shire, home, abroad])
    assert sorted(_land(net, k) for k in range(1, net.links + 1)) == ["abroad", "shire"]
    assert report["areas"] == 2


def test_the_coast_is_cut_where_near_ends_and_ends_in_dead_ends():
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    net, report = _coast([west], near=shapely.box(-1.7, 50.3, -1.55, 50.7))
    assert net.links == 1
    assert sorted(nw.JUNCTION_KINDS[k] for k in net.junction_kind) == ["dead end", "dead end"]
    assert len(report["dead_ends"]) == 2
    assert int(net.link_length_dm[0]) == pytest.approx(round(2 * distance_m(50.4, -1.6, 50.4, -1.55) * 10
                                                             + distance_m(50.4, -1.6, 50.6, -1.6) * 10), rel=1e-3)


def test_the_coast_changes_its_name_where_its_sea_changes():
    """A large island between two seas, each touching more than sea_km of its coast: the coast is cut where the sea
    changes, and each link records its own sea."""
    isle = _land_area("isle", "counties", shapely.segmentize(shapely.box(-1.6, 50.2, -1.2, 50.8), 0.01))
    frame = shapely.box(-2.0, 50.0, -1.0, 51.0)
    ocean = shapely.difference(frame, isle[1])
    north = shapely.intersection(ocean, shapely.box(-2.0, 50.5, -1.0, 51.0))
    south = shapely.intersection(ocean, shapely.box(-2.0, 50.0, -1.0, 50.5))
    seas = [({"id": "ocean", "layer": "oceans", "name": "The Ocean"}, ocean, 1),
            ({"id": "north", "layer": "seas", "name": "North Sea"}, north, 2),
            ({"id": "south", "layer": "seas", "name": "South Sea"}, south, 2)]
    net, report = _coast([isle], seas=seas)
    assert net.links == 2 and report["sea_changes"] == 2
    assert sorted(_sea(net, k) for k in (1, 2)) == ["north", "south"]
    assert all(nw.JUNCTION_KINDS[k] == "name change point" for k in net.junction_kind)
    assert sorted(int(y) for y in net.junction_y) == [505_000_000, 505_000_000]


def _river_net(lines, sea):
    """Waterways from (number, points in degrees, tags) through rivers_meet, as the stage builds them."""
    ways = []
    for n, pts, tags in lines:
        tags = {"waterway": "river", **tags}
        (found,) = [f for f in nw.networks_of(tags, CFG) if f[0] == "waterways"]
        ways.append(({"id": f"osm:w{n}", "net": "waterways", "kind": found[1], "class": found[2], **tags},
                     shapely.LineString(pts)))
    net, meet, _ = _built("waterways", ways, way_feature={n: f"osm:w{n}" for n, _p, _t in lines},
                          seas=[({"id": "ocean", "name": "The Ocean", "layer": "oceans"}, sea, 1)])
    return net


def test_a_river_reaching_the_sea_is_a_mouth_of_the_coast_where_it_first_reaches_it():
    """A river drawn on into the sea past the coast: the mouth is where it crosses the coast, records the river, and
    cuts the island's coast, a loop, there. A stream reaching the sea makes no junction."""
    isle = _land_area("isle", "counties", shapely.box(-1.6, 50.4, -1.4, 50.6))
    sea = shapely.difference(shapely.box(-2.0, 50.0, -1.0, 51.0), isle[1])
    river = _river_net([(1, [(-1.5, 50.5), (-1.5, 50.399)], {"name": "Long River"}),
                        (2, [(-1.45, 50.5), (-1.45, 50.3995)], {"waterway": "stream"})], sea)
    assert np.count_nonzero(river.junction_kind == nw.MOUTH) == 2
    net, report = _coast([isle], waterways=river)
    (j,) = np.flatnonzero(net.junction_kind == nw.MOUTH)
    assert (net.junction_x[j], net.junction_y[j]) == (-15_000_000, 504_000_000)
    assert net.feature_ids[net.junction_water[j]] == "osm:w1"
    assert net.links == 1 and net.link_start[0] == net.link_end[0] == j + 1
    assert report["mouths"] == [{"at": [-1.5, 50.4], "waterway": "Long River", "at_a_tripoint": False}]


def test_a_mouth_near_a_tripoint_is_that_tripoint():
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    sea = shapely.difference(shapely.box(-2.0, 50.0, -1.0, 51.0), shapely.box(-1.6, 50.4, -1.4, 50.6))
    river = _river_net([(1, [(-1.4995, 50.5), (-1.4995, 50.39)], {"name": "Border River"})], sea)
    net, report = _coast([west, east], waterways=river)
    assert net.links == 2
    assert sorted(nw.JUNCTION_KINDS[k] for k in net.junction_kind) == ["tripoint", "tripoint"]
    j = int(np.argmin(net.junction_y))
    assert net.feature_ids[net.junction_water[j]] == "osm:w1"
    assert report["mouths"][0]["at_a_tripoint"] is True


def test_the_solents_coast_from_the_real_samples():
    """The counties of the isle-of-wight-solent sample, with the sea all else in its box, and the real waterways:
    Portsmouth and Southampton each meet Hampshire's coast at two tripoints (their harbours' slivers counted as sea),
    the Isle of Wight is a loop, and the Lymington River's mouth is at the head of its estuary, by Bridge Road, though
    its line runs on to the Solent."""
    data = json.loads((SAMPLES / "osm" / "isle-of-wight-solent.geojson").read_text(encoding="utf-8"))
    lands = [_land_area(f"a{n}", f["properties"]["layer"], shapely.geometry.shape(f["geometry"]), f["properties"]["name"])
             for n, f in enumerate(data["features"])
             if f["properties"].get("layer") in ("counties", "regions", "countries")]
    frame = (-1.65, 50.575, -1.0, 50.95)
    counties = shapely.union_all([g for r, g in lands if r["layer"] == "counties"])
    sea = shapely.difference(shapely.box(*frame), counties)
    got = list(nw.read(RawSamples(SAMPLES / "osm-raw"), CFG))
    water, _meet, _ = _built("waterways", [(r, g) for r, g in got if r["net"] == "waterways"],
                             seas=[({"id": "ocean", "name": "The Solent", "layer": "oceans"}, sea, 1)])
    net, report = _coast(lands, waterways=water, sea=sea)
    pairs = sorted(tuple(t["areas"]) for t in report["tripoints"])
    assert pairs == [("Portsmouth", "Hampshire")] * 2 + [("Southampton", "Hampshire")] * 2
    names = {r["id"]: r["name"] for r, _g in lands}
    wight = [k for k in range(1, net.links + 1) if names[_land(net, k)] == "Isle of Wight"]
    # The island's coast, open where the sample's southern edge cuts it, ends in two dead ends on that edge; the
    # rest are islets, each a loop.
    (main,) = [k for k in wight if net.link_start[k - 1] != net.link_end[k - 1]]
    for j in (net.link_start[main - 1], net.link_end[main - 1]):
        assert nw.JUNCTION_KINDS[net.junction_kind[j - 1]] == "dead end" and net.junction_y[j - 1] == 505_750_000
    assert len(wight) > 1
    (m,) = report["mouths"]
    assert m["waterway"] == "Lymington River"
    assert distance_m(m["at"][1], m["at"][0], 50.7632, -1.5366) < 50
    assert report["areas"] == 5   # the five counties; England and the United Kingdom hold them, so are not used


def test_the_stage_writes_the_coastline(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))["coast"]
    net = nw.load_network(folder, "coast")
    assert report["counts"]["links"] == net.links > 0
    assert np.all(net.link_class == nw.CLASSES.index("coast"))
    # Each link's land is Hampshire, by Lymington, and its sea the test pack's only sea, which is coarse, so the coast
    # found is short and in parts, each ending in dead ends, as the coast-stretches stage finds it there.
    names = {r["id"]: r["name"] for r in json.loads((folder / "features.json").read_text(encoding="utf-8"))["records"]}
    assert {names[net.feature_ids[i]] for i in net.link_left} == {"Hampshire"}
    assert {names[net.feature_ids[i]] for i in net.link_right} == {"North Atlantic Ocean"}
    assert np.array_equal(net.link_feature, net.link_left)
    assert len(report["dead_ends"]) == np.count_nonzero(net.junction_kind == nw.DEAD_END) > 0
    assert 1 < report["counts"]["km_by_class"]["coast"] < 20


# The borders (P5-T1h) -------------------------------------------------------------------------------------------

def _borders(areas, near=None, frame=(-2.0, 50.0, -1.0, 51.0), seas=None):
    """The borders of these areas, with the sea all the rest of the frame (one ocean, unless seas are given; no sea
    when the frame is None)."""
    if seas is None:
        seas = [] if frame is None else \
            [({"id": "ocean", "layer": "oceans", "name": "The Ocean"},
              shapely.difference(shapely.box(*frame), shapely.union_all([g for _r, g in areas])), 1)]
    return nw.borders(areas, seas, CFG, near)


def _sides(net, link):
    r = int(net.link_right[link - 1])
    return net.feature_ids[net.link_left[link - 1]], net.feature_ids[r] if r >= 0 else None


def _three_and_an_enclave():
    """West and east boxes side by side, a north box across the top of both, and an enclave inside the west box."""
    enclave = _land_area("enclave", "counties", shapely.box(-1.58, 50.45, -1.56, 50.47))
    west = _land_area("west", "counties", shapely.difference(shapely.box(-1.6, 50.4, -1.5, 50.6), enclave[1]))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    north = _land_area("north", "counties", shapely.box(-1.6, 50.6, -1.4, 50.7))
    return [west, east, north, enclave]


def test_each_border_is_one_link_with_the_area_on_each_side_and_tripoints_where_three_meet():
    """The north box's outline runs straight past the point where west and east meet: that point is put into it. Each
    border is found once; the sea counts as one area, so each place a border reaches the coast is a tripoint."""
    net, report = _borders(_three_and_an_enclave())
    assert report["points_put_in"] == 1 and report["edges_drawn_twice"] == 0
    sides = sorted(tuple(sorted(_sides(net, k))) for k in range(1, net.links + 1))
    assert sides == [("east", "north"), ("east", "ocean"), ("east", "west"), ("enclave", "west"), ("north", "ocean"),
                     ("north", "west"), ("ocean", "west")]
    kinds = sorted(nw.JUNCTION_KINDS[k] for k in net.junction_kind)
    assert kinds == ["name change point"] + ["tripoint"] * 4
    tri = sorted((int(x), int(y)) for x, y, k in zip(net.junction_x, net.junction_y, net.junction_kind)
                 if k == nw.TRIPOINT)
    assert tri == [(-16_000_000, 506_000_000), (-15_000_000, 504_000_000), (-15_000_000, 506_000_000),
                   (-14_000_000, 506_000_000)]
    assert report["tripoints"] == 4 and report["no_neighbour"] == []
    assert np.array_equal(net.link_feature, net.link_left)
    assert np.all(net.link_class == nw.CLASSES.index("border"))
    assert report["km"]["land"] == pytest.approx(43.7, abs=0.2)


def test_a_border_link_has_its_left_area_on_its_left():
    net, _ = _borders(_three_and_an_enclave())
    shapes = {r["id"]: g for r, g in _three_and_an_enclave()}
    for k in range(1, net.links + 1):
        left, right = _sides(net, k)
        c = net.shape(k)
        shapely.prepare(shapes[left])
        assert nw._land_on_left(c, shapes[left])
        if right in shapes:
            assert not nw._land_on_left(c, shapes[right])


def test_an_enclave_is_a_loop_with_one_name_change_point_at_its_top():
    net, _ = _borders(_three_and_an_enclave())
    (k,) = [k for k in range(1, net.links + 1) if "enclave" in _sides(net, k)]
    assert net.link_start[k - 1] == net.link_end[k - 1]
    j = net.link_start[k - 1] - 1
    assert nw.JUNCTION_KINDS[net.junction_kind[j]] == "name change point"
    assert (net.junction_x[j], net.junction_y[j]) == (-15_800_000, 504_700_000)
    # Its outer side, drawn round with the enclave on its left: anticlockwise.
    ring = shapely.LinearRing(net.shape(k))
    assert shapely.is_ccw(ring) == (_sides(net, k)[0] == "enclave")


def test_a_border_with_no_neighbour_and_no_sea_is_listed():
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    net, report = _borders([west, east], frame=None)
    assert net.links == 3
    got = sorted((a, b or "") for a, b in (_sides(net, k) for k in range(1, 4)))
    assert got in ([("east", ""), ("east", "west"), ("west", "")], [("east", ""), ("west", ""), ("west", "east")])
    assert len(report["no_neighbour"]) == 2
    assert report["km"]["no_neighbour"] == pytest.approx(sum(p["km"] for p in report["no_neighbour"]), abs=0.2)


def test_a_border_changes_its_name_where_its_sea_changes():
    """As on the coastline: an island between two seas, each touching more than sea_km of its outline."""
    isle = _land_area("isle", "counties", shapely.segmentize(shapely.box(-1.6, 50.2, -1.2, 50.8), 0.01))
    ocean = shapely.difference(shapely.box(-2.0, 50.0, -1.0, 51.0), isle[1])
    seas = [({"id": "ocean", "layer": "oceans", "name": "The Ocean"}, ocean, 1),
            ({"id": "north", "layer": "seas", "name": "North Sea"},
             shapely.intersection(ocean, shapely.box(-2.0, 50.5, -1.0, 51.0)), 2),
            ({"id": "south", "layer": "seas", "name": "South Sea"},
             shapely.intersection(ocean, shapely.box(-2.0, 50.0, -1.0, 50.5)), 2)]
    net, _ = _borders([isle], seas=seas)
    assert net.links == 2
    assert sorted(_sides(net, k)[1] for k in (1, 2)) == ["north", "south"]
    assert all(nw.JUNCTION_KINDS[k] == "name change point" for k in net.junction_kind)


def test_the_borders_are_cut_where_near_ends():
    west = _land_area("west", "counties", shapely.box(-1.6, 50.4, -1.5, 50.6))
    east = _land_area("east", "counties", shapely.box(-1.5, 50.4, -1.4, 50.6))
    net, report = _borders([west, east], near=shapely.box(-1.7, 50.3, -1.45, 50.5))
    assert report["dead_ends"] == np.count_nonzero(net.junction_kind == nw.DEAD_END) == 3
    assert ("west", "east") in [_sides(net, k) for k in range(1, net.links + 1)] or \
        ("east", "west") in [_sides(net, k) for k in range(1, net.links + 1)]


def test_edges_along_the_180_degree_line_are_left_out():
    """Fiji-like: an area split at the 180 degree line, its two halves' edges along the line artificial (AD-17)."""
    east = _land_area("isle", "countries", shapely.MultiPolygon([shapely.box(179.8, -17.0, 180.0, -16.8),
                                                                 shapely.box(-180.0, -17.0, -179.8, -16.8)]))
    net, report = _borders([east], frame=None)
    assert report["artificial_edges"] == 2
    assert net.links == 2
    for k in (1, 2):
        c = net.shape(k)
        assert not np.all(np.abs(c[:, 0]) == 180.0)


def test_the_counties_of_the_hampshire_wiltshire_sample():
    """Hampshire, Wiltshire and Dorset meet at one tripoint, near Martin; Hampshire's borders go all the way round it,
    and every place three counties meet is a tripoint (design 9.2)."""
    data = json.loads((SAMPLES / "osm" / "hampshire-wiltshire.geojson").read_text(encoding="utf-8"))
    areas = [_land_area(f"a{n}", "counties", shapely.geometry.shape(f["geometry"]), f["properties"]["name"])
             for n, f in enumerate(data["features"]) if f["properties"].get("layer") == "counties"]
    names = {r["id"]: r["name"] for r, _g in areas}
    net, report = _borders(areas, frame=None)
    assert report["points_put_in"] == 0 and report["edges_drawn_twice"] == 0
    look = nw._looker(net)

    def around(j):
        return {names.get(net.feature_ids[side[abs(s) - 1]]) if side[abs(s) - 1] >= 0 else None
                for s in look(j) for side in (net.link_left, net.link_right)}

    martin = [j for j in range(1, net.junctions + 1) if around(j) == {"Hampshire", "Wiltshire", "Dorset"}]
    assert len(martin) == 1
    j = martin[0]
    assert nw.JUNCTION_KINDS[net.junction_kind[j - 1]] == "tripoint"
    assert distance_m(net.junction_y[j - 1] / 1e7, net.junction_x[j - 1] / 1e7, 50.9898, -1.9568) < 50
    # Going round Hampshire: its links join end to end into one ring.
    ham = [k for k in range(1, net.links + 1) if "Hampshire" in [names.get(f) for f in _sides(net, k)]]
    ends = np.bincount([int(net.link_start[k - 1]) for k in ham] + [int(net.link_end[k - 1]) for k in ham])
    assert set(ends[ends > 0].tolist()) == {2}
    assert all(nw.JUNCTION_KINDS[net.junction_kind[j - 1]] == "tripoint" for j in range(1, net.junctions + 1)
               if net.junction_count[j - 1] >= 3)


def test_west_sussex_and_its_neighbours_borders_follow_the_coast_on_the_solent():
    """The counties of the isle-of-wight-solent sample, with the sea all else in its box: Hampshire's links include its
    coast, on the sea, and Portsmouth meets Hampshire and the sea at tripoints."""
    data = json.loads((SAMPLES / "osm" / "isle-of-wight-solent.geojson").read_text(encoding="utf-8"))
    areas = [_land_area(f"a{n}", "counties", shapely.geometry.shape(f["geometry"]), f["properties"]["name"])
             for n, f in enumerate(data["features"]) if f["properties"].get("layer") == "counties"]
    names = {r["id"]: r["name"] for r, _g in areas}
    net, report = _borders(areas, frame=(-1.65, 50.575, -1.0, 50.95))
    sides = [tuple(names.get(f, f) for f in _sides(net, k)) for k in range(1, net.links + 1)]
    assert ("Hampshire", "ocean") in sides
    assert report["km"]["sea"] > 50
    look = nw._looker(net)
    portsmouth = [j for j in range(1, net.junctions + 1)
                  if {"Portsmouth", "Hampshire", "ocean"} <= {names.get(f, f) for s in look(j)
                                                             for f in _sides(net, abs(s)) if f}]
    assert portsmouth and all(net.junction_kind[j - 1] == nw.TRIPOINT for j in portsmouth)


def test_the_stage_writes_the_borders(test_region_pack):
    folder = _stage_folder(test_region_pack, "network")
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))
    names = {r["id"]: r["name"] for r in json.loads((folder / "features.json").read_text(encoding="utf-8"))["records"]}
    assert {k for k in report if k.startswith("borders-")} == \
        {f"borders-{k}" for k in ("countries", "regions", "counties", "districts", "parishes")}
    # The test pack's areas are cut to its three sample boxes, so its counties are Hampshire's three parts, on the
    # sea in part and with no neighbour along the boxes' edges; only its parishes meet each other.
    net = nw.load_network(folder, "borders-counties")
    part = report["borders-counties"]
    assert part["counts"]["links"] == net.links > 0
    assert np.all(net.link_class == nw.CLASSES.index("border"))
    assert np.array_equal(net.link_feature, net.link_left)
    assert {names[net.feature_ids[a]] for a in net.link_left} == {"Hampshire"}
    assert {names[net.feature_ids[b]] for b in net.link_right if b >= 0} == {"North Atlantic Ocean"}
    assert part["km"]["sea"] > 1 and part["km"]["land"] == 0 and len(part["no_neighbour"]) > 0
    parishes = nw.load_network(folder, "borders-parishes")
    assert report["borders-parishes"]["km"]["land"] > 1
    assert np.count_nonzero(parishes.junction_kind == nw.TRIPOINT) == report["borders-parishes"]["tripoints"] > 0


def test_only_the_rivers_with_a_feature_are_kept_and_the_river_is_one_link_where_a_stream_left_out_joined():
    """The world pack's rivers (DP289): with only_with_feature, a waterway with no feature of the pack is left out,
    and the network is made again, so the river runs on through the place the stream joined it."""
    ways = [_of(1, [(0, 0), (500, 0)], "waterways", waterway="river", name="River Test"),
            _of(2, [(500, 0), (1000, 0)], "waterways", waterway="river", name="River Test"),
            _of(3, [(500, 300), (500, 0)], "waterways", waterway="river", name="Bourne Rivulet")]
    w = nw.ways_from([r for r, _g in ways], [g for _r, g in ways])
    rules = {**CFG["waterways"], "only_with_feature": True}
    net = nw.build_network(w, rules, CFG, None, "waterways")
    assert net.links == 3
    records = [{"id": "osm:r1", "layer": "rivers", "name": "River Test"}]
    lines = [shapely.LineString([(-1.3, 51.0 + 50 * M), (-1.3 + 1000 * M / 0.63, 51.0 + 50 * M)])]
    net, kept, by_near, dropped = nw.only_featured(net, w, rules, CFG, None, "waterways", records, lines, 150)
    assert dropped == 1 and kept.ids.tolist() == [1, 2]
    assert net.links == 1 and by_near == 1 and net.feature_ids == ["osm:r1"]
    assert net.link_length_dm[0] / 10 == pytest.approx(1000, abs=1)
    assert len(kept.x) == kept.offsets[-1] == 4


def test_without_only_with_feature_every_waterway_is_kept():
    ways = [_of(1, [(0, 0), (500, 0)], "waterways", waterway="river", name="River Test"),
            _of(3, [(500, 300), (500, 0)], "waterways", waterway="river", name="Bourne Rivulet")]
    w = nw.ways_from([r for r, _g in ways], [g for _r, g in ways])
    net = nw.build_network(w, CFG["waterways"], CFG, None, "waterways")
    got, kept, _n, dropped = nw.only_featured(net, w, CFG["waterways"], CFG, None, "waterways", [], [], 5)
    assert got is net and kept is w and dropped == 0
