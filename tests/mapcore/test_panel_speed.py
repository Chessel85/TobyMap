"""The Information panel's speed (P4-T17q; INF-2, INF-4, NFR-1).

Bordering on the Baltic Sea took over 30 seconds, as it read and measured each of the 29,972 islands round it, and
the shell's tree then held them all, so Ctrl+S took as long again. Contains on the South Downs National Park took
16 seconds, most of it reading the relationships of features only to count those left out.

Now:

* each Shores heading lists at most PANEL_FIRST items, those whose boxes come nearest you, in their stored
  order, then a last line, Run report, holding them all (P4-T17ba1); only those listed have their records read and
  are measured;
* Contains and Down read no relationships of a feature that what each pack stores as inside the current area leaves
  out (Store.not_held), nor of one whose box does not meet the area's shape (Store.boxes_outside), and they list
  the same features in the same order as before;
* Contains' last line counts by the boxes, not by reading relationships.
"""
import numpy as np
import pytest

import mapcore.report as report_mod
from mapcore import panel as panel_table
from mapcore.describe import say
from mapcore.session import MapSession

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")

ATLANTIC = "vliz:goas:north-atlantic-ocean"   # 48 countries, 4 regions and 19 counties on its shores
AZORES = {"lat": 38.5, "lon": -28.0, "zoom_m": 1000000, "step_m": 25000}
HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}
NEW_FOREST_DISTRICT = "osm:r129306"   # a district, whose contents no pack stores, in the regional pack
LYNDHURST = {"lat": 50.87, "lon": -1.57, "zoom_m": 25000, "step_m": 1000}


def start(packs, place):
    s = MapSession(packs=list(packs), saved_state=dict(place))
    s.start()
    return s


def bordering(s) -> list[dict]:
    return next(g for g in s.panel(open={"bordering"}) if g["id"] == "bordering")["items"]


def shores(items, layer: str) -> dict:
    return next(i for i in items if i["id"] == panel_table.HEADING_PREFIX + "shores:" + layer)


def first(replace_in_core, n: int) -> None:
    """A list's first n, then Run report, in place of 25."""
    replace_in_core("PANEL_FIRST", n)


@pytest.fixture
def atlantic(test_pack):
    s = start([test_pack], AZORES)
    s.set_current_feature(ATLANTIC)
    yield s
    s.store.close()


def test_without_the_limit_every_shore_is_listed(atlantic, replace_in_core):
    first(replace_in_core, 100)
    items = bordering(atlantic)
    countries = shores(items, "countries")
    assert len(countries["children"]) == 48
    assert not any(panel_table.is_heading(c["id"]) for c in countries["children"])


def test_a_long_shores_heading_by_name_starts_with_the_first_of_them_all(atlantic, replace_in_core):
    """P6-T103: the whole list is sorted, not the nearest few."""
    s = atlantic
    first(replace_in_core, 5)
    s.panel_sorts["bordering/heading:shores:countries"] = "name"
    s._panel_cache = None
    every = sorted((s.store.feature(i).name.casefold() for i, _km in s.store.relationships(ATLANTIC)["shores"]
                    if s.store.layer_of(i) == "countries"))
    children = shores(bordering(s), "countries")["children"]
    assert [c["name"].casefold() for c in children[:-1]] == every[:5]


def test_a_shores_heading_lists_the_nearest_then_a_last_line(atlantic, replace_in_core):
    s = atlantic
    stored = [i for i, _km in s.store.relationships(ATLANTIC)["shores"] if s.store.layer_of(i) == "countries"]
    first(replace_in_core, 5)
    s._panel_cache = None
    countries = shores(bordering(s), "countries")
    children = countries["children"]
    listed = [c["id"] for c in children[:-1]]
    # The heading says how many are shown of all (P5-T8f, DP253).
    assert len(listed) == 5 and countries["label"] == say(
        "bordering.shores_heading_limited", layer=s.layers.get("countries").name, shown=5, total=48) + ", by distance"
    # The five whose boxes come nearest, in their stored order.
    boxes = np.array([s.store.feature(i).record["bbox"] for i in stored], dtype=np.float64)
    gap = s.store._box_distance_m(boxes, s.world.lat, s.world.lon)
    nearest = [stored[k] for k in sorted(np.argsort(gap, kind="stable")[:5].tolist())]
    assert sorted(listed) == sorted(nearest)   # listed nearest first, as measured (P6-T103)
    last = children[-1]
    assert panel_table.is_heading(last["id"]) and last["label"] == say("report.line", count="48")
    assert report_mod.is_report_line(last["id"])


