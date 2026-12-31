"""Overlapping (P3-T29e; INF-5, INF-6): what is partly inside the current feature, and what it is partly inside.

For an area, three subgroups: the areas of other layers that cover part of it, under a heading for each layer; the
lines crossing its border; the lines along its border. For a line, the areas it passes through, in order from its
start. For a place, nothing. Everything comes from the stored relationships, which the build made from the real
shapes; a bounding box never puts anything here. Not limited by the view, but only from layers that are on.

The test pack holds Hampshire, Southampton (osm:r127864), the River Itchen (osm:r7703089), which crosses
Hampshire's border once and Southampton's twice, Switzerland and the Rhine (osm:r123924), which runs along its
border, and the New Forest National Park (osm:r2678988), which overlaps Hampshire and Wiltshire.
"""
from dataclasses import replace

import pytest

from mapcore import panel as panel_table
from mapcore.geo import geodesy
from mapcore.session import MapSession

HAMPSHIRE = "osm:r172799"
SOUTHAMPTON = "osm:r127864"
ITCHEN = "osm:r7703089"
RHINE = "osm:r123924"
SWITZERLAND = "osm:r51701"
PARK = "osm:r2678988"
BROCKENHURST = "osm:n6076836207"

IN_SOUTHAMPTON = {"lat": 50.91, "lon": -1.40, "zoom_m": 25000, "step_m": 5000}
IN_HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}
IN_THE_PARK = {"lat": 50.87, "lon": -1.6, "zoom_m": 25000, "step_m": 5000}
IN_SWITZERLAND = {"lat": 46.8, "lon": 8.2, "zoom_m": 100000, "step_m": 1000}


def _session(test_pack, place, current=None):
    s = MapSession(packs=[test_pack], saved_state=dict(place))
    s.start()
    if current:
        s.set_current_feature(current)
    return s


def _group(s, *opened):
    return next(g for g in s.panel(open={"overlapping", *opened}) if g["id"] == "overlapping")


def _heading(group, label_start):
    return next((i for i in group["items"] if panel_table.is_heading(i["id"]) and i["label"].startswith(label_start)),
                None)


def _names(group):
    return [i["name"] for i in panel_table.walk(group["items"]) if not panel_table.is_heading(i["id"])]


# For an area: the areas of other layers that cover part of it ---------------------------------------------

def test_an_area_lists_the_areas_of_other_layers_over_it_by_layer_with_both_shares(test_pack):
    s = _session(test_pack, IN_THE_PARK, PARK)
    g = _group(s)
    counties = _heading(g, "Second-level divisions ")
    assert counties is not None and counties["label"] == "Second-level divisions 2, by distance"
    assert [c["name"] for c in counties["children"]] == ["Hampshire", "Wiltshire"]
    hants = counties["children"][0]
    # You are in Hampshire here, so its nearest point is where you are.
    assert hants["label"] == ("Hampshire, you are inside, 93 percent of New Forest National Park and 14 percent of "
                              "Hampshire overlap")
    wilts = counties["children"][1]
    assert " kilometres " in wilts["label"] or " metres " in wilts["label"]
    s.store.close()


def test_an_area_under_1_percent_of_another_is_said_as_less_than_1_percent(test_pack, monkeypatch):
    """P3-T32a, checklist 7.2 and 14.7: Burrow Island, a tiny island in Portsmouth Harbour, was said as "1 percent
    of Hampshire", as a share was never said under 1. The build stores each share to 4 decimal places, so a share
    under 1 percent, even one stored as 0, is said as "less than 1 percent", as a line's is; 1 percent and over is
    said as before."""
    s = _session(test_pack, IN_THE_PARK, PARK)
    # The test pack's own: 5.4 percent of the park is in Wiltshire, 0.93 percent of Wiltshire is in the park.
    wilts = _heading(_group(s), "Second-level divisions ")["children"][1]
    assert wilts["label"].endswith(", 5 percent of New Forest National Park and less than 1 percent of Wiltshire "
                                   "overlap")
    real = s.store.relationships

    def small(identifier):
        rel = dict(real(identifier))
        if identifier == PARK:
            rel["overlaps"] = [[HAMPSHIRE, 0.0042, 0.0] if i == HAMPSHIRE else [i, m, t] for i, m, t in rel["overlaps"]]
        return rel

    monkeypatch.setattr(s.store, "relationships", small)
    s.run("move.north")   # a new place, so the group is made again
    s.release()
    s.set_current_feature(PARK)
    hants = _heading(_group(s), "Second-level divisions ")["children"][0]
    assert hants["label"].endswith(", less than 1 percent of New Forest National Park and less than 1 percent of "
                                   "Hampshire overlap")
    s.store.close()


