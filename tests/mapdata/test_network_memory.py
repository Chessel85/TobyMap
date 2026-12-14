"""The network stage kinder to memory (P5-T1la): each new way of holding or reading the data gives exactly what the
way it replaces gave, so the networks made stay the same, byte for byte (DMT-1)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import shapely

from mapdata.pipeline import features
from mapdata.stages import network as nw
from mapdata.stages.osm_source import RawSamples

REPO = Path(__file__).resolve().parents[2]
SAMPLES = REPO / "tests" / "samples"
CFG = nw.load_settings()


@pytest.fixture(scope="module")
def real():
    got = list(nw.read(RawSamples(SAMPLES / "osm-raw"), CFG))
    return [r for r, _g in got], [g for _r, g in got]


@pytest.fixture()
def read_folder(real, tmp_path):
    """The real samples saved as three reading boxes, as the reading process saves them."""
    records, geoms = real
    thirds = np.array_split(np.arange(len(records)), 3)
    for n, part in enumerate(thirds):
        folder = tmp_path / f"box-{n:04d}"
        folder.mkdir()
        features.save(folder, [records[i] for i in part], [geoms[i] for i in part])
    return tmp_path


def _same_network(a: nw.Network, b: nw.Network) -> None:
    for key in nw.COLUMNS:
        x, y = getattr(a, key), getattr(b, key)
        assert x.dtype == y.dtype and np.array_equal(x, y), key
    assert (a.names, a.kinds, a.feature_ids, a.rings) == (b.names, b.kinds, b.feature_ids, b.rings)


def test_the_reading_boxes_as_columns_are_the_ways_as_records(real, read_folder):
    records, geoms = real
    by_type, points = nw.load_read(read_folder)
    assert len(points) == sum(1 for r in records if r["net"] == "points")
    for t in nw.NETWORK_TYPES:
        old = nw.ways_from([r for r in records if r["net"] == t], [g for r, g in zip(records, geoms) if r["net"] == t])
        new = by_type[t]
        assert len(old.ids) > 0
        assert np.array_equal(old.ids, new.ids)
        assert np.array_equal(old.offsets, new.offsets)
        assert np.array_equal(old.x, new.x) and np.array_equal(old.y, new.y)
        assert new.x.dtype == np.int32
        assert [{k: v for k, v in r.items() if k != "id"} for r in old.tags] == new.tags


def test_ways_with_the_same_tags_share_one_dictionary(read_folder):
    roads = nw.load_read(read_folder)[0]["roads"]
    assert len({id(t) for t in roads.tags}) < len(roads.tags)
    assert all("id" not in t for t in roads.tags)


def test_the_networks_from_the_columns_are_the_same(real, read_folder):
    records, geoms = real
    by_type, _points = nw.load_read(read_folder)
    for t in nw.NETWORK_TYPES:
        old = nw.ways_from([r for r in records if r["net"] == t], [g for r, g in zip(records, geoms) if r["net"] == t])
        _same_network(nw.build_network(old, CFG[t], CFG, None, t), nw.build_network(by_type[t], CFG[t], CFG, None, t))


def test_shapes_simplified_a_block_at_a_time_are_the_same(real, monkeypatch):
    records, geoms = real
    ways = nw.ways_from([r for r in records if r["net"] == "roads"],
                        [g for r, g in zip(records, geoms) if r["net"] == "roads"])
    whole = nw.build_network(ways, CFG["roads"], CFG)
    monkeypatch.setattr(nw, "CHUNK", 64)   # blocks of 16 points of simplifying, 8 segments, 63 steps
    _same_network(whole, nw.build_network(ways, CFG["roads"], CFG))


def _segments(*chain_ends):
    """joined for segments numbered 0 up, each pair (a, side a, b, side b) joined both ways."""
    n = 1 + max(max(a, b) for a, _sa, b, _sb in chain_ends)
    joined = np.full(2 * n, -1, dtype=np.int64)
    for a, sa, b, sb in chain_ends:
        joined[2 * a + sa] = 2 * b + sb
        joined[2 * b + sb] = 2 * a + sa
    return n, joined


def test_chains_run_from_their_lowest_segment_forwards():
    # 2's end to 0's end, 0's start to 1's start: one chain 2, 0 reversed, 1; turned so 0 runs forwards.
    n, joined = _segments((2, 1, 0, 1), (0, 0, 1, 0))
    seg, rev, starts, ring = nw._chains(n, joined)
    assert seg.tolist() == [1, 0, 2] and rev.tolist() == [True, False, True]
    assert starts.tolist() == [0] and ring.tolist() == [False]


def test_a_ring_starts_at_its_lowest_segment_and_lone_segments_are_chains():
    # 1 -> 3 -> 1 round; 0 and 2 alone.
    n, joined = _segments((1, 1, 3, 0), (3, 1, 1, 0))
    seg, rev, starts, ring = nw._chains(n, joined)
    assert seg.tolist() == [0, 1, 3, 2] and not rev.any()
    assert starts.tolist() == [0, 1, 3] and ring.tolist() == [False, True, False]


@pytest.mark.parametrize("chars", [1, 7, 1 << 24])
def test_a_json_file_read_a_chunk_at_a_time_is_the_same(tmp_path, monkeypatch, chars):
    monkeypatch.setattr(nw._JsonStream, "CHARS", chars)
    data = {"about": "Ein Fluss über den Weg, \"quoted\" [not an array] {nor an object}",
            "records": [{"id": "osm:w1", "name": "Rue de l'Église", "facts": {"id": "x", "layer": "y"},
                         "aliases": ["a", "b"], "n": 1.5e-3}, {"id": "osm:w2", "list": [[1, 2], []]}, {}],
            "empty": [], "ways": {"osm:w1": [1, 2], "osm:w2": []}, "shapes": [[0, 10], [10, 22], [32, 1]]}
    for indent, seps in ((0, None), (None, (",", ":")), (1, None)):
        path = tmp_path / "f.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=indent, separators=seps), encoding="utf-8")
        assert list(nw.json_items(path, "records")) == data["records"]
        assert list(nw.json_items(path, "shapes")) == data["shapes"]
        assert list(nw.json_items(path, "empty")) == []
        assert dict(nw.json_items(path, "ways")) == data["ways"]
        assert list(nw.json_items(path, "missing")) == []


@pytest.fixture()
def stage_folder(tmp_path):
    records = [{"id": "a", "layer": "roads", "name": "A Road", "aliases": ["old:a", "shared"]},
               {"id": "b", "layer": "rivers", "name": "River B", "aliases": ["shared"], "facts": {"id": "c", "layer": "roads"}},
               {"id": "c", "layer": "roads"},
               {"id": "a", "layer": "counties", "name": "A again"}]
    geoms = [shapely.LineString([(0, 0), (1, 1)]), shapely.LineString([(1, 0), (2, 2)]), shapely.Point(3, 3),
             shapely.Point(4, 4)]
    features.save(tmp_path, records, geoms)
    return tmp_path


def test_layers_read_a_record_at_a_time_are_the_same(stage_folder):
    for layers in ({"roads"}, {"rivers", "counties"}, set(), {"none"}):
        old_r, old_g = features.load_layers(stage_folder, layers)
        new_r, new_g = nw.load_layers(stage_folder, layers)
        assert old_r == new_r
        assert [g.wkt for g in old_g] == [g.wkt for g in new_g]


def test_the_feature_lists_for_the_identifiers_looked_up(stage_folder):
    all_of, all_names = nw.feature_lists(stage_folder)
    data = json.loads((stage_folder / "features.json").read_text(encoding="utf-8"))
    old_of = {a: r["id"] for r in data["records"] for a in r.get("aliases") or []}
    old_of.update({r["id"]: r["id"] for r in data["records"]})
    assert all_of == old_of
    assert all_names == {r["id"]: r.get("name") or "" for r in data["records"]}
    for wanted in ({"shared"}, {"old:a", "c"}, {"nothing"}, {"a"}):
        of, names = nw.feature_lists(stage_folder, wanted)
        assert of == {k: v for k, v in old_of.items() if k in wanted}
        for k in wanted:
            fid = old_of.get(k, k)
            assert names.get(fid, "") == all_names.get(fid, "")


def test_way_features_keep_the_last_given():
    wf = nw.WayFeatures.of({5: "x", 3: "y", 9: "x"})
    assert [wf.get(w) for w in (3, 5, 9, 4)] == ["y", "x", "x", None]
    assert wf.of_ways(np.array([9, 4, 3])).tolist() == [wf.feature_ids.index("x"), -1, wf.feature_ids.index("y")]
    twice = nw.WayFeatures(np.array([7, 2, 7]), np.array([0, 1, 1]), ["first", "second"])
    assert twice.get(7) == "second" and twice.get(2) == "second" and len(twice) == 2
    assert nw.WayFeatures.of(None).of_ways(np.array([1])).tolist() == [-1]
