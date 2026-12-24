"""Sorting one subgroup, by size too, and totals in the subgroup headings (DP338; INF-4, INF-10, SRB-4)."""
import re

import numpy as np
import pytest

import mapcore.report as report_mod
import mapcore.session as session_mod
from mapcore.panel import is_heading
from mapcore.session import MapSession

HAMPSHIRE_ID = "osm:r172799"
WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 1000}


@pytest.fixture
def s(test_pack, test_region_pack):
    s = MapSession(packs=[test_pack, test_region_pack], saved_state=dict(WINCHESTER))
    s.start()
    s.set_current_feature(HAMPSHIRE_ID)
    yield s
    s.store.close()


def contains(s) -> dict:
    return next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")


def subgroup(s, size: str, least: int = 2) -> dict:
    """A subgroup of Contained by with an order by size, and at least so many items."""
    for h in contains(s)["items"]:
        if s._subgroup_cycle("contains", h["id"])[-1] == size and len(features(h)) >= least:
            return h
    pytest.fail(f"no subgroup sorted by {size} with {least} items")


def features(heading) -> list[str]:
    return [c["id"] for c in heading["children"] if not is_heading(c["id"])]


def again(s, heading) -> dict:
    return next(h for h in contains(s)["items"] if h["id"] == heading["id"])


def sort_to(s, heading, how: str) -> None:
    s.run("panel.select", item=heading["id"], group="contains")
    for _ in range(6):
        s.run("panel.sort")
        if s.subgroup_sort("contains", heading["id"]) == how:
            return
    pytest.fail(f"{how} is not among the orders of {heading['id']}")


def test_a_subgroup_of_areas_sorts_largest_first_and_the_others_stay(s):
    h = subgroup(s, "area")
    others = {x["id"]: (x["label"], features(x)) for x in contains(s)["items"] if x["id"] != h["id"]}
    sort_to(s, h, "area")
    now = again(s, h)
    sizes = [s.store.feature(i).area_km2 for i in features(now)]
    assert sizes == sorted(sizes, reverse=True) and now["label"] == h["label"] + ", largest first"
    assert {x["id"]: (x["label"], features(x)) for x in contains(s)["items"] if x["id"] != h["id"]} == others


def test_a_subgroup_of_lines_sorts_longest_first(s):
    h = subgroup(s, "length")
    sort_to(s, h, "length")
    now = again(s, h)
    lengths = [s.store.length_km(s.store.feature(i)) for i in features(now)]
    assert lengths == sorted(lengths, reverse=True) and lengths[0] > 0
    assert now["label"].endswith(", longest first")


def test_the_focus_goes_to_the_subgroups_heading_which_is_said_only_when_already_there(s):
    h = subgroup(s, "area")
    s.run("panel.select", item=features(h)[0], group="contains")
    r = s.run("panel.sort")
    assert r.focus == {"region": "panel", "group": "contains", "item": h["id"]} and not r.announcements
    s.run("panel.select", item=h["id"], group="contains")
    r = s.run("panel.sort")
    assert [a["text"] for a in r.announcements] == [again(s, h)["label"]]


def test_the_groups_own_heading_sorts_every_subgroup_again(s):
    h = subgroup(s, "area")
    sort_to(s, h, "area")
    s.run("panel.select", group="contains")
    s.run("panel.sort")   # name -> distance
    assert contains(s)["label"].endswith("by distance")
    assert again(s, h)["label"] == h["label"]
    distances = [c["distance_m"] for c in again(s, h)["children"] if not is_heading(c["id"])]
    assert distances == sorted(distances)


def test_places_have_no_order_by_size(s):
    for h in contains(s)["items"]:
        layer = s.layers.get(h["id"].split(":")[1])
        size = {"area": ("area",), "line": ("length",)}.get(layer.geometry, ())
        assert s._subgroup_cycle("contains", h["id"]) == ("name", "distance", "bearing") + size


def test_a_long_subgroup_shows_its_largest_not_its_nearest(s, monkeypatch):
    h = subgroup(s, "area", least=5)
    kind = h["id"].split(":")[1]
    every = [n.area for n in s._contained(s.current_feature)[kind]]
    monkeypatch.setattr(session_mod, "PANEL_FIRST", 3)
    monkeypatch.setattr(report_mod, "PANEL_FIRST", 3)
    s._panel_cache = None
    sort_to(s, h, "area")
    want = sorted((a.area_km2 for a in every), reverse=True)[:3]
    assert [s.store.feature(i).area_km2 for i in features(again(s, h))] == want


def test_a_heading_says_how_many_there_are_in_all_and_its_report_holds_them(s):
    """"Lakes, 3 of 4 shown": those too small for the scale or outside the map window count too."""
    limited = 0
    for h in contains(s)["items"]:
        found = re.search(r", ([\d,]+) of ([\d,]+) shown$", h["label"])
        if not found:
            assert not any(report_mod.is_report_line(c["id"]) for c in h["children"])
            continue
        shown, total = (int(n.replace(",", "")) for n in found.groups())
        limited += 1
        line = h["children"][-1]
        assert shown == len(features(h)) < total and report_mod.is_report_line(line["id"])
        assert s._reports.open(line["id"]).dialog["count"] == total
        s._reports.close()
    assert limited


def test_browsing_a_kind_can_be_sorted_largest_first(s):
    s.run("browse.open")
    k = next(k for k, (_kind, layer) in enumerate(s._choices) if s._size_of_layer(layer) == "area")
    s.run("browse.choose", index=k)
    s.run("panel.select", group="search")
    s.run("panel.sort_back")   # by name -> back round to the size
    g = next(g for g in s.panel(open={"search"}) if g["id"] == "search")
    sizes = [s.store.feature(i["id"]).area_km2 for i in g["items"] if not is_heading(i["id"])]
    assert g["label"].endswith("largest first") and sizes == sorted(sizes, reverse=True)


def test_largest_first_gives_the_largest_of_all(s):
    ids = [i for i in s.store._indexes[0].ids.tolist() if s.store._geometry_of(s.store.layer_of(i)) == "area"]
    areas = sorted((s.store.feature(i).area_km2 for i in ids), reverse=True)
    got = s.store.largest_first(ids, "area", most=10)
    assert set(got) == set(ids)
    assert np.allclose([s.store.feature(i).area_km2 for i in got[:10]], areas[:10])
