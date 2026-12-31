"""Contains with a regional pack open: zoom ranges and a limit (P4-T17a; INF-4, NFR-1, DP188).

Enter on Somerset in the World tree, with the world and England packs open and Contains open, hung TobyMap for over
a minute: Contains ignored every layer's zoom range (DP188), and the size rule thins only areas, so Somerset at
100 km listed some 70,000 streets, paths and shops, each read and measured on the window's thread. Now:

* line and point layers keep their zoom ranges in Contains and Down; area layers still ignore them, with the size
  rule, so Down from England still lists its counties (DP188, test_hierarchy_mode);
* Contains lists under each kind's heading at most PANEL_FIRST items, the nearest, then a last line, Run report
  (P4-T17ba1, DP227), holding the rest too: those are found inside from the stored contents or their boxes, with no
  record read or shape measured.
"""
import pytest

import mapcore.report as report_mod
from mapcore.describe import say
from mapcore.panel import HEADING_PREFIX
from mapcore.session import MapSession

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")

HAMPSHIRE_ID = "osm:r172799"
WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}


def start(packs, place=WINCHESTER):
    s = MapSession(packs=list(packs), saved_state=dict(place))
    s.start()
    return s


def contains(s) -> list[dict]:
    return next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")["items"]


def features(items) -> list[str]:
    return [c["id"] for h in items for c in h.get("children") or () if not report_mod.is_report_line(c["id"])]


@pytest.fixture
def hants(test_pack):
    s = start([test_pack])
    assert s.current_feature.id == HAMPSHIRE_ID
    yield s
    s.store.close()


@pytest.fixture
def hants_both(test_pack, test_region_pack):
    s = start([test_pack, test_region_pack])
    assert s.current_feature.id == HAMPSHIRE_ID
    yield s
    s.store.close()


def test_contains_keeps_the_zoom_ranges_of_line_and_point_layers(hants_both):
    """At 100 km, a line or point layer whose zoom range stops closer in is not in Contains or Down; an area layer
    outside its zoom range still is, by the size rule (DP188)."""
    s = hants_both
    zoom = s.world.zoom_m
    kinds = s._contained(s.current_feature)
    assert kinds
    for layer_id, nears in kinds.items():
        for near in nears:
            layer = s.layers.get(near.area.layer)
            assert layer.geometry == "area" or layer.in_zoom(zoom), (near.area.id, layer.id)
    out_of_range_areas = [k for k in kinds if not s.layers.get(k).in_zoom(zoom)]
    assert out_of_range_areas, "an area layer outside its zoom range is still listed (DP188)"
    # The layers left out do hold features wholly inside Hampshire, which Contains listed before (P4-T17a).
    left_out = {lay.id for lay in s.layers.layers() if lay.geometry != "area" and not lay.in_zoom(zoom)}
    counts = s.store.contents_counts(HAMPSHIRE_ID)[1]
    assert any(counts.get(layer_id) for layer_id in left_out)


def test_each_kind_stops_at_its_first_with_run_report(hants_both, replace_in_core):
    s = hants_both
    kinds = {k: [n.area.id for n in v] for k, v in s._contained(s.current_feature).items()}
    assert any(len(v) > 5 for v in kinds.values())
    replace_in_core("PANEL_FIRST", 5)
    s._panel_cache = None
    items = contains(s)
    every = [i for v in kinds.values() for i in v]
    listed = features(items)
    assert set(listed) <= set(every)
    assert len(listed) == len(set(listed))   # each feature once, though both packs hold some
    for heading in items:
        kind = heading["id"][len(HEADING_PREFIX):]
        children = heading["children"]
        named = [c for c in children if not report_mod.is_report_line(c["id"])]
        assert len(named) <= 5
        if len(kinds.get(kind, ())) > 5:
            # Under the five nearest, Run report, which holds at least every one found with no limit.
            last = children[-1]
            assert report_mod.is_report_line(last["id"]) and not last.get("children")
            held = s._reports.lists[last["id"]][3]
            held = held() if callable(held) else held   # found only when the report opens (DP338)
            assert set(kinds[kind]) <= set(held)
            assert last["label"] == say("report.line", count=f"{len(held):,}")
            # The five whose boxes come nearest, measured: only those are read (P4-T17a), so not always the
            # five nearest of all by their real shapes.
            first_five = s._contained_upto(s.current_feature, 5)[0][kind]
            assert {c["id"] for c in named} == {n.area.id for n in first_five}


def test_no_last_line_within_the_limit(hants):
    items = contains(hants)
    assert items
    for heading in items:
        assert len([c for c in heading["children"] if not report_mod.is_report_line(c["id"])]) <= report_mod.PANEL_FIRST


def test_the_limit_stops_the_work_early(hants_both, monkeypatch):
    """Past the limit no feature record's relationships are read and nothing more is measured."""
    s = hants_both
    every = sum(len(v) for v in s._contained(s.current_feature).values())
    asked, measured = [], []
    real_rel, real_near = s.store.relationships, s.store.nearest_many
    monkeypatch.setattr(s.store, "relationships", lambda i: asked.append(i) or real_rel(i))
    monkeypatch.setattr(s.store, "nearest_many",
                        lambda areas, *a, **k: measured.extend(areas) or real_near(areas, *a, **k))
    s._contained(s.current_feature)
    asked_all, measured_all = len(asked), len(measured)
    asked.clear()
    measured.clear()
    kinds, more = s._contained_upto(s.current_feature, 3)
    assert all(len(v) <= 3 for v in kinds.values())
    assert sum(len(v) for v in kinds.values()) + sum(len(v) for v in more.values()) >= every
    assert len(measured) < measured_all and len(measured) <= 6 * len(kinds)
    assert len(asked) < asked_all
