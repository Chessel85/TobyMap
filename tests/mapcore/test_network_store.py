"""The network in the store (P5-T2a; NAV-5, NAV-6, NFR-1, PLT-4; design docs/plan/p5-t1-design.md sections 6 and 7).

The made-up network town's two test packs, test-network and test-network-east, are read through the store: the
junctions with their links in order, the nearest point on a link, the next stop point or junction along a link, and
Long Road carrying on from one pack into the other at its edge points. Small made-up packs try the 180 degree line,
rule 2 of joining (the nearest link of the same feature), a link passing through pack tiles, and a pack with no
network.
"""
from __future__ import annotations

import io

import numpy as np
import pytest

from mapcore.packs import network as packnet
from mapcore.packs import pack, selfcheck
from mapcore.packs.source import MemorySource
from mapcore.store.network import JunctionId, Networks
from mapcore.store.store import Store

S = packnet.SCALE


# The network town ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def town(test_network_pack, test_network_east_pack):
    west = pack.Pack(test_network_pack, check_app=False)
    east = pack.Pack(test_network_east_pack, check_app=False)
    store = Store([west, east])
    yield store, store.packs.index(west), store.packs.index(east)
    store.close()


def _links(store: Store, p: int, network_type: str = "roads"):
    """Every link of a pack's network type, read from each of its records."""
    nets = store.network
    out = {}
    for x, y in store.packs[p].network_tiles(network_type):
        rec = nets._record(p, network_type, x, y)
        for number in rec.links.tolist():
            if number not in out:
                out[number] = nets.link_near(p, network_type, number, x, y)
    return list(out.values())


def _named(store, p, name):
    return [k for k in _links(store, p) if k.name == name]


def _junction_of(store, p, *names):
    """The junction where links of all the names meet."""
    nets = store.network
    for k in _links(store, p):
        for jid in (k.start, k.end):
            j = nets.junction(jid)
            if j is not None and set(names) <= {e.link.name for e in j.ends}:
                return j
    raise AssertionError(f"no junction of {names}")


def test_the_store_has_the_packs_networks(town):
    store, west, east = town
    assert store.network.any
    assert "roads" in store.network.types_at(*_named(store, west, "Ash Road")[0].point_at(10))


def test_the_three_road_junction_lists_its_links_clockwise_with_the_bearings_they_leave_at(town):
    store, west, _east = town
    j = _junction_of(store, west, "Ash Road", "Beech Road", "Cedar Road")
    assert j.kind == "junction" and len(j.ends) == 3
    bearings = [e.bearing for e in j.ends]
    turns = [(bearings[(i + 1) % 3] - bearings[i]) % 360 for i in range(3)]
    assert abs(sum(turns) - 360) < 1e-6   # clockwise all the way round, once
    for e in j.ends:
        # Each link leaves along its shape, and its far junction lists it back.
        first = e.link.bearing_at(0 if e.at_start else e.link.length_m, e.at_start)
        assert abs((first - e.bearing + 180) % 360 - 180) < 20
        far = store.network.junction(e.far)
        assert any(f.link.id.number == e.link.id.number for f in far.ends)


def test_a_dead_end_has_one_link_and_a_loop_is_listed_twice_at_its_junction(town):
    store, west, _east = town
    ash = _named(store, west, "Ash Road")[0]
    ends = [store.network.junction(ash.start), store.network.junction(ash.end)]
    assert sorted(j.kind for j in ends)[0] == "dead end"
    loop = next(k for k in _named(store, west, "Loop Road") if k.is_loop)
    j = store.network.junction(loop.start)
    assert sorted(e.at_start for e in j.ends if e.link.id.number == loop.id.number) == [False, True]


