"""The quality report's network section and the network check places (P5-T1k, design docs/plan/p5-t1-design.md
section 5.7; NAV-5, DMT-3).

The network test pack, test-network, is built with a checks stage that looks for the made-up town's junctions,
roundabout and confluence in its network; its report has a network section with each network type's counts, the
places network.json lists to check, and the check places' results, and two CSV files.
"""
from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import yaml

from mapcore.packs.pack import Pack
from mapdata.pipeline import report
from mapdata.stages import checks

TOWN = Path(__file__).resolve().parents[1] / "acceptance" / "network_places_town.yaml"


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _out(pack_path: Path) -> tuple[Path, str]:
    return pack_path.parent, pack_path.stem


def _town(name: str) -> dict:
    return next(p for p in yaml.safe_load(TOWN.read_text(encoding="utf-8"))["places"] if p["name"] == name)


def test_every_network_check_place_of_the_town_passes(test_network_pack):
    out, name = _out(test_network_pack)
    text = (out / f"{name} quality report.txt").read_text(encoding="utf-8")
    places = yaml.safe_load(TOWN.read_text(encoding="utf-8"))["places"]
    assert f"Network check places: {len(places)} of {len(places)} passed." in text
    for p in places:
        assert f"Passed: {p['name']}: found " in text


def test_the_report_counts_each_network_type(test_network_pack):
    out, name = _out(test_network_pack)
    text = (out / f"{name} quality report.txt").read_text(encoding="utf-8")
    assert "\nThe network\n" in text
    short = text.split("In short", 1)[1].split("The sections follow", 1)[0]
    assert "The network: " in short and "network types" in short
    rows = {r["network"]: r for r in _read_csv(out / f"{name} quality network counts.csv")}
    roads = rows["Roads and paths"]
    assert int(roads["roundabouts"]) == 1
    assert int(roads["merged junctions"]) == 2            # the staggered crossroads and Cross Road over the Bypass
    assert int(roads["dual carriageways"]) == 2           # the Bypass's two pairs, either side of Cross Road
    assert int(roads["dead ends"]) > 0
    assert int(roads["bus stops"]) == 1 and int(roads["pedestrian crossings"]) == 1
    assert int(rows["Waterways"]["confluences"]) == 1
    assert int(rows["Railways"]["stations"]) == 1
    assert rows["Waterways"]["dual carriageways"] == ""   # only the roads have dual carriageways
    # Plain words, counted right, for a screen reader.
    assert "1 roundabout," in text and "1 bus stop," in text and "1 roundabouts" not in text


def test_the_report_lists_the_places_to_check_most_likely_wrong_first(test_network_pack):
    out, name = _out(test_network_pack)
    rows = _read_csv(out / f"{name} quality network places.csv")
    whats = [r["what"] for r in rows]
    assert "River end that is not a mouth" in whats    # the Wide River leaving the sample box
    assert whats.index("River end that is not a mouth") < whats.index("Merged junction")
    assert whats.index("Merged junction") < whats.index("Dual carriageway") < whats.index("Roundabout")
    roundabout = next(r for r in rows if r["what"] == "Roundabout")
    assert "North Avenue, East Avenue, South Avenue, West Avenue" in roundabout["about"]
    assert abs(float(roundabout["latitude"]) - 50.79294) < 1e-4
    text = (out / f"{name} quality report.txt").read_text(encoding="utf-8")
    assert f"The full list is in {name} quality network places.csv." in text


def _ctx(places: list[dict], tmp_path: Path) -> SimpleNamespace:
    file = tmp_path / "places.yaml"
    file.write_text(yaml.safe_dump({"places": places}), encoding="utf-8")
    return SimpleNamespace(settings={"network_places": [str(file)]})


def test_a_wrong_count_of_ways_fails_and_says_what_was_found(test_network_pack):
    place = {**_town("The three-road junction of Ash Road, Beech Road and Cedar Road"), "ways": 4}
    with Pack(test_network_pack, check_app=False) as pack:
        ok, text = checks.network_place(pack, "roads", place)
    assert not ok
    assert "found a junction 0 metres away with 3 ways" in text and "Wrong: expected 4 ways." in text


