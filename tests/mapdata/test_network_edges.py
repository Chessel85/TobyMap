"""Joining across packs (P5-T1j, design docs/plan/p5-t1-design.md section 7; NAV-5, NAV-6, DMT-1).

A regional pack's network is cut to its coverage: each link that meets the coverage is kept as far as the junction at
each of its ends, and that junction, outside the coverage, is an edge point, at a real OpenStreetMap point, where the
core carries on in the pack beside it. The world pack reads its networks from the whole planet file, with its own
settings (DP287), and the dead ends of its borders and coast on the 180 degree line are edge points.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import shapely

from mapdata.pipeline.settings import load_pack
from mapdata.stages import coverage as coveragemod
from mapdata.stages import network as nw
from mapdata.stages import osm_source

CFG = nw.load_settings()
ROADS = CFG["roads"]
M = 1 / 111_320
X0, Y0 = -1.3, 51.0


def _x(metres: float) -> float:
    return X0 + metres * M / 0.63


def _way(n, pts, **tags):
    tags.setdefault("highway", "residential")
    k, c = nw.classify(tags, ROADS)
    return {"id": f"osm:w{n}", "net": "roads", "kind": k, "class": c, **tags}, \
        shapely.LineString([(_x(x), Y0 + y * M) for x, y in pts])


def _net(*ways) -> nw.Network:
    w = nw.ways_from([r for r, _g in ways], [g for _r, g in ways])
    return nw.build_network(w, ROADS, CFG)


def _box(west_m: float, east_m: float):
    """A coverage from west_m to east_m metres east of the made-up ways' origin, 500 metres north and south."""
    return shapely.box(_x(west_m), Y0 - 500 * M, _x(east_m), Y0 + 500 * M)


def _kind(net: nw.Network, j: int) -> str:
    return nw.JUNCTION_KINDS[net.junction_kind[j - 1]]


def _name(net: nw.Network, k: int) -> str:
    return net.names[net.link_name[k - 1]]


def _crossroads():
    """Hill Lane from 0 to 300 metres east, crossed by Cross Road at 200 metres."""
    return _net(_way(1, [(0, 0), (200, 0), (300, 0)], name="Hill Lane"),
                _way(2, [(200, -100), (200, 0), (200, 100)], name="Cross Road"))


# The cut, on made-up ways ---------------------------------------------------------------------------------------

def test_a_road_leaving_the_coverage_is_kept_to_the_first_junction_beyond_it_an_edge_point():
    net = _crossroads()
    assert net.links == 4
    cut, report = nw.cut_to_coverage(net, _box(-50, 150))
    assert cut.links == 1 and _name(cut, 1) == "Hill Lane"
    assert abs(cut.link_length_dm[0] / 10 - 200) < 1   # whole, as far as the junction
    start, end = int(cut.link_start[0]), int(cut.link_end[0])
    assert _kind(cut, start) == "dead end"
    assert _kind(cut, end) == "edge point"
    # The edge point is the real point the two roads share, 200 metres along.
    shared = nw.point_key(np.array([round(_x(200) * nw.SCALE)]), np.array([round(Y0 * nw.SCALE)]))
    assert nw.point_key(cut.junction_x[end - 1:end], cut.junction_y[end - 1:end]).tolist() == shared.tolist()
    assert cut.links_at(end) == [-1]
    assert cut.link_flags[0] & nw.OFF_COVERAGE
    assert report == {"edge_points": 1, "links_dropped_beyond_the_coverage": 3, "links_off_the_coverage": 1}


def test_a_link_inside_the_coverage_is_not_flagged_and_its_junctions_keep_their_kind():
    net = _crossroads()
    cut, report = nw.cut_to_coverage(net, _box(-50, 400))
    assert cut.links == net.links and report["edge_points"] == 0
    # Cross Road's two ends, 100 metres north and south, are inside: dead ends, not edge points.
    assert sorted(_kind(cut, j) for j in range(1, cut.junctions + 1)) == \
        ["dead end", "dead end", "dead end", "dead end", "junction"]
    assert not np.any(cut.link_flags & nw.OFF_COVERAGE)


def test_a_link_crossing_the_coverage_with_both_ends_outside_is_kept_with_two_edge_points():
    net = _net(_way(1, [(0, 0), (300, 0)], name="Hill Lane"))
    cut, report = nw.cut_to_coverage(net, _box(100, 200))
    assert cut.links == 1
    assert [_kind(cut, j) for j in (1, 2)] == ["edge point", "edge point"]
    assert report["edge_points"] == 2 and report["links_off_the_coverage"] == 1


def test_a_dead_end_beyond_the_coverage_is_an_edge_point_as_the_reading_may_have_stopped_there():
    net = _net(_way(1, [(0, 0), (300, 0)], name="Hill Lane"))
    cut, _report = nw.cut_to_coverage(net, _box(-50, 100))
    assert sorted(_kind(cut, j) for j in (1, 2)) == ["dead end", "edge point"]