def test_a_share_is_said_in_whole_percents_and_less_than_1_percent_under_1():
    """P3-T32a: every share said as a percentage (Overlapping's areas and lines, Bordering's border) uses one rule."""
    assert MapSession._percent(0.0) == "less than 1 percent"
    assert MapSession._percent(0.0042) == "less than 1 percent"
    assert MapSession._percent(0.0099) == "less than 1 percent"
    assert MapSession._percent(0.01) == "1 percent"
    assert MapSession._percent(0.144) == "14 percent"
    assert MapSession._percent(0.996) == "100 percent"
    assert MapSession._percent(1.2) == "100 percent"


def test_an_overlapping_area_is_measured_to_its_nearest_point_not_its_centre(test_pack):
    """From the north of Hampshire, the park's nearest point is much nearer than the centre of its box."""
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    park = next(c for c in _heading(_group(s), "National parks ")["children"] if c["name"] == "New Forest National Park")
    rec = s.store.feature(PARK).record["bbox"]
    to_centre = geodesy.inverse(s.world.lat, s.world.lon, (rec[1] + rec[3]) / 2, (rec[0] + rec[2]) / 2)[0]
    assert park["distance_m"] < to_centre - 5000
    _area, lat, lon = s._spots[("overlapping", PARK)]
    assert geodesy.inverse(s.world.lat, s.world.lon, lat, lon)[0] == pytest.approx(park["distance_m"], abs=1.0)
    s.store.close()


# For an area: the lines crossing its border, and those along it --------------------------------------------

def test_a_line_partly_inside_says_how_many_times_it_crosses_and_its_nearest_crossing(test_pack):
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    g = _group(s)
    lines = _heading(g, "Lines crossing its border ")
    assert lines["label"] == "Lines crossing its border 1, by distance"
    itchen = lines["children"][0]
    assert itchen["label"].startswith("River Itchen, crosses once, nearest ") and itchen["level"] == 2
    assert itchen["expandable"]
    # The headings: areas by layer first, then the lines crossing its border.
    assert [i["label"] for i in g["items"]] == ["National parks and National Landscapes 1, by distance", "Lines crossing its border 1, by distance"]
    s.store.close()


def test_a_crossing_line_opens_to_each_crossing_and_enter_goes_to_it(test_pack):
    s = _session(test_pack, IN_SOUTHAMPTON, SOUTHAMPTON)
    itchen = _heading(_group(s, ITCHEN), "Lines crossing its border ")["children"][0]
    assert itchen["label"].startswith("River Itchen, crosses twice, nearest ")
    points = itchen["children"]
    assert [p["label"].split(",")[0] for p in points] == ["Crossing 1 of River Itchen", "Crossing 2 of River Itchen"]
    assert all(p["level"] == 3 for p in points)
    assert points[0]["distance_m"] <= points[1]["distance_m"]   # nearest first
    _area, lat, lon, _point = s._spots[("overlapping", points[1]["id"])]
    s.run("panel.go", item=points[1]["id"], group="overlapping")
    assert (s.world.lat, s.world.lon) == pytest.approx((lat, lon))
    s.store.close()


def test_a_line_along_the_border_is_in_its_own_subgroup_not_crossing_it_hundreds_of_times(test_pack):
    s = _session(test_pack, IN_SWITZERLAND, SWITZERLAND)
    g = _group(s)
    along = _heading(g, "Lines along its border ")
    assert along["label"] == "Lines along its border 1, by distance"
    assert along["children"][0]["name"] == "Rhine" and along["children"][0]["label"].endswith(", along its border")
    assert _heading(g, "Lines crossing its border ") is None
    assert not any("crosses " in i["label"] and " times" in i["label"] for i in panel_table.walk(g["items"]))
    s.store.close()


