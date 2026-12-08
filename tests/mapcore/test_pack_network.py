"""The network part of a pack (P5-T1i, design docs/plan/p5-t1-design.md section 6; NAV-5, NAV-6, DMT-1, PLT-4).

The sample network of mapcore.packs.selfcheck, and made-up networks here, are cut into network records, written,
and read back. The regional test pack's network, built from the samples, is checked in
tests/mapdata/test_network.py.
"""
from __future__ import annotations

import io
import json

import numpy as np
import pytest

from mapcore.packs import coords, network, pack, selfcheck, tiles
from mapcore.packs.source import MemorySource


def _open(data: bytes) -> pack.Pack:
    return pack.Pack(MemorySource(data, "t.pack"), check_app=False)


def _plain_pack(network_part=None, manifest_change=None) -> bytes:
    out = io.BytesIO()
    w = pack.PackWriter(out)
    w.add_features(selfcheck.sample_features()[:2])
    if network_part is not None:
        network_part(w)
    w.finish({**selfcheck.MANIFEST, **(manifest_change or {})}, selfcheck.ATTRIBUTION, selfcheck.LAYERS)
    return out.getvalue()


def test_the_fast_varints_are_the_same_bytes_as_the_compact_coordinates():
    rng = np.random.default_rng(5)
    values = np.concatenate([[0, 1, 127, 128, 16383, 16384, 2 ** 32, 2 ** 63 - 1],
                             rng.integers(0, 2 ** 40, 500)]).astype(np.uint64)
    assert network.varints(values) == coords.varints(values)
    assert network.varints(np.zeros(0, np.uint64)) == b""


def test_shapes_are_the_same_bytes_as_lines_in_compact_coordinates():
    x = np.array([-600_000, -50_000, -50_000, 400_000, 1_000_000], np.int64)
    y = np.array([505_000_000, 505_000_000, 505_000_000, 505_050_000, 505_100_000], np.int64)
    lines = [np.stack([x[:2], y[:2]], 1) / 1e7, np.stack([x[2:], y[2:]], 1) / 1e7]
    assert network.encode_shapes(np.array([2, 3]), x, y) == coords.encode_lines(lines)


@pytest.mark.parametrize("lon, lat", [(-1.4, 50.9), (0.0, 0.0), (179.9999999, -89.9999999), (-180.0, 90.0)])
def test_a_junctions_pack_tile_is_the_grids(lon, lat):
    x, y = round(lon * 1e7), round(lat * 1e7)
    assert network.tile_of_units(x, y, 13) == tiles.tile_of(lon, lat, 13)


def test_a_junction_on_a_pack_tiles_edge_is_in_the_pack_tile_east_of_it_worked_out_in_whole_numbers():
    lon = -1.3623046875   # exactly the west edge of column 4065 at tile level 13
    x, y = network.tile_of_units(-13_623_047, 509_000_000, 13)
    assert x == 4064   # just west of the edge
    x, y = network.tile_of_units(round(lon * 1e7) + 1, 509_000_000, 13)
    assert x == 4065 and tiles.tile_box(13, x, y)[0] <= lon
    columns = network.tile_of_units(np.array([-13_623_047, -13_623_046]), np.array([0, 0]), 13)[0]
    assert columns.tolist() == [4064, 4065]


def test_the_sample_network_reads_back_in_every_way_the_selfcheck_asks():
    p = _open(selfcheck.build())
    assert selfcheck.check_network(p) == []
    head = p.network()
    assert head["version"] == 1 and head["tile_level"] == 13
    assert head["types"]["roads"]["junctions"] == 3 and head["types"]["roads"]["records"] == 5
    assert head["types"]["roads"]["kinds"] == ["residential", "primary"]


def test_cutting_a_network_twice_gives_the_same_records():
    columns, names, features = selfcheck.sample_network()
    assert list(network.split(columns, names, features)) == list(network.split(columns, names, features))


