"""The network part of a built pack (P5-T1i, design docs/plan/p5-t1-design.md sections 6 and 9.3; NAV-5, NAV-6,
DMT-1, PLT-4).

The network test packs (test-network and test-network-east, the made-up network town) and the regional test pack
are built from the samples; what the network stage saved is read back from each pack's network records, every
junction, link, stop point and shape, and compared.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from mapcore.packs import network as packnet
from mapcore.packs.pack import Pack
from mapdata.stages import network as nw

JUNCTION = [k for k, _ in packnet.JUNCTION_COLUMNS if k != "junction_number"]
LINK = [k for k, _ in packnet.LINK_COLUMNS if k not in ("link_number", "shapes")]
STOP = [k for k, _ in packnet.STOP_COLUMNS]
NAMED = {"link_name", "link_ref", "stop_words"}
FEATURED = {"junction_water", "link_feature", "link_left", "link_right", "stop_feature"}


def _stage_folder(pack_path, kind_name):
    name = Path(pack_path).stem
    work = Path(pack_path).parents[2] / "working" / name
    return next(f for f in sorted(work.iterdir()) if f.name.split("-", 1)[1].startswith(f"{kind_name}-"))


def _words(t: packnet.NetworkTile, key: str, values: np.ndarray) -> list:
    if key in NAMED:
        return [t.name(int(v)) for v in values]
    if key in FEATURED:
        return [t.feature(int(v)) for v in values]
    return values.tolist()


def _saved_words(head: dict, key: str, values: np.ndarray, in_pack: set[str]) -> list:
    if key in NAMED:
        return [head["names"][v] if v >= 0 else None for v in values.tolist()]
    if key in FEATURED:
        out = [head["feature_ids"][v] if v >= 0 else None for v in values.tolist()]
        return [f if f in in_pack else None for f in out]
    return values.tolist()


def _read_back(p: Pack, network_type: str) -> tuple[dict, dict, dict, dict]:
    """Every junction, link (with its shape in whole ten-millionths) and stop point of a network type, by number,
    from the pack's records; links and stop points from each record they are in, checked to agree."""
    junctions, links, stops, passing = {}, {}, {}, {}
    for x, y in p.network_tiles(network_type):
        t = p.network_tile(network_type, x, y)
        assert t.x == x and t.y == y
        for i, j in enumerate(t["junction_number"].tolist()):
            assert j not in junctions, f"junction {j} is stored twice"
            assert packnet.tile_of_units(int(t["junction_x"][i]), int(t["junction_y"][i]),
                                         p.network()["tile_level"]) == (x, y)
            row = {k: _words(t, k, t[k][i:i + 1])[0] for k in JUNCTION if k not in ("junction_count", "junction_links")}
            row["links"] = t.links_at(i)
            junctions[j] = row
        pts, offsets = t.shape_points()
        for i, k in enumerate(t["link_number"].tolist()):
            row = {c: _words(t, c, t[c][i:i + 1])[0] for c in LINK}
            row["shape"] = np.rint(pts[offsets[i]:offsets[i + 1]] * 1e7).astype(np.int64).tolist()
            row["stops"] = [tuple(_words(t, c, t[c][s:s + 1])[0] for c in STOP)
                            for s in np.flatnonzero(t["stop_link"] == k).tolist()]
            if k in links:
                assert links[k] == row, f"link {k} differs between the records it is in"
            links[k] = row
        for k, px, py in zip(t["passing_link"].tolist(), t["passing_x"].tolist(), t["passing_y"].tolist()):
            passing.setdefault(k, set()).add((x, y, px, py))
    for k, row in links.items():
        for s in row["stops"]:
            stops.setdefault(k, []).append(s)
    return junctions, links, stops, passing