def test_the_lines_partly_inside_are_read_from_the_area_alone(test_pack, monkeypatch):
    """Item 4b: the build keeps the lines partly inside each area ("partly_by"), so no line's own relationships
    are read, which made a first open for England take about two seconds on the world pack. A line wholly
    inside, which the build leaves out of the list, is in Contains, not here."""
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    real = s.store.relationships
    assert ITCHEN in real(HAMPSHIRE)["partly_by"]
    read = []

    def relationships(identifier):
        read.append(identifier)
        return real(identifier)

    monkeypatch.setattr(s.store, "relationships", relationships)
    assert "River Itchen" in _names(_group(s))
    assert ITCHEN not in read

    def without_itchen(identifier):
        rel = dict(real(identifier))
        if identifier == HAMPSHIRE:
            rel["partly_by"] = [i for i in rel["partly_by"] if i != ITCHEN]
        return rel

    monkeypatch.setattr(s.store, "relationships", without_itchen)
    s.run("move.north")   # a new place, so the group is made again
    s.release()
    s.set_current_feature(HAMPSHIRE)
    assert "River Itchen" not in _names(_group(s))
    s.store.close()


def test_a_line_wholly_inside_is_not_listed_as_crossing_from_a_pack_without_the_list(test_pack, monkeypatch):
    """A pack written before item 4b has no "partly_by": each crossing line's own relationships are read, and a
    line whose stored "in" holds the area is in Contains, not here, though the build stored a crossing."""
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    real = s.store.relationships

    def old_pack(identifier):
        rel = dict(real(identifier))
        rel.pop("partly_by", None)
        return rel

    monkeypatch.setattr(s.store, "relationships", old_pack)
    assert "River Itchen" in _names(_group(s))

    def relationships(identifier):
        rel = old_pack(identifier)
        if identifier == ITCHEN:
            rel["in"] = [HAMPSHIRE, *rel.get("in", ())]
        return rel

    monkeypatch.setattr(s.store, "relationships", relationships)
    s.run("move.north")   # a new place, so the group is made again
    s.release()
    s.set_current_feature(HAMPSHIRE)
    assert "River Itchen" not in _names(_group(s))
    s.store.close()


# For a line: the areas it passes through ------------------------------------------------------------------

PASSES = "overlapping/heading:overlapping:passes"   # its order's key in panel_sorts


def _passes(group):
    """The areas under "Passes through", a line's subgroup (P4-T17bd, DP231)."""
    heading = _heading(group, "Passes through ")
    return [] if heading is None else [c for c in heading["children"] if not c.get("report")]


def test_a_line_lists_the_areas_it_passes_through_in_order_from_its_start_with_shares(test_pack):
    """England and the United Kingdom hold all of the River Itchen, so Up reaches them, and they are not listed.
    The group's heading follows the line (DP231): "Crossings of River Itchen", with the areas under "Passes
    through"."""
    s = _session(test_pack, dict(IN_SOUTHAMPTON, zoom_m=100000), ITCHEN)
    assert _heading(_group(s), "Passes through")["label"] == "Passes through 2, by distance"   # at first (P6-T103)
    s.panel_sorts[PASSES] = "natural"
    g = _group(s)
    assert g["label"] == "Crossings of River Itchen, 1 item"   # its subgroups have the orders (P6-T105)
    assert g["items"][0]["label"] == "Passes through 2, from its start"
    assert [i["name"] for i in _passes(g)] == ["Hampshire", "Southampton"]
    hants, soton = _passes(g)
    assert hants["label"].endswith(", 70 percent of River Itchen is inside it")
    assert soton["label"] == "Southampton, you are inside, 30 percent of River Itchen is inside it"
    s.store.close()


def test_a_lines_areas_can_be_sorted_and_come_back_to_their_order_from_its_start(test_pack):
    """At Scale 1,000 kilometres Büsingen am Hochrhein, a few kilometres across, is too small to be shown (DP231)."""
    s = _session(test_pack, dict(IN_SWITZERLAND, zoom_m=1000000), RHINE)
    s.panel_sorts[PASSES] = "natural"
    assert [i["name"] for i in _passes(_group(s))] == ["Switzerland", "Germany", "France"]
    s.run("panel.select", item=PASSES.split("/")[1], group="overlapping")
    s.run("panel.sort")
    g = _group(s)
    assert g["items"][0]["label"].endswith(", by name")
    assert [i["name"] for i in _passes(g)] == ["France", "Germany", "Switzerland"]
    s.run("panel.sort_back")
    assert _group(s)["items"][0]["label"].endswith(", from its start")
    s.store.close()