def test_the_nearest_point_on_a_link_and_how_far_along_it_is(town):
    store, west, _east = town
    ash = _named(store, west, "Ash Road")[0]
    lat, lon = ash.point_at(100)
    on = store.network.nearest(lat, lon, "roads")
    assert on.link.id == ash.id and abs(on.along_m - 100) < 0.5 and on.away_m < 0.5
    # 20 metres north of it, it is still the nearest, 20 metres away
    on = store.network.nearest(lat + 20 / 111_133, lon, "roads")
    assert on.link.name == "Ash Road" and 15 < on.away_m < 25
    assert store.network.nearest(lat + 20 / 111_133, lon, "roads", within_m=10) is None
    assert store.network.nearest(lat, lon, "roads", classes=["path"]) is None or \
        store.network.nearest(lat, lon, "roads", classes=["path"]).link.link_class == "path"


def test_a_links_length_along_its_shape_is_its_stored_length(town):
    store, west, _east = town
    for k in _links(store, west):
        assert abs(k.along[-1] - k.length_m) < 0.01
        lat, lon = k.point_at(k.length_m)
        assert (round(lon * S), round(lat * S)) == (round(k.shape[-1, 0] * S), round(k.shape[-1, 1] * S))
        along, away = k.locate(*k.point_at(k.length_m / 3))
        assert abs(along - k.length_m / 3) < 0.5 and away < 0.5
        piece = k.piece(k.length_m, 0)
        assert np.allclose(piece[0], k.point_at(k.length_m)) and np.allclose(piece[-1], k.point_at(0))


def test_travel_stops_at_the_next_stop_point_asked_for_else_at_the_junction(town):
    store, west, _east = town
    k = next(k for k in _links(store, west) if k.stops)
    every = {s.category for s in k.stops}
    nets = store.network
    ahead = nets.next_along(k, 0.0, True, stops=every)
    assert ahead.stop == k.stops[0] and ahead.distance_m == pytest.approx(k.stops[0].along_m)
    back = nets.next_along(k, k.length_m, False, stops=every)
    assert back.stop == k.stops[-1]
    # Stopping off: the junction at the end
    plain = nets.next_along(k, 0.0, True)
    assert plain.stop is None and plain.junction == k.end and plain.distance_m == pytest.approx(k.length_m)
    assert nets.next_along(k, k.length_m, False).junction == k.start
    # From a stop point, the next one on, not itself
    on = nets.next_along(k, k.stops[0].along_m, True, stops=every)
    assert on.stop != k.stops[0]


def _edge_of_long_road(store, p):
    nets = store.network
    for k in _named(store, p, "Long Road"):
        for jid in (k.start, k.end):
            j = nets.junction(jid)
            if j.kind == "edge point":
                return j, k
    raise AssertionError("no edge point on Long Road")


def test_long_road_carries_on_from_the_west_pack_into_the_east_at_far_lanes_junction(town):
    store, west, east = town
    edge, came = _edge_of_long_road(store, west)
    joined = store.network.join(edge, came)
    assert joined is not None and joined.junction is not None
    there = joined.junction
    assert there.id.pack == east and there.units == edge.units and there.kind == "junction"
    assert {e.link.name for e in there.ends} == {"Long Road", "Far Lane"}


def test_long_road_carries_on_from_the_east_pack_back_into_the_west(town):
    store, west, east = town
    edge, came = _edge_of_long_road(store, east)
    joined = store.network.join(edge, came)
    assert joined.junction.id.pack == west and joined.junction.kind != "edge point"
    assert "Long Road" in {e.link.name for e in joined.junction.ends}


def test_a_junction_inside_its_own_packs_coverage_stays_in_it(town):
    store, west, _east = town
    j = _junction_of(store, west, "Ash Road", "Beech Road", "Cedar Road")
    assert store.network.join(j) is None


# Made-up packs ---------------------------------------------------------------------------------------------------

