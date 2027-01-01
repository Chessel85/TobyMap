"""Sorting one subgroup, by size too, and totals in the subgroup headings (DP338; INF-4, INF-10, SRB-4)."""
import re

import numpy as np
import pytest

import mapcore.report as report_mod
from mapcore.panel import is_heading
from mapcore.session import MapSession

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")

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
        if s._subgroup_cycle("contains", h["id"])[-1] == size + "_up" and len(features(h)) >= least:
            return h
    pytest.fail(f"no subgroup sorted by {size} with {least} items")


def features(heading) -> list[str]:
    return [c["id"] for c in heading["children"] if not is_heading(c["id"])]


def again(s, heading) -> dict:
    return next(h for h in contains(s)["items"] if h["id"] == heading["id"])


def sort_to(s, heading, how: str) -> None:
    s.run("panel.select", item=heading["id"], group="contains")
    for _ in range(7):
        s.run("panel.sort")
        if s.order_of("contains", heading["id"]) == how:
            return
    pytest.fail(f"{how} is not among the orders of {heading['id']}")


def test_a_subgroup_of_areas_sorts_largest_first_and_the_others_stay(s):
    h = subgroup(s, "area")
    others = {x["id"]: (x["label"], features(x)) for x in contains(s)["items"] if x["id"] != h["id"]}
    sort_to(s, h, "area")
    now = again(s, h)
    sizes = [s.store.feature(i).area_km2 for i in features(now)]
    assert sizes == sorted(sizes, reverse=True) and now["label"] == h["label"].replace(", by distance", ", largest first")
    assert {x["id"]: (x["label"], features(x)) for x in contains(s)["items"] if x["id"] != h["id"]} == others


def test_a_subgroup_of_lines_sorts_longest_first(s):
    h = subgroup(s, "length")
    sort_to(s, h, "length")
    now = again(s, h)
    lengths = [s.store.length_km(s.store.feature(i)) for i in features(now)]
    assert lengths == sorted(lengths, reverse=True) and lengths[0] > 0
    assert now["label"].endswith(", longest first")


def test_a_subgroup_sorts_smallest_or_shortest_first_too(s, replace_in_core):
    """P6-T104: and a long one shows the smallest of them all, or of its lines, those that reach least far."""
    h = subgroup(s, "area", least=5)
    every = sorted(s.store.feature(n.area.id).area_km2 for n in s._contained(s.current_feature)[h["id"].split(":")[1]])
    line = subgroup(s, "length")
    replace_in_core("PANEL_FIRST", 3)
    s._panel_cache = None
    sort_to(s, h, "area_up")
    assert [s.store.feature(i).area_km2 for i in features(again(s, h))] == every[:3]
    assert again(s, h)["label"].endswith(", smallest first")
    sort_to(s, line, "length_up")
    lengths = [s.store.length_km(s.store.feature(i)) for i in features(again(s, line))]
    assert lengths == sorted(lengths) and again(s, line)["label"].endswith(", shortest first")


def test_the_focus_goes_to_the_subgroups_heading_which_is_said_only_when_already_there(s):
    h = subgroup(s, "area")
    s.run("panel.select", item=features(h)[0], group="contains")
    r = s.run("panel.sort")
    assert r.focus == {"region": "panel", "group": "contains", "item": h["id"]} and not r.announcements
    s.run("panel.select", item=h["id"], group="contains")
    r = s.run("panel.sort")
    assert [a["text"] for a in r.announcements] == [again(s, h)["label"]]


def test_a_group_of_subgroups_has_no_order_and_ctrl_s_on_its_heading_does_nothing(s):
    """P6-T105: each subgroup says its own, always, so the group's would be one too many."""
    h = subgroup(s, "area")
    sort_to(s, h, "area")
    before = contains(s)
    assert before["label"] == f"Contained by Hampshire, {len(before['items'])} items"
    assert all(x["label"].endswith(", largest first" if x["id"] == h["id"] else ", by distance") for x in before["items"])
    s.run("panel.select", group="contains")
    for key in ("panel.sort", "panel.sort_back"):
        r = s.run(key)
        assert not r.announcements and r.focus is None and not r.panel_stale
    assert contains(s) == before