def test_a_pack_without_a_network_opens_and_has_none():
    p = _open(_plain_pack())
    assert not p.has_network and "network" not in p.manifest
    assert p.network() is None and p.network_types() == [] and p.network_tiles("roads") == []
    assert p.network_tile("roads", 4095, 6394) is None


def test_a_network_of_a_later_version_is_read_as_none():
    p = _open(_plain_pack(selfcheck.add_sample_network))
    assert p.has_network
    p.manifest["network"]["version"] = network.VERSION + 1   # as a later application would write it
    assert not p.has_network and p.network_tile("roads", 4095, 6394) is None


def test_a_missing_pack_tile_has_no_record():
    p = _open(selfcheck.build())
    assert p.network_tile("roads", 0, 0) is None
    assert p.network_tile("railways", 4095, 6394) is None


def test_records_read_are_kept_and_reading_one_again_reads_nothing():
    p = _open(selfcheck.build())
    x, y = p.network_tiles("roads")[0]
    first = p.network_tile("roads", x, y)
    reads = p.reads
    assert p.network_tile("roads", x, y) is first and p.reads == reads


def test_a_damaged_network_record_is_named_and_the_rest_still_reads():
    data = selfcheck.build()
    p = _open(data)
    (x, y), other = p.network_tiles("roads")[:2]
    key = network.tile_key("roads", x, y)
    damaged = bytearray(data)
    damaged[p.directory[key][0] + 3] ^= 0xFF
    q = _open(bytes(damaged))
    with pytest.raises(pack.DamagedRecord) as caught:
        q.network_tile("roads", x, y)
    assert caught.value.record == key
    assert q.network_tile("roads", *other) is not None


def test_a_record_that_does_not_hold_what_its_head_says_is_refused():
    columns, names, features = selfcheck.sample_network()
    _x, _y, data = next(network.split(columns, names, features))
    with pytest.raises(network.NetworkError):
        network.NetworkTile("roads", 0, 0, data[:-1])
    with pytest.raises(network.NetworkError):
        network.NetworkTile("roads", 0, 0, data + b"\0")


def test_the_writer_refuses_records_it_cannot_name_or_place():
    columns, names, features = selfcheck.sample_network()
    made = [("roads", x, y, d) for x, y, d in network.split(columns, names, features)]

    def head(types):
        return lambda: network.network_record(13, types)

    for records, about, words in [
        ([("a/b", 1, 1, b"")], {"a/b": {}}, "cannot name"),
        ([("roads", 2 ** 13, 0, made[0][3])], {"roads": {}}, "not in tile level"),
        (made, {}, "not in the network record"),
    ]:
        w = pack.PackWriter(io.BytesIO())
        w.add_features([])
        with pytest.raises(pack.PackWriteError, match=words):
            w.add_network(records, head(about))
    w = pack.PackWriter(io.BytesIO())
    with pytest.raises(pack.PackWriteError, match="sets network itself"):
        w.finish({**selfcheck.MANIFEST, "network": {"version": 1}}, selfcheck.ATTRIBUTION, selfcheck.LAYERS)