def _columns(junctions, links, stops=()):
    """A network type's columns, as the network stage saves them. junctions: (x, y, kind, [signed links]);
    links: (start, end, name, feature, [(x, y), ...]); stops: (link, along_dm, category)."""
    i4, u1 = np.int32, np.uint8
    nl = len(links)
    shapes = [pts for *_r, pts in links]
    return {
        "junction_x": np.array([j[0] for j in junctions], i4), "junction_y": np.array([j[1] for j in junctions], i4),
        "junction_kind": np.array([j[2] for j in junctions], u1),
        "junction_count": np.array([len(j[3]) for j in junctions], i4),
        "junction_links": np.array([s for j in junctions for s in j[3]], i4),
        "junction_main": np.zeros(len(junctions), i4), "junction_water": np.full(len(junctions), -1, i4),
        "link_start": np.array([k[0] for k in links], i4), "link_end": np.array([k[1] for k in links], i4),
        "link_name": np.array([k[2] for k in links], i4), "link_ref": np.full(nl, -1, i4),
        "link_kind": np.zeros(nl, u1), "link_class": np.zeros(nl, u1), "link_flags": np.zeros(nl, u1),
        "link_feature": np.array([k[3] for k in links], i4), "link_partner": np.zeros(nl, i4),
        "link_length_dm": np.array([round(_metres(p) * 10) for p in shapes], np.uint32),
        "link_leave": np.full(nl, 900, np.uint16), "link_arrive": np.full(nl, 900, np.uint16),
        "link_left": np.full(nl, -1, i4), "link_right": np.full(nl, -1, i4),
        "shape_count": np.array([len(p) for p in shapes], i4),
        "shape_x": np.array([x for p in shapes for x, _y in p], i4),
        "shape_y": np.array([y for p in shapes for _x, y in p], i4),
        "stop_link": np.array([s[0] for s in stops], i4), "stop_along_dm": np.array([s[1] for s in stops], np.uint32),
        "stop_category": np.array([s[2] for s in stops], u1), "stop_words": np.full(len(stops), -1, i4),
        "stop_feature": np.full(len(stops), -1, i4), "stop_length_dm": np.zeros(len(stops), np.uint32),
    }


def _metres(points) -> float:
    from mapcore.geo import geodesy

    return sum(geodesy.distance_m(a[1] / S, a[0] / S, b[1] / S, b[0] / S) for a, b in zip(points, points[1:]))


HEAD = {"kinds": ["primary"], "classes": ["road"], "junction_kinds": list(
            ("junction", "dead end", "name change point", "edge point")),
        "stop_categories": ["bus stop"], "flags": {"one way forwards": 1}}


def _pack(columns, names, features, coverage=None, level=13) -> pack.Pack:
    out = io.BytesIO()
    w = pack.PackWriter(out)
    w.add_features(selfcheck.sample_features()[:2])
    made = [("roads", x, y, data) for x, y, data in packnet.split(columns, names, features, level)]
    w.add_network(made, lambda: packnet.network_record(level, {"roads": packnet.about(
        "roads", {**HEAD, "junctions": len(columns["junction_x"]), "links": len(columns["link_start"])},
        len(made))}))
    manifest = dict(selfcheck.MANIFEST)
    if coverage is not None:
        manifest["coverage"] = coverage
    w.finish(manifest, selfcheck.ATTRIBUTION, selfcheck.LAYERS)
    return pack.Pack(MemorySource(out.getvalue(), "t.pack"), check_app=False)


def test_edge_points_on_the_180_degree_line_are_one_point():
    y = -170_000_000
    cols = _columns([(1_799_000_000, y, 1, [1]), (1_800_000_000, y, 3, [-1]),
                     (-1_800_000_000, y, 3, [2]), (-1_799_000_000, y, 1, [-2])],
                    [(1, 2, 0, -1, [(1_799_000_000, y), (1_800_000_000, y)]),
                     (3, 4, 0, -1, [(-1_800_000_000, y), (-1_799_000_000, y)])])
    store = Store([_pack(cols, ["Coast Road"], [])])
    nets = store.network
    east = nets.junction_at(0, "roads", 1_800_000_000, y)
    assert east.kind == "edge point"
    joined = nets.join(east, east.ends[0].link)
    assert joined.junction.units == (-1_800_000_000, y)
    assert [e.link.name for e in joined.junction.ends] == ["Coast Road"]