def test_only_the_shores_listed_are_read(atlantic, monkeypatch, replace_in_core):
    s = atlantic
    every = {i for i, _km in s.store.relationships(ATLANTIC)["shores"]}
    first(replace_in_core, 2)
    read = []
    real = s.store.feature
    monkeypatch.setattr(s.store, "feature", lambda i: read.append(i) or real(i))
    s._panel_cache = None
    bordering(s)
    assert len(every & set(read)) <= 2 * 3   # two of each layer: countries, regions, counties


def test_ctrl_s_keeps_the_last_line_last(atlantic, replace_in_core):
    s = atlantic
    first(replace_in_core, 5)
    s._panel_cache = None
    bordering(s)
    s.run("panel.select", item="heading:shores:countries", group="bordering")
    for _ in range(3):   # by name, by distance, by bearing
        s.run("panel.sort")
        children = shores(bordering(s), "countries")["children"]
        assert panel_table.is_heading(children[-1]["id"])
        assert not any(panel_table.is_heading(c["id"]) for c in children[:-1])


def test_ctrl_s_reuses_what_is_measured_when_no_list_is_cut_short(atlantic, monkeypatch, replace_in_core):
    s = atlantic
    first(replace_in_core, 100000)
    s._panel_cache = None
    bordering(s)
    measured = []
    real = s.store.nearest_many
    monkeypatch.setattr(s.store, "nearest_many", lambda areas, *a, **k: measured.extend(areas) or real(areas, *a, **k))
    s.panel_at_group = "bordering"
    s.run("panel.sort")
    bordering(s)
    assert measured == []


def _contains_ids(s) -> list:
    g = next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")
    return [(c["id"], c["label"]) for c in panel_table.walk(g["items"])]


def test_contains_lists_the_same_without_reading_what_is_not_inside(test_pack, test_region_pack, monkeypatch):
    """Hampshire, whose contents both packs store: the same items, in the same order, as when every candidate's
    relationships are read; and fewer relationships read."""
    s = start([test_pack, test_region_pack], HAMPSHIRE)
    fast = _contains_ids(s)
    asked = []
    real_rel = s.store.relationships
    monkeypatch.setattr(s.store, "relationships", lambda i: asked.append(i) or real_rel(i))
    s._panel_cache = None
    _contains_ids(s)
    with_filter = len(asked)
    asked.clear()
    monkeypatch.setattr(s.store, "not_held", lambda held, identifier: False)
    monkeypatch.setattr(s.store, "surely_held", lambda held, identifier: False)
    s._panel_cache = None
    assert _contains_ids(s) == fast
    assert with_filter < len(asked)
    s.store.close()


def test_down_lists_the_same_without_reading_what_is_stored_as_inside(test_pack, test_region_pack, monkeypatch):
    s = start([test_pack, test_region_pack], HAMPSHIRE)

    def down(session):
        return {k: [n.area.id for n in v] for k, v in session._contained(session.current_feature).items()}

    fast = down(s)
    assert fast
    monkeypatch.setattr(s.store, "not_held", lambda held, identifier: False)
    monkeypatch.setattr(s.store, "surely_held", lambda held, identifier: False)
    assert down(s) == fast
    s.store.close()