def test_a_junction_not_there_fails_and_names_the_nearest(test_network_pack):
    place = {**_town("The three-road junction of Ash Road, Beech Road and Cedar Road"), "roads": ["Elm Road"]}
    with Pack(test_network_pack, check_app=False) as pack:
        ok, text = checks.network_place(pack, "roads", place)
    assert not ok
    assert text.startswith("no junction within 30 metres with Elm Road.")
    assert "The nearest is a junction 0 metres away with 3 ways" in text


def test_a_dual_carriageway_is_one_way(test_network_pack):
    """Cross Road over the Bypass: six links meet at the merged junction, the Bypass's four carriageway links in two
    pairs, so network mode offers four ways."""
    with Pack(test_network_pack, check_app=False) as pack:
        found = checks.junctions_near(pack, "roads", -1.5309809, 50.7929416, 30)
    assert found[0]["kind"] == "merged"
    assert len(found[0]["links"]) == 6 and found[0]["ways"] == 4


def _sample_at(x: float, y: float) -> tuple[float, float]:
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "tools" / "make_network_samples.py"
    spec = importlib.util.spec_from_file_location("make_network_samples", path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    lon, lat = tool.at(x, y)
    return lon, lat


def test_classes_count_only_the_ways_of_those_classes(test_network_pack):
    """The Hampshire trial (P5-T1l): a footpath at a road junction is a way of the path class. The unnamed footpath
    leaving Long Road at x 1700: 3 ways, 2 road and 1 path; with classes [road], 2."""
    lon, lat = _sample_at(1700, 2150)
    place = {"name": "Long Road and the footpath", "lat": lat, "lon": lon, "roads": ["Long Road"], "ways": 2}
    with Pack(test_network_pack, check_app=False) as pack:
        ok, text = checks.network_place(pack, "roads", place)
        assert not ok
        assert "with 3 ways (1 path, 2 road)" in text and "Wrong: expected 2 ways." in text
        ok, text = checks.network_place(pack, "roads", {**place, "classes": ["road"]})
        assert ok, text
        ok, text = checks.network_place(pack, "roads", {**place, "classes": ["road"], "ways": 3})
        assert not ok and "Wrong: expected 3 ways of the classes road, found 2." in text


def test_a_mouth_is_checked_with_its_sea(test_region_pack):
    """A mouth in the regional test pack's waterways is found with its river and its sea, and fails with another."""
    with Pack(test_region_pack, check_app=False) as pack:
        about = pack.network()
        kinds = about["types"]["waterways"]["junction_kinds"]
        mouth = None
        for x, y in pack.network_tiles("waterways"):
            t = pack.network_tile("waterways", x, y)
            at = np.flatnonzero(t["junction_kind"] == kinds.index("mouth"))
            if len(at):
                j = int(at[0])
                mouth = (int(t["junction_x"][j]) / 1e7, int(t["junction_y"][j]) / 1e7)
                break
        assert mouth is not None
        found = checks.junctions_near(pack, "waterways", mouth[0], mouth[1], 1)[0]
        river = found["flowing_in"][0].split(", ")[-1]
        assert found["water"]
        place = {"name": "a mouth", "lat": mouth[1], "lon": mouth[0], "network": "waterways", "kind": "mouth",
                 "waterway": river, "water": found["water"]}
        ok, text = checks.network_place(pack, "waterways", place)
        assert ok, text
        assert f"reaching {found['water']}" in text
        ok, text = checks.network_place(pack, "waterways", {**place, "water": "The Red Sea"})
        assert not ok and "Wrong: expected it to reach The Red Sea." in text


def test_a_pack_with_no_network_is_not_checked(test_pack, tmp_path):
    ctx = _ctx([_town("The roundabout of the four avenues")], tmp_path)
    with Pack(test_pack, check_app=False) as pack:
        rows = checks.network_checks(ctx, pack)
    assert [r["result"] for r in rows] == ["not checked"]
    assert rows[0]["text"] == "this pack has no network."


def test_the_section_says_so_for_a_pack_with_no_network():
    short, lines, counts, places = report.network_section(None, None, report.file_names("x"))
    assert short == "The network: none, as this pack has no network stage."
    assert counts == [] and places == []


def test_the_section_counts_checks_not_made():
    rows = [{"place": "a", "result": "not checked", "text": "this pack has no network."}]
    got = {"roads": {"counts": {"links": 0, "junctions": 0}}}
    short, lines, _, _ = report.network_section(got, rows, report.file_names("x"))
    assert "Network check places: 0 of 0 passed, 1 not checked, as the pack has no network." in short
    assert "Roads and paths: none in this pack." in lines