# For a place: nothing ----------------------------------------------------------------------------------------

def test_a_place_has_nothing_overlapping(test_pack):
    s = _session(test_pack, IN_THE_PARK, BROCKENHURST)
    g = _group(s)
    assert g["items"] == [] and g["empty"] == "Nothing overlaps Brockenhurst."
    s.store.close()


# Layers that are off, and bounding boxes -------------------------------------------------------------------

def test_a_layer_that_is_off_is_left_out(test_pack):
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    s.run("layers.set", layer="rivers", field="on", value=False)
    g = _group(s)
    assert _heading(g, "Lines crossing its border ") is None and _heading(g, "National parks ") is not None
    s.run("layers.set", layer="national_parks", field="on", value=False)
    assert _group(s)["items"] == []
    s.set_current_feature(ITCHEN)
    s.run("layers.set", layer="counties", field="on", value=False)
    assert _group(s)["items"] == []
    s.store.close()


def test_a_diagonal_line_whose_box_covers_the_area_is_not_listed_unless_the_relationships_say_so(test_pack,
                                                                                                 monkeypatch):
    """The River Itchen given a bounding box that covers all of Southampton, as a diagonal line's would, but with
    the stored relationships of a line that never reaches it: it is in neither's Overlapping."""
    s = _session(test_pack, IN_SOUTHAMPTON, SOUTHAMPTON)
    assert "River Itchen" in _names(_group(s))   # the control: with the real relationships it is listed
    real_rel, real_feature = s.store.relationships, s.store.feature

    def relationships(identifier):
        rel = dict(real_rel(identifier))
        if identifier == SOUTHAMPTON:
            rel["crossed_by"] = [i for i in rel.get("crossed_by", ()) if i != ITCHEN]
            rel["crossed_at"] = [c for c in rel.get("crossed_at", ()) if c[0] != ITCHEN]
            rel["partly_by"] = [i for i in rel.get("partly_by", ()) if i != ITCHEN]
        if identifier == ITCHEN:
            rel["crosses"] = [i for i in rel.get("crosses", ()) if i != SOUTHAMPTON]
            rel["partly"] = [p for p in rel.get("partly", ()) if p[0] != SOUTHAMPTON]
        return rel

    def feature(identifier):
        f = real_feature(identifier)
        if identifier == ITCHEN and f is not None:
            f = replace(f, record=dict(f.record, bbox=[-1.6, 50.8, -1.2, 51.1]))
        return f

    monkeypatch.setattr(s.store, "relationships", relationships)
    monkeypatch.setattr(s.store, "feature", feature)
    s.run("move.north")   # a new place, so the group is made again
    s.release()
    s.set_current_feature(SOUTHAMPTON)
    assert "River Itchen" not in _names(_group(s))
    s.set_current_feature(ITCHEN)
    assert "Southampton" not in _names(_group(s))
    s.store.close()


def test_crossings_metres_apart_are_one_crossing(test_pack, monkeypatch):
    """P3-T32d: the M3 was "crosses twice" for Hampshire, with two crossings at the same distance and direction,
    as the build stored a crossing on each carriageway, 19 metres apart. Crossings of one line closer together than
    ONE_CROSSING_M are one, so a pack already written is said right; one 1 kilometre off is another crossing."""
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    real = s.store.relationships
    stored = [[50.93828, -1.35856], [50.93845, -1.35856]]   # 19 metres apart

    def two_carriageways(identifier, extra=()):
        rel = dict(real(identifier))
        if identifier == HAMPSHIRE:
            rel["crossed_at"] = [[i, stored + list(extra)] if i == ITCHEN else [i, p]
                                 for i, p in rel.get("crossed_at", ())]
        return rel

    monkeypatch.setattr(s.store, "relationships", two_carriageways)
    itchen = _heading(_group(s, ITCHEN), "Lines crossing its border ")["children"][0]
    assert itchen["label"].startswith("River Itchen, crosses once, nearest ")
    # One crossing is said without a number (P3-T32k): "Crossing of River Itchen", not "Crossing 1 of".
    assert [p["label"].split(",")[0] for p in itchen["children"]] == ["Crossing of River Itchen"]

    monkeypatch.setattr(s.store, "relationships", lambda i: two_carriageways(i, [[50.94728, -1.35856]]))
    s.run("move.north")   # a new place, so the group is made again
    s.release()
    s.set_current_feature(HAMPSHIRE)
    itchen = _heading(_group(s, ITCHEN), "Lines crossing its border ")["children"][0]
    assert itchen["label"].startswith("River Itchen, crosses twice, nearest ")
    assert len(itchen["children"]) == 2
    s.store.close()