def test_stop_points_and_partners_are_numbered_afresh_and_those_on_dropped_links_go():
    net = _crossroads()
    hill_west = next(k for k in range(1, net.links + 1)
                     if _name(net, k) == "Hill Lane" and net.link_length_dm[k - 1] > 1500)
    cross = [k for k in range(1, net.links + 1) if _name(net, k) == "Cross Road"]
    net.stop_link = np.array([cross[0], hill_west], dtype=np.int32)
    net.stop_along_dm = np.array([10, 20], dtype=np.uint32)
    net.stop_category = np.array([nw.BUS_STOP, nw.CROSSING], dtype=np.uint8)
    net.stop_words = np.array([-1, -1], dtype=np.int32)
    net.stop_feature = np.array([-1, -1], dtype=np.int32)
    net.stop_length_dm = np.zeros(2, dtype=np.uint32)
    net.link_partner = np.zeros(net.links, dtype=np.int32)
    net.link_partner[hill_west - 1] = cross[1]
    net.link_partner[cross[1] - 1] = hill_west
    cut, _report = nw.cut_to_coverage(net, _box(-50, 150))
    assert cut.stops == 1 and cut.stop_link.tolist() == [1] and cut.stop_category.tolist() == [nw.CROSSING]
    assert cut.link_partner.tolist() == [0]   # its partner was dropped


def test_the_report_lists_only_places_within_the_coverage():
    report = {"pairs": [{"at": [_x(0), Y0], "road": "A"}, {"at": [_x(300), Y0], "road": "B"}], "count": 2,
              "nested": {"merged_junctions": [{"at": [_x(300), Y0]}]}, "empty": []}
    got = nw.places_within(report, _box(-50, 150))
    assert [p["road"] for p in got["pairs"]] == ["A"] and got["count"] == 2
    assert got["nested"]["merged_junctions"] == [] and got["empty"] == []
    assert nw.places_within(report, None) is report


# The 180 degree line --------------------------------------------------------------------------------------------

def test_dead_ends_on_the_180_degree_line_are_edge_points_in_pairs_at_the_same_latitude():
    """Fiji-like: an island split at the line (AD-17); its border's dead ends on the line, on each side, are edge
    points, the core joining them as one point."""
    isle = ({"id": "isle", "layer": "countries", "name": "isle"},
            shapely.MultiPolygon([shapely.box(179.8, -17.0, 180.0, -16.8), shapely.box(-180.0, -17.0, -179.8, -16.8)]))
    net, _report = nw.borders([isle], [], CFG, None)
    assert np.count_nonzero(net.junction_kind == nw.DEAD_END) == 4
    out, report = nw.at_the_edge(net, None)
    edge = np.flatnonzero(out.junction_kind == nw.EDGE)
    assert report == {"edge_points": 4} and len(edge) == 4
    at = sorted(zip(out.junction_y[edge].tolist(), out.junction_x[edge].tolist()))
    assert [x for _y, x in at] in ([-180 * nw.SCALE, 180 * nw.SCALE] * 2, [180 * nw.SCALE, -180 * nw.SCALE] * 2)
    assert at[0][0] == at[1][0] and at[2][0] == at[3][0]


def test_a_dead_end_off_the_line_stays_a_dead_end_in_the_world():
    net = _net(_way(1, [(0, 0), (300, 0)], name="Hill Lane"))
    out, report = nw.at_the_edge(net, None)
    assert report == {"edge_points": 0} and np.all(out.junction_kind == nw.DEAD_END)


# The world pack's settings (DP287) ------------------------------------------------------------------------------

def _world_network_stage() -> dict:
    return next(s for s in load_pack("world").stages if s["stage"] == "network")


def test_the_pack_settings_go_over_network_yaml_part_by_part():
    cfg = nw.settings_for({"network": {"roads": {"left_out": {}}, "merge_m": 5}})
    assert cfg["roads"]["left_out"] == {} and cfg["roads"]["classes"] == CFG["roads"]["classes"]
    assert cfg["merge_m"] == 5 and cfg["pair_m"] == CFG["pair_m"]
    assert nw.settings_for({}) == CFG and nw.settings_for(None) == CFG


def test_the_world_reads_motorways_trunk_roads_main_lines_rivers_stations_and_motorway_junctions_only():
    cfg = nw.settings_for(_world_network_stage())
    assert nw.query_of(cfg) == ("w[highway=motorway,motorway_link,trunk,trunk_link], "
                                "w[railway=rail][!service][usage=main], w[waterway=river], n[railway=station], "
                                "n[highway=motorway_junction]")
    assert cfg["roads"]["cut_at_left_out_roads"] is True   # P5-T13d
    assert cfg["borders"]["layers"] == ["countries", "regions"]
    assert nw.networks_of({"highway": "trunk", "railway": "rail", "usage": "main"}, cfg) == \
        [("roads", "trunk", "road"), ("railways", "rail", "railway")]
    assert nw.networks_of({"railway": "rail", "usage": "branch"}, cfg) == []
    assert nw.networks_of({"highway": "primary"}, cfg) == []
    assert nw.networks_of({"waterway": "stream"}, cfg) == []
    # The stage comes before shown-from, and the writing stage stores the network at tile level 10.
    stages = [s["stage"] for s in load_pack("world").stages]
    assert stages.index("corrections") < stages.index("network") < stages.index("shown-from") < stages.index("write")
    write = next(s for s in load_pack("world").stages if s["stage"] == "write")
    assert write["network_tile_level"] == 10