def test_places_have_no_order_by_size(s):
    for h in contains(s)["items"]:
        layer = s.layers.get(h["id"].split(":")[1])
        size = {"area": ("area", "area_up"), "line": ("length", "length_up")}.get(layer.geometry, ())
        if layer.id == "towns":
            size = ("population",)   # P6-T123
        assert s._subgroup_cycle("contains", h["id"]) == ("name", "distance", "bearing") + size


def test_a_long_subgroup_shows_its_largest_not_its_nearest(s, replace_in_core):
    h = subgroup(s, "area", least=5)
    kind = h["id"].split(":")[1]
    every = [n.area for n in s._contained(s.current_feature)[kind]]
    replace_in_core("PANEL_FIRST", 3)
    s._panel_cache = None
    sort_to(s, h, "area")
    want = sorted((a.area_km2 for a in every), reverse=True)[:3]
    assert [s.store.feature(i).area_km2 for i in features(again(s, h))] == want


@pytest.mark.parametrize("how, key", [("name", lambda i: (i["name"].casefold(), i["id"])),
                                      ("distance", lambda i: (i["distance_m"], i["id"]))])
def test_a_long_subgroup_is_sorted_whole_then_cut(s, replace_in_core, how, key):
    """P6-T103: by name, the first of all of them by name, not the nearest few put in order of name."""
    replace_in_core("PANEL_FIRST", 100000)
    s._panel_cache = None
    h = subgroup(s, "area", least=5)
    every = [i for i in h["children"] if not is_heading(i["id"])]
    replace_in_core("PANEL_FIRST", 3)
    s._panel_cache = None
    s.panel_sorts = {"contains/" + h["id"]: how}
    assert features(again(s, h)) == [i["id"] for i in sorted(every, key=key)[:3]]


def test_a_long_subgroup_clockwise_starts_with_the_first_clockwise_of_them_all(s, replace_in_core):
    """P6-T103: chosen by each one's centre, as Run report sorts them, then in order of the bearings said."""
    h = subgroup(s, "area", least=5)
    ids = [n.area.id for n in s._contained(s.current_feature)[h["id"].split(":")[1]]]
    replace_in_core("PANEL_FIRST", 3)
    s._panel_cache = None
    s.panel_sorts["contains/" + h["id"]] = "bearing"
    assert set(features(again(s, h))) == set(s._whole_order(ids, "bearing")[:3])


def test_an_order_lasts_until_all_settings_are_reset_and_is_not_saved(s):
    """P6-T103: kept through a move, forgotten by Reset all settings, and in no saved state."""
    h = subgroup(s, "area")
    sort_to(s, h, "name")
    s.run("move.north")
    s.release()
    s.set_current_feature(HAMPSHIRE_ID)
    assert again(s, h)["label"].endswith("by name")
    assert "sort" not in repr(s.world.to_dict())
    s.run("settings.reset_confirm")
    assert s.order_of("contains", h["id"]) == "distance"


def test_a_heading_says_how_many_there_are_in_all_and_its_report_holds_them(s):
    """"Lakes, 3 of 4 shown": those too small for the scale or outside the map window count too."""
    limited = 0
    for h in contains(s)["items"]:
        found = re.search(r", ([\d,]+) of ([\d,]+) shown, by distance$", h["label"])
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
    s.run("panel.sort_back")   # by distance -> by name
    s.run("panel.sort_back")   # -> back round to smallest first
    s.run("panel.sort_back")   # -> largest first
    g = next(g for g in s.panel(open={"search"}) if g["id"] == "search")
    sizes = [s.store.feature(i["id"]).area_km2 for i in g["items"] if not is_heading(i["id"])]
    assert g["label"].endswith("largest first") and sizes == sorted(sizes, reverse=True)


def test_largest_first_gives_the_largest_of_all(s):
    ids = [i for i in s.store._indexes[0].ids.tolist() if s.store._geometry_of(s.store.layer_of(i)) == "area"]
    areas = sorted((s.store.feature(i).area_km2 for i in ids), reverse=True)
    got = s.store.largest_first(ids, "area", most=10)
    assert set(got) == set(ids)
    assert np.allclose([s.store.feature(i).area_km2 for i in got[:10]], areas[:10])