def _check_round_trip(pack_path) -> dict[str, int]:
    """Each network type the stage saved, read back from the pack exactly. Returns the links of each."""
    p = Pack(pack_path, check_app=False)
    assert p.has_network and "roads" in p.manifest["network"]["types"]
    folder = _stage_folder(pack_path, "network")
    in_pack = {p.feature(n)["id"] for n in range(p.feature_count)}
    saved_types = sorted(f.name[len("network-"):-len(".json")] for f in folder.glob("network-*.json")
                         if f.name != "network-points.json")
    assert sorted(p.network_types()) == saved_types
    counted = {}
    for network_type in saved_types:
        head, cols = nw.load_columns(folder, f"network-{network_type}")
        about = p.network()["types"][network_type]
        assert (about["junctions"], about["links"], about["stop_points"]) == \
            (head["junctions"], head["links"], head["stop_points"])
        assert about["kinds"] == head["kinds"] and about["junction_kinds"] == head["junction_kinds"]
        assert about["records"] == len(p.network_tiles(network_type))
        junctions, links, stops, passing = _read_back(p, network_type)
        assert sorted(junctions) == list(range(1, head["junctions"] + 1))
        assert sorted(links) == list(range(1, head["links"] + 1))
        j_off = packnet._offsets(cols["junction_count"])
        for j, row in junctions.items():
            for k in row:
                if k == "links":
                    assert row[k] == cols["junction_links"][j_off[j - 1]:j_off[j]].tolist()
                else:
                    assert row[k] == _saved_words(head, k, cols[k][j - 1:j], in_pack)[0], (network_type, j, k)
        s_off = packnet._offsets(cols["shape_count"])
        for k, row in links.items():
            for c in LINK:
                assert row[c] == _saved_words(head, c, cols[c][k - 1:k], in_pack)[0], (network_type, k, c)
            assert row["shape"] == np.stack([cols["shape_x"], cols["shape_y"]], 1)[s_off[k - 1]:s_off[k]].tolist()
        saved_stops = {}
        for s in range(head["stop_points"]):
            k = int(cols["stop_link"][s])
            saved_stops.setdefault(k, []).append(tuple(_saved_words(head, c, cols[c][s:s + 1], in_pack)[0]
                                                       for c in STOP))
        assert stops == saved_stops
        for k, places in passing.items():   # a passing link points to the pack tile its start is stored in
            for _x, _y, px, py in places:
                assert (px, py) in p.network_tiles(network_type)
                t = p.network_tile(network_type, px, py)
                assert k in t["link_number"].tolist() and links[k]["link_start"] in t["junction_number"].tolist()
        counted[network_type] = head["links"]
    return counted


def test_the_network_test_pack_holds_every_junction_link_and_stop_point_the_stage_made(test_network_pack):
    counted = _check_round_trip(test_network_pack)
    assert counted["roads"] > 30 and counted["railways"] >= 1 and counted["waterways"] >= 3


def test_the_east_network_test_pack_holds_its_network_too(test_network_east_pack):
    counted = _check_round_trip(test_network_east_pack)
    assert counted["roads"] > 0


def test_the_regional_test_pack_holds_its_network(test_region_pack):
    counted = _check_round_trip(test_region_pack)
    assert counted["roads"] > 1000 and counted["waterways"] > 100


def test_long_road_runs_from_the_west_pack_into_the_east_where_far_lane_meets_it(test_network_pack,
                                                                                    test_network_east_pack):
    west, east = Pack(test_network_pack, check_app=False), Pack(test_network_east_pack, check_app=False)

    def names(p):
        out = set()
        for x, y in p.network_tiles("roads"):
            t = p.network_tile("roads", x, y)
            out |= {t.name(int(v)) for v in t["link_name"]}
        return out

    assert {"Long Road", "Ash Road", "Market Street"} <= names(west)
    assert {"Long Road", "Far Lane"} <= names(east)
    assert "Ash Road" not in names(east)


def test_the_pack_says_where_each_network_record_is_from_the_directory_alone(test_network_pack):
    p = Pack(test_network_pack, check_app=False)
    keys = [k for k in p.keys() if k.startswith("network/")]
    assert len(keys) == sum(len(p.network_tiles(t)) for t in p.network_types())
    assert all(packnet.tile_key(t, x, y) in keys for t in p.network_types() for x, y in p.network_tiles(t))
    head = p.network()
    assert head["tile_level"] == packnet.TILE_LEVEL


def test_writing_the_network_test_pack_twice_gives_the_same_bytes(fresh_network_pack, tmp_path_factory):
    from tests.conftest import _build_pack

    again = _build_pack(tmp_path_factory, "test-network")
    assert Path(again).read_bytes() == Path(fresh_network_pack).read_bytes()


def test_a_pack_built_without_the_network_stage_has_none(test_pack):
    p = Pack(test_pack, check_app=False)
    assert not p.has_network and p.network() is None and p.manifest["network"] == {"types": []}
    assert [k for k in p.keys() if k.startswith("network")] == ["network"]   # there, and empty


@pytest.mark.parametrize("level", [10, 13, 14])
def test_the_tile_level_is_the_write_stages_setting(test_network_pack, level):
    folder = _stage_folder(test_network_pack, "network")
    head, cols = nw.load_columns(folder, "network-roads")
    places = {(x, y) for x, y, _d in packnet.split(cols, head["names"], head["feature_ids"], level)}
    jx, jy = packnet.tile_of_units(cols["junction_x"], cols["junction_y"], level)
    assert set(zip(jx.tolist(), jy.tolist())) <= places
    assert json.dumps(sorted(places))   # plain numbers