def _within_labels(s):
    return [i["label"] for i in next(g for g in s.panel() if g["id"] == "within")["items"]]


def test_enter_on_a_crossing_point_makes_its_line_the_current_feature(test_pack):
    """P4-T14d, the PO's notes on checklist steps 6.5 and 7.4: Enter on a crossing point goes there and makes its
    line the current feature, so Within says "M3, here" first, as Enter on an area makes it current."""
    s = _session(test_pack, IN_SOUTHAMPTON, SOUTHAMPTON)
    itchen = _heading(_group(s, ITCHEN), "Lines crossing its border ")["children"][0]
    r = s.run("panel.go", item=itchen["children"][1]["id"], group="overlapping")
    assert s.current_feature.id == ITCHEN
    assert _within_labels(s)[0] == "Active, River Itchen, here"
    spoken = [a["text"] for a in r.announcements if a["channel"] == "speech"]
    assert spoken[0].startswith("River Itchen. ")
    s.store.close()


def test_enter_on_a_line_item_of_overlapping_makes_it_the_current_feature(test_pack):
    """P4-T14d: Enter on a line's own item, which goes to its nearest crossing, makes the line current too."""
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    itchen = _heading(_group(s), "Lines crossing its border ")["children"][0]
    s.run("panel.go", item=itchen["id"], group="overlapping")
    assert s.current_feature.id == ITCHEN
    assert _within_labels(s)[0] == "Active, River Itchen, here"
    s.store.close()


# Only what is shown here, and Run report for the rest (P4-T17bd, DP231) ---------------------------------------

def _report_ids(s, line):
    return s._reports.lists[line["id"]][3]


def test_an_area_lists_only_what_has_some_part_in_the_map_window(test_pack):
    """At Scale 2.5 kilometres in Winchester, the New Forest National Park and the River Itchen's crossing of
    Hampshire's border, by Southampton, are outside the map window, so neither is listed. A last line, Run report,
    holds everything that overlaps Hampshire, with no window or scale limit."""
    s = _session(test_pack, dict(IN_HAMPSHIRE, zoom_m=2500), HAMPSHIRE)
    g = _group(s)
    assert len(g["items"]) == 1 and g["items"][0].get("report")
    assert {PARK, ITCHEN} <= set(_report_ids(s, g["items"][0]))
    assert g["label"].startswith("Overlapping Hampshire, ")
    s.store.close()


def test_a_crossing_line_lists_only_its_crossings_in_the_map_window(test_pack):
    """The River Itchen crosses Southampton's border twice, kilometres apart. At Scale 2.5 kilometres at one
    crossing, only that one is in the window: it is listed, and opened, only it."""
    s = _session(test_pack, IN_SOUTHAMPTON, SOUTHAMPTON)
    points = dict((i, p) for i, p in s.store.relationships(SOUTHAMPTON)["crossed_at"])[ITCHEN]
    points = geodesy.merge_close(points, geodesy.ONE_CROSSING_M)
    assert len(points) == 2 and geodesy.inverse(*points[0], *points[1])[0] > 5000
    s.store.close()
    s = _session(test_pack, {"lat": points[0][0], "lon": points[0][1], "zoom_m": 2500, "step_m": 500}, SOUTHAMPTON)
    itchen = _heading(_group(s, ITCHEN), "Lines crossing its border ")["children"][0]
    assert itchen["label"].startswith("River Itchen, crosses once, nearest ")
    assert len(itchen["children"]) == 1
    s.store.close()


def test_a_layer_outside_its_scale_range_is_left_out_and_in_the_report(test_pack):
    s = _session(test_pack, IN_HAMPSHIRE, HAMPSHIRE)
    assert _heading(_group(s), "Lines crossing its border ") is not None
    s.run("layers.set", layer="rivers", field="max_zoom_m", value=50000)
    g = _group(s)
    assert _heading(g, "Lines crossing its border ") is None and _heading(g, "National parks ") is not None
    assert g["items"][-1].get("report") and ITCHEN in _report_ids(s, g["items"][-1])
    s.store.close()