def _long_river(points: int = 400) -> tuple[dict, list[str], list[str]]:
    """One river running about 35 km east-south-east, with a bend at each point, from junction 1 to junction 2: many
    pack tiles passed, at a diagonal, and two stop points along it."""
    i4, u1 = np.int32, np.uint8
    t = np.linspace(0, 1, points)
    xs = np.rint(-15_000_000 + t * 4_000_000 + np.sin(t * 40) * 50_000).astype(np.int64)
    ys = np.rint(510_000_000 - t * 2_500_000).astype(np.int64)
    return ({"junction_x": np.array([xs[0], xs[-1]], i4), "junction_y": np.array([ys[0], ys[-1]], i4),
             "junction_kind": np.array([1, 8], u1), "junction_count": np.array([1, 1], i4),
             "junction_links": np.array([1, -1], i4), "junction_main": np.zeros(2, i4),
             "junction_water": np.array([-1, 1], i4),
             "link_start": np.array([1], i4), "link_end": np.array([2], i4), "link_name": np.array([0], i4),
             "link_ref": np.array([-1], i4), "link_kind": np.zeros(1, u1), "link_class": np.array([4], u1),
             "link_flags": np.array([8], u1), "link_feature": np.array([0], i4),
             "link_length_dm": np.array([450_000], np.uint32), "link_leave": np.array([1200], np.uint16),
             "link_arrive": np.array([1300], np.uint16), "link_partner": np.zeros(1, i4),
             "shape_count": np.array([points], i4), "shape_x": xs.astype(i4), "shape_y": ys.astype(i4),
             "way_count": np.array([1], i4), "way_ids": np.array([5], np.int64),
             "stop_link": np.array([1, 1], i4), "stop_along_dm": np.array([1000, 300_000], np.uint32),
             "stop_category": np.array([4, 6], u1), "stop_words": np.array([1, -1], i4),
             "stop_feature": np.array([-1, -1], i4), "stop_length_dm": np.array([120, 0], np.uint32),
             "link_left": np.full(1, -1, i4), "link_right": np.full(1, -1, i4)},
            ["River Test", "Long Road"], ["osm:w1", "osm:r2"])


def test_a_long_line_is_listed_in_every_pack_tile_it_crosses():
    import shapely

    columns, names, features = _long_river()
    level = 13
    records = {(x, y): network.NetworkTile("waterways", x, y, d)
               for x, y, d in network.split(columns, names, features, level)}
    start = network.tile_of_units(int(columns["junction_x"][0]), int(columns["junction_y"][0]), level)
    end = network.tile_of_units(int(columns["junction_x"][1]), int(columns["junction_y"][1]), level)
    line = shapely.LineString(np.stack([columns["shape_x"], columns["shape_y"]], 1) / 1e7)
    crossed = set()
    west, south, east, north = line.bounds
    x0, y0 = tiles.tile_of(west, south, level)
    x1, y1 = tiles.tile_of(east, north, level)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            if shapely.intersects(line, shapely.box(*tiles.tile_box(level, x, y))):
                crossed.add((x, y))
    assert len(crossed) > 15
    assert crossed <= set(records)   # each pack tile it crosses, none missed
    for key, t in records.items():
        if key in (start, end):
            assert t["link_number"].tolist() == [1] and t.junctions == 1
            assert t["stop_link"].tolist() == [1, 1]
            assert [t.name(int(i)) for i in t["stop_words"]] == ["Long Road", None]
            assert t.feature(int(t["junction_water"][0] if key == end else t["link_feature"][0])) == \
                ("osm:r2" if key == end else "osm:w1")
            assert np.array_equal(np.rint(t.shape_points()[0] * 1e7).astype(np.int64),
                                  np.stack([columns["shape_x"], columns["shape_y"]], 1))
        else:
            assert t.links == 0 and t["passing_link"].tolist() == [1]
            assert (int(t["passing_x"][0]), int(t["passing_y"][0])) == start
    # listed generously, but only near the line: no pack tile more than one away from one it crosses
    for x, y in records:
        assert any(abs(x - a) <= 1 and abs(y - b) <= 1 for a, b in crossed)


def test_an_empty_network_type_has_no_records():
    columns, names, features = selfcheck.sample_network()
    empty = {k: v[:0] for k, v in columns.items()}
    empty["junction_count"] = columns["junction_count"][:0]
    assert list(network.split(empty, [], [])) == []


def test_the_record_head_is_plain_json_with_its_columns():
    columns, names, features = selfcheck.sample_network()
    _x, _y, data = next(network.split(columns, names, features))
    size = int.from_bytes(data[:4], "little")
    head = json.loads(data[4:4 + size])
    assert [c[0] for c in head["columns"]] == [c[0] for c in network.ALL_COLUMNS]
    assert head["names"] == ["Ash Road"] and head["features"] == ["test:countries:1"]