def _rule_two_packs(feature_of_world: int, name_of_world: int):
    """A regional pack whose coverage is one pack tile at tile level 14, with Hill Road running east out of it to an
    edge point; and a world pack whose road passes 3 metres north of that edge point, without a junction there."""
    lon0, lat0 = -1.30, 51.00
    x14 = int((lon0 + 180) / 360 * 2 ** 14)
    y14 = int((lat0 + 90) / 180 * 2 ** 14)
    west, south = x14 * 360 / 2 ** 14 - 180, y14 * 180 / 2 ** 14 - 90
    east_edge = (x14 + 1) * 360 / 2 ** 14 - 180
    a = (round((west + 0.002) * S), round((south + 0.002) * S))
    e = (round((east_edge + 0.002) * S), a[1])   # about 140 metres beyond the coverage
    region = _pack(_columns([(*a, 1, [1]), (*e, 3, [-1])], [(1, 2, 0, 0, [a, e])]),
                   ["Hill Road"], ["test:countries:1"],
                   coverage={"kind": "region", "tile_level": 14, "tiles": [f"14/{x14}/{y14}"], "layers": [],
                             "draw_below_km": 250})
    north = round(3 / 111_133 * S)
    w0, w1 = (a[0] - 10_000, a[1] + north), (e[0] + 20_000, a[1] + north)
    world = _pack(_columns([(*w0, 1, [1]), (*w1, 1, [-1])], [(1, 2, name_of_world, feature_of_world, [w0, w1])]),
                  ["Hill Road", "Other Road"], ["test:countries:1", "test:regions:1"])
    store = Store([world, region])
    return store, store.packs.index(region), store.packs.index(world), e


def test_rule_two_carries_on_along_the_same_feature_within_10_metres_away_from_the_coverage():
    store, region, world, e = _rule_two_packs(0, 1)
    nets = store.network
    edge = nets.junction_at(region, "roads", *e)
    assert edge.kind == "edge point"
    joined = nets.join(edge, edge.ends[0].link)
    assert joined.junction is None and joined.on.link.id.pack == world
    assert 2 < joined.on.away_m < 4 and joined.forwards   # eastwards, away from the coverage


def test_rule_two_uses_the_same_name_where_the_feature_differs_and_nothing_where_neither_agrees():
    store, region, _world, e = _rule_two_packs(1, 0)
    edge = store.network.junction_at(region, "roads", *e)
    assert store.network.join(edge, edge.ends[0].link).on is not None
    store, region, _world, e = _rule_two_packs(1, 1)
    edge = store.network.junction_at(region, "roads", *e)
    assert store.network.join(edge, edge.ends[0].link) is None


def test_a_link_passing_through_pack_tiles_is_found_there():
    """The self-check's A1 runs east through two pack tiles with neither of its ends in them."""
    columns, names, features = selfcheck.sample_network()
    out = io.BytesIO()
    w = pack.PackWriter(out)
    w.add_features(selfcheck.sample_features()[:2])
    selfcheck.add_sample_network(w)
    w.finish(selfcheck.MANIFEST, selfcheck.ATTRIBUTION, selfcheck.LAYERS)
    store = Store([pack.Pack(MemorySource(out.getvalue(), "t.pack"), check_app=False)])
    on = store.network.nearest(50.5049, 0.04, "roads")
    assert on is not None and on.link.ref == "A1" and on.away_m < 50
    (x, y) = packnet.tile_of_units(400_000, 505_050_000, 13)
    assert store.packs[0].network_tile("roads", x, y).links == 0   # found from the passing links alone
    stop = store.network.next_along(on.link, 0.0, True, stops={"bus stop"}).stop
    assert stop.along_m == 400.0 and stop.words == "Market Square (Stop A)"
    assert store.network.junction(JunctionId(0, "roads", 99, x, y)) is None


def test_a_pack_with_no_network_answers_nothing():
    out = io.BytesIO()
    w = pack.PackWriter(out)
    w.add_features(selfcheck.sample_features()[:2])
    w.finish(selfcheck.MANIFEST, selfcheck.ATTRIBUTION, selfcheck.LAYERS)
    store = Store([pack.Pack(MemorySource(out.getvalue(), "t.pack"), check_app=False)])
    assert not store.network.any and store.network.types_at(50.5, 0.0) == []
    assert store.network.nearest(50.5, 0.0, "roads") is None
    assert isinstance(store.network, Networks)