def test_the_world_pack_settings_change_the_stages_fingerprint():
    assert nw.fingerprint_extra(_world_network_stage()) != nw.fingerprint_extra({"stage": "network"})


def test_a_pack_with_no_coverage_reads_the_whole_world_in_reading_boxes():
    boxes = osm_source.world_boxes(2)
    assert len(boxes) == 16
    assert shapely.equals(shapely.union_all([shapely.box(*b) for b in boxes]), shapely.box(-180, -90, 180, 90))
    assert boxes[0] == [-180.0, -90.0, -90.0, -45.0]


# The network test packs: Long Road from the west pack into the east --------------------------------------------

def _stage_folder(pack_path, kind_name):
    name = Path(pack_path).stem
    work = Path(pack_path).parents[2] / "working" / name
    return next(f for f in sorted(work.iterdir()) if f.name.split("-", 1)[1].startswith(f"{kind_name}-"))


def _coverage(pack_path):
    return coveragemod.load(_stage_folder(pack_path, "coverage")).shape


def _junction_at(net: nw.Network, x: int, y: int) -> int | None:
    hit = np.flatnonzero((net.junction_x == x) & (net.junction_y == y))
    return int(hit[0]) + 1 if len(hit) else None


def _long_road_edge(net: nw.Network) -> int:
    ends = [j for j in range(1, net.junctions + 1) if _kind(net, j) == "edge point"
            and any(_name(net, abs(s)) == "Long Road" for s in net.links_at(j))]
    assert len(ends) == 1
    return ends[0]


def test_every_link_of_a_regional_pack_meets_its_coverage_and_every_edge_point_is_outside_it(test_network_pack):
    folder, cov = _stage_folder(test_network_pack, "network"), _coverage(test_network_pack)
    report = json.loads((folder / nw.REPORT).read_text(encoding="utf-8"))
    for network_type in ("roads", "railways", "waterways"):
        net = nw.load_network(folder, network_type)
        lines = [shapely.LineString(net.shape(k)) for k in range(1, net.links + 1)]
        assert all(shapely.intersects(cov, line) for line in lines), network_type
        edge = np.flatnonzero(net.junction_kind == nw.EDGE)
        assert not np.any(shapely.covers(cov, shapely.points(net.junction_x[edge] / nw.SCALE,
                                                             net.junction_y[edge] / nw.SCALE)))
        off = [k for k in range(1, net.links + 1) if not shapely.covers(cov, lines[k - 1])]
        assert off == [k for k in range(1, net.links + 1) if net.link_flags[k - 1] & nw.OFF_COVERAGE]
        assert report[network_type]["counts"]["edge_points"] == len(edge)
    assert report["roads"]["counts"]["edge_points"] >= 1


def test_long_road_leaves_the_west_pack_at_an_edge_point_that_is_far_lanes_junction_in_the_east(
        test_network_pack, test_network_east_pack):
    west = nw.load_network(_stage_folder(test_network_pack, "network"), "roads")
    east = nw.load_network(_stage_folder(test_network_east_pack, "network"), "roads")
    j = _long_road_edge(west)
    there = _junction_at(east, int(west.junction_x[j - 1]), int(west.junction_y[j - 1]))
    assert there is not None and _kind(east, there) == "junction"
    assert {_name(east, abs(s)) for s in east.links_at(there)} == {"Long Road", "Far Lane"}
    assert shapely.covers(_coverage(test_network_east_pack),
                          shapely.Point(west.junction_x[j - 1] / nw.SCALE, west.junction_y[j - 1] / nw.SCALE))


def test_long_road_leaves_the_east_pack_at_an_edge_point_that_is_a_junction_in_the_west(test_network_pack,
                                                                                       test_network_east_pack):
    west = nw.load_network(_stage_folder(test_network_pack, "network"), "roads")
    east = nw.load_network(_stage_folder(test_network_east_pack, "network"), "roads")
    j = _long_road_edge(east)
    there = _junction_at(west, int(east.junction_x[j - 1]), int(east.junction_y[j - 1]))
    assert there is not None and _kind(west, there) != "edge point"
    assert "Long Road" in {_name(west, abs(s)) for s in west.links_at(there)}
    assert "Far Lane" not in {_name(west, k) for k in range(1, west.links + 1) if west.link_name[k - 1] >= 0}
