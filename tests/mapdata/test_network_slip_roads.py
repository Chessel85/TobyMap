"""Slip roads and motorway junctions in the network stage (P5-T13d, P5-T13e; NAV-5, DP293, DP295; design
docs/plan/p5-t1-design.md 2.1).

On made-up ways like the M27's junction 5 and the M4's junction 23A at Magor:

* a slip road (motorway_link, trunk_link) has the link flag "slip road" and its destinations, as its signs give
  them;
* a motorway junction's point gives the junction where the off-slip leaves its number and name;
* in the world pack, which holds only motorways and trunk roads, an off-slip and an on-slip that meet only at the
  junction's own road are not one link back to the motorway: each ends at a junction of kind "road left out", named
  by that road. Before P5-T13d each such pair was one link from the M4 back to the M4, so every junction of the M4
  in Wales had two M4 links side by side and no way off.
"""
from __future__ import annotations

import json

import numpy as np
import shapely

from mapdata.stages import network as nw
from mapdata.stages.osm_source import RawSamples

CFG = nw.load_settings()
ROADS = CFG["roads"]
WORLD = nw.settings_for({"network": {"roads": {"classes": {"road": ["motorway", "motorway_link", "trunk",
                                                                    "trunk_link"]},
                                               "left_out": {}, "cut_at_left_out_roads": True},
                                     "points_query": "n[railway=station], n[highway=motorway_junction]"}})
M = 1 / 111_320   # a metre in degrees of latitude


def _pt(x, y):
    return (-1.3 + x * M / 0.63, 51.0 + y * M)


def _way(n, pts, roads=ROADS, **tags):
    k, c = nw.classify(tags, roads)
    return {"id": f"osm:w{n}", "net": "roads", "kind": k, "class": c, **tags}, shapely.LineString([_pt(*p) for p in pts])


def _net(ways, roads=ROADS, cut_at=None):
    w = nw.ways_from([r for r, _g in ways], [g for _r, g in ways])
    return nw.build_network(w, roads, CFG, None, "roads", cut_at=cut_at)


def _at(net, x, y) -> int:
    lon, lat = _pt(x, y)
    hit = np.flatnonzero((net.junction_x == round(lon * nw.SCALE)) & (net.junction_y == round(lat * nw.SCALE)))
    assert len(hit) == 1, f"no junction at {x}, {y}"
    return int(hit[0])


def _junction_five():
    """The M27 eastbound, west to east; the off-slip leaves at 1000 metres to a roundabout's road at (1300, -200),
    the on-slip comes back from it to the M27 at 1600 metres."""
    motorway = dict(highway="motorway", ref="M27", oneway="yes")
    return [_way(1, [(0, 0), (1000, 0)], **motorway), _way(2, [(1000, 0), (1600, 0)], **motorway),
            _way(3, [(1600, 0), (3000, 0)], **motorway),
            _way(4, [(1000, 0), (1300, -200)], highway="motorway_link", ref="M27", oneway="yes",
                 destination="Eastleigh;Southampton Airport", **{"destination:ref": "A335"}),
            _way(5, [(1300, -200), (1600, 0)], highway="motorway_link", ref="M27", oneway="yes",
                 destination="Portsmouth"),
            _way(6, [(1300, -400), (1300, -200), (1300, 0)], highway="primary", ref="A335", name="Stoneham Way")]


def test_a_slip_road_has_its_flag_and_its_destinations():
    net = _net(_junction_five())
    off = next(k for k in range(net.links) if net.link_to[k] >= 0 and "Eastleigh" in net.names[net.link_to[k]])
    assert net.link_flags[off] & nw.SLIP
    assert net.names[net.link_to[off]] == "A335;Eastleigh;Southampton Airport"
    assert net.kinds[net.link_kind[off]] == "motorway"
    main = [k for k in range(net.links) if not net.link_flags[k] & nw.SLIP and net.names[net.link_ref[k]] == "M27"]
    assert len(main) == 3 and all(net.link_to[k] == -1 for k in main)


def test_two_slip_roads_to_different_places_are_not_one_link():
    """The off-slip and the on-slip meet end to end where no other road is read: they go to different places, so
    the point is a name change point between two links, not one link from the motorway back to it."""
    ways = [w for w in _junction_five() if w[0]["id"] != "osm:w6"]
    net = _net(ways)
    j = _at(net, 1300, -200)
    assert nw.JUNCTION_KINDS[net.junction_kind[j]] == "name change point"
    slips = [k for k in range(net.links) if net.link_flags[k] & nw.SLIP]
    assert len(slips) == 2