def test_a_subgroup_with_more_than_is_shown_ends_with_run_report(test_pack):
    """The Rhine at Scale 1,000 kilometres: Büsingen am Hochrhein is too small to be shown, so Passes through
    lists three, then Run report, which holds all four."""
    s = _session(test_pack, dict(IN_SWITZERLAND, zoom_m=1000000), RHINE)
    children = _heading(_group(s), "Passes through ")["children"]
    assert children[-1].get("report") and len(children) == 4
    assert len(_report_ids(s, children[-1])) == 4
    s.store.close()


def test_a_line_far_away_lists_nothing_but_its_report(test_pack):
    s = _session(test_pack, dict(IN_SWITZERLAND, zoom_m=2500), ITCHEN)
    g = _group(s)
    assert g["label"].startswith("Crossings of River Itchen, ")
    assert len(g["items"]) == 1 and g["items"][0].get("report")
    assert set(_report_ids(s, g["items"][0])) >= {HAMPSHIRE, SOUTHAMPTON}
    s.store.close()


def test_the_words_of_overlapping_about_a_line_and_the_window():
    from mapcore.describe import say
    assert say("overlapping.heading_line", name="River Itchen") == "Crossings of River Itchen"
    assert say("overlapping.passes_heading", count="2") == "Passes through 2"
    assert say("overlapping.none_line", name="M3") == "No crossings of M3."
    assert say("overlapping.none_shown", name="Hampshire") == "Nothing overlapping Hampshire is in the map window."
    assert say("report.title_overlapping_all", name="Hampshire", count="12") == "Overlapping Hampshire, 12 items"
    assert say("report.title_passes_through", name="M5", count="140") == "Areas M5 passes through, 140 items"


# Only where the stretch along the border is in view (P5-T13ac; checklist 14.6) --------------------------------------

def _rhine_stretch(s, points):
    real = s.store.relationships

    def moved(identifier):
        rel = dict(real(identifier))
        if identifier == SWITZERLAND:
            rel["along_at"] = [[i, points] if i == RHINE else [i, p] for i, p in rel.get("along_at", ())]
        return rel
    return moved


def test_the_build_keeps_where_the_rhine_runs_along_switzerlands_border(test_pack):
    s = _session(test_pack, IN_SWITZERLAND)
    stretch = dict((i, p) for i, p in s.store.relationships(SWITZERLAND)["along_at"])[RHINE]
    assert len(stretch) > 10 and all(47.4 < lat < 47.9 and 7.4 < lon < 9.8 for lat, lon in stretch)
    s.store.close()


def test_a_line_whose_stretch_along_the_border_is_out_of_view_is_not_listed(test_pack, monkeypatch):
    """Near Monmouth at 100 kilometres, Overlapping England listed the Severn, the Teme and the Camlad, whose
    stretches on the Welsh border lie 50 to 100 kilometres north. With the Rhine's stretch put 300 kilometres off,
    the Rhine has some of its line in view but is not listed; its run report still holds it."""
    s = _session(test_pack, IN_SWITZERLAND, SWITZERLAND)
    monkeypatch.setattr(s.store, "relationships", _rhine_stretch(s, [[50.5, 8.2], [50.505, 8.2]]))
    g = _group(s)
    assert _heading(g, "Lines along its border ") is None
    assert RHINE in _report_ids(s, next(i for i in g["items"] if i["id"].endswith("overlapping:all")))
    s.store.close()


def test_a_line_along_the_border_is_measured_to_its_stretch_along_it(test_pack, monkeypatch):
    """In view, it is said at the nearest point of its stretch along the border, not of its whole line."""
    s = _session(test_pack, IN_SWITZERLAND, SWITZERLAND)
    point = [46.85, 8.2]   # about 5.6 kilometres north of you, in view
    monkeypatch.setattr(s.store, "relationships", _rhine_stretch(s, [point, [47.6, 8.2]]))
    rhine = _heading(_group(s), "Lines along its border ")["children"][0]
    assert rhine["name"] == "Rhine"
    assert rhine["label"] == "Rhine, 5.6 kilometres north, along its border"
    s.store.close()