def test_an_area_holding_too_many_is_not_read_whole(test_pack, test_region_pack, monkeypatch):
    """England holds 6.3 million features, whose list took 3 seconds to read: above HELD_READ_MOST it is not read,
    and Contains lists the same from the relationships."""
    import mapcore.store.store as store_mod

    s = start([test_pack, test_region_pack], HAMPSHIRE)
    fast = _contains_ids(s)
    assert s.store.held_numbers(s.current_feature)
    monkeypatch.setattr(store_mod, "HELD_READ_MOST", 1)
    assert s.store.held_numbers(s.current_feature) == {}
    s._panel_cache = None
    assert _contains_ids(s)[:-1] == fast[:-1]   # the last line's count of those left out is "about"
    s.store.close()


def test_a_district_lists_the_same_without_reading_what_lies_outside_it(test_pack, test_region_pack, monkeypatch):
    """The New Forest district, whose contents no pack stores: the same items, in the same order, as when no box is
    left out first."""
    s = start([test_pack, test_region_pack], LYNDHURST)
    s.set_current_feature(NEW_FOREST_DISTRICT)
    assert not s.store.held_numbers(s.current_feature)
    fast = _contains_ids(s)
    assert fast
    monkeypatch.setattr(s.store, "boxes_outside", lambda holder, identifiers: set())
    s._panel_cache = None
    assert _contains_ids(s) == fast
    s.store.close()


def test_a_box_outside_the_shape_is_left_out_and_one_inside_or_on_its_edge_is_not(test_pack, test_region_pack,
                                                                                  monkeypatch):
    import shapely

    s = start([test_pack, test_region_pack], LYNDHURST)
    district = s.store.feature(NEW_FOREST_DISTRICT)
    west, south, east, north = district.record["bbox"]
    land = s.store._land_in(district, (west, south, east, north))
    grid = [(west + (east - west) * i / 20, south + (north - south) * j / 20) for i in range(1, 20) for j in range(1, 20)]
    out = next((x, y) for x, y in grid if not shapely.intersects_xy(land, x, y))
    inside = next((x, y) for x, y in grid if shapely.contains_xy(land, x, y))
    boxes = {"out": (*out, *out), "in": (*inside, *inside), "edge": (out[0], out[1], inside[0], inside[1]),
             "beyond": (west - 1.0, south, east, north)}
    if boxes["edge"][0] > boxes["edge"][2] or boxes["edge"][1] > boxes["edge"][3]:
        x0, x1 = sorted((out[0], inside[0]))
        y0, y1 = sorted((out[1], inside[1]))
        boxes["edge"] = (x0, y0, x1, y1)
    monkeypatch.setattr(s.store, "_table_boxes", lambda ids: np.array([boxes[i] for i in ids], dtype=np.float64))
    assert s.store.boxes_outside(district, list(boxes)) == {"out"}
    s.store.close()


def test_the_layers_given_with_the_candidates_are_the_tables(test_pack, test_region_pack):
    s = start([test_pack, test_region_pack], HAMPSHIRE)
    layers: list = []
    box = s.current_feature.record["bbox"]
    ids = s.visible.features_meeting(s.world.lat, s.world.lon, s.world.zoom_m, box, layers)
    assert ids and len(layers) == len(ids)
    assert ids == s.visible.features_meeting(s.world.lat, s.world.lon, s.world.zoom_m, box)
    assert all(s.store.layer_of(i) == layer for i, layer in zip(ids, layers))
    s.store.close()


def test_a_feature_number_looked_up_again_is_the_same(test_pack, monkeypatch):
    import mapcore.packs.pack as pack_mod

    s = start([test_pack], HAMPSHIRE)
    pack = s.store._indexes[0].pack
    ids = s.store._indexes[0].ids[:50].tolist()
    first = [pack.feature_number(i) for i in ids]
    assert first == list(range(50)) or all(n is not None for n in first)
    monkeypatch.setattr(pack_mod, "NUMBERS_KEPT", 10)
    pack._numbers.clear()
    assert [pack.feature_number(i) for i in ids] == first
    assert len(pack._numbers) <= 10
    assert pack.feature_number("osm:n0-not-a-feature") is None
    s.store.close()