def test_a_motorway_junctions_point_gives_its_number_and_name():
    net, _report = nw.tidy(_net(_junction_five()), CFG)
    point = ({"id": "osm:n9", "net": "points", "highway": "motorway_junction", "ref": "5", "name": "Chilworth"},
             shapely.Point(*_pt(1000, 0)))
    net, given = nw.motorway_junctions(net, [point])
    assert given == 1
    j = _at(net, 1000, 0)
    assert net.names[net.junction_ref[j]] == "5" and net.names[net.junction_name[j]] == "Chilworth"
    assert int(np.count_nonzero(net.junction_ref >= 0)) == 1


def test_a_motorway_junctions_point_a_little_off_goes_to_the_nearest_junction_of_a_slip_road():
    net = _net(_junction_five())
    point = ({"id": "osm:n9", "net": "points", "highway": "motorway_junction", "ref": "5"},
             shapely.Point(*_pt(1010, 5)))
    net, given = nw.motorway_junctions(net, [point])
    assert given == 1 and net.names[net.junction_ref[_at(net, 1000, 0)]] == "5"
    far = ({"id": "osm:n8", "net": "points", "highway": "motorway_junction", "ref": "6"}, shapely.Point(*_pt(2500, 0)))
    assert nw.motorway_junctions(net, [far])[1] == 0


def _magor(tmp_path):
    """Junction 23A at Magor, as OpenStreetMap has it: the off-slip and the on-slip, both numbered M4 with no
    destination, meet at a point of the services' road, which the world pack does not read."""
    feats = []

    def add(n, kind, pts, **tags):
        geom = {"type": "LineString", "coordinates": [list(_pt(*p)) for p in pts]} if kind == "way" else \
            {"type": "Point", "coordinates": list(_pt(*pts))}
        feats.append({"type": "Feature", "geometry": geom, "properties": {"osm": f"{kind[0]}{n}", "kind": kind,
                                                                           "tags": tags}})
    motorway = dict(highway="motorway", ref="M4", oneway="yes")
    add(1, "way", [(0, 0), (1000, 0), (1400, 0), (3000, 0)], **motorway)
    add(2, "way", [(1000, 0), (1200, 100)], highway="motorway_link", ref="M4", oneway="yes")
    add(3, "way", [(1200, 100), (1400, 0)], highway="motorway_link", ref="M4", oneway="yes")
    add(4, "way", [(1200, 300), (1200, 100)], highway="service", name="Magor Services")
    add(5, "node", (1000, 0), highway="motorway_junction", ref="23A")
    path = tmp_path / "magor.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    return RawSamples(path)


def test_the_world_reads_where_a_slip_road_meets_a_road_it_leaves_out(tmp_path):
    got = list(nw.read(_magor(tmp_path), WORLD))
    left = [r for r, _g in got if "left_out" in r]
    assert [r["left_out"] for r in left] == ["Magor Services"]
    assert not any(r.get("highway") == "service" for r, _g in got)
    # Every road is read in a regional pack, so there is nothing to look for.
    assert not [r for r, _g in nw.read(_magor(tmp_path), CFG) if "left_out" in r]


def test_in_the_world_the_slip_roads_end_at_the_road_left_out_and_the_junction_has_its_number(tmp_path):
    got = list(nw.read(_magor(tmp_path), WORLD))
    ways = [(r, g) for r, g in got if r["net"] == "roads"]
    points = [(r, g) for r, g in got if r["net"] == "points"]
    cut_keys, roads = nw.left_out_points(points)
    before = _net(ways, WORLD["roads"])
    assert before.links == 4   # the two slip roads one link, from the M4 back to the M4, beside it
    net = _net(ways, WORLD["roads"], cut_at=cut_keys)
    net, _report = nw.tidy(net, WORLD)
    net, numbered = nw.motorway_junctions(net, points)
    net, marked = nw.mark_left_out(net, roads)
    assert numbered == 1 and marked == 1
    j = _at(net, 1200, 100)
    assert nw.JUNCTION_KINDS[net.junction_kind[j]] == "road left out"
    assert net.names[net.junction_name[j]] == "Magor Services"
    assert net.junction_count[j] == 2 and net.links == 5
    assert net.names[net.junction_ref[_at(net, 1000, 0)]] == "23A"


def test_a_slip_road_with_no_signs_of_its_own_takes_the_junctions_exit_to():
    ways = [w for w in _junction_five()]
    for r, _g in ways:
        r.pop("destination", None)
        r.pop("destination:ref", None)
    net = _net(ways)
    point = ({"id": "osm:n9", "net": "points", "highway": "motorway_junction", "ref": "5",
              "exit_to": "A335 Eastleigh"}, shapely.Point(*_pt(1000, 0)))
    net, _given = nw.motorway_junctions(net, [point])
    to = [net.names[net.link_to[k]] for k in range(net.links) if net.link_to[k] >= 0]
    assert to == ["A335 Eastleigh"]   # the off-slip only: the on-slip arrives there
