"""Crossed and passed (P2-T5; ANN-2, ANN-7, SCP-6, SON-6, NFR-1, architecture 7.5).

After a move is described, the core searches along the move's path, in the background, for
the lines it crossed, the areas it passed over and the points it passed near. The list is in
the Information panel's Crossed and passed group, for the most recent move only, with a soft
earcon when something is added. Nothing in it is ever spoken.
"""
import json
import math
import time
from pathlib import Path

import pytest
import shapely.geometry

from mapcore import panel as panel_table
from mapcore.commands import registry
from mapcore.geo import geodesy
from mapcore.session import MapSession
from tests.world_pack import world_pack_path

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "osm" / "southampton-itchen.geojson"
STATION = (50.9074977, -1.4142289)
M_PER_DEG_LAT = 111_250.0


def sample(ident):
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return next(f for f in data["features"] if f["properties"]["id"] == ident)


def m_per_deg_lon(lat):
    return geodesy.parallel_radius_m(lat) * math.pi / 180.0


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 50.95, "lon": -1.40, "zoom_m": 5000, "step_m": 5000})
    s.start()
    yield s
    s.store.close()


def place(s, lat, lon, step_m, zoom_m=5000):
    s.world.lat, s.world.lon = lat, lon
    s.world.step_index = s.world.step_list.index(step_m)
    s.world.zoom_index = s.world.zoom_list.index(zoom_m)


def crossed_group(s):
    return next(g for g in s.panel() if g["id"] == "crossed")


def features(s):
    """The group's items, under their layers' headings (P4-T17bf), without the headings or a Run report line."""
    return [i for i in panel_table.walk(crossed_group(s)["items"])
            if not panel_table.is_heading(i["id"]) and not i.get("report")]


def labels(s):
    return [i["label"] for i in features(s)]


def step_east_and_search(s):
    r = s.run("move.east")
    assert r.background, "a move leaves the search to be done in the background"
    return r, s.crossed_now()


def test_a_1_km_step_across_the_river_lists_it_crossed_with_the_earcon_and_nothing_spoken(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    move, done = step_east_and_search(session)
    assert any(l.startswith("River Itchen, crossed") for l in labels(session)), labels(session)
    assert done.earcons == ["crossed_added"]
    assert not done.announcements
    # The crossing is not spoken. The step ends 700 metres past the river, within the near distance at 5 kilometres,
    # so it is what you are near (P6-T21).
    assert [a["text"] for a in move.announcements if "Itchen" in a["text"]] == ["Near the River Itchen"]


def test_a_path_300_metres_from_the_station_lists_it_and_800_metres_does_not(session):
    lat, lon = STATION
    start_lon = lon - 2500 / m_per_deg_lon(lat)
    place(session, lat + 300 / M_PER_DEG_LAT, start_lon, 5000)
    step_east_and_search(session)
    station = [l for l in labels(session) if "Southampton Central" in l]
    assert station and station[0].startswith("Passed nearby to Southampton Central, closest 300 metres"), labels(session)

    place(session, lat + 800 / M_PER_DEG_LAT, start_lon, 5000)
    step_east_and_search(session)
    assert not [l for l in labels(session) if "Southampton Central" in l], labels(session)


def test_the_passed_nearby_distance_can_be_a_fixed_distance(session):
    lat, lon = STATION
    session.run("settings.set", field="passed_nearby", value="fixed")
    session.run("settings.set", field="passed_fixed_m", value=1000)
    place(session, lat + 800 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    step_east_and_search(session)
    assert [l for l in labels(session) if l.startswith("Passed nearby to Southampton Central")], labels(session)


def test_a_5_km_step_over_the_small_lake_lists_it_passed_over(session):
    lake = shapely.geometry.shape(sample("osm:r10303325")["geometry"])
    c = lake.centroid
    place(session, c.y, c.x - 2500 / m_per_deg_lon(c.y), 5000)
    step_east_and_search(session)
    assert any(l.startswith("Longbridge Lake, passed over") for l in labels(session)), labels(session)


def test_an_area_you_end_in_is_not_passed_over(session):
    lake = shapely.geometry.shape(sample("osm:r10303325")["geometry"])
    c = lake.centroid
    place(session, c.y, c.x - 1000 / m_per_deg_lon(c.y), 1000)
    step_east_and_search(session)
    assert any(a.name == "Longbridge Lake" for a in session.areas)
    assert not any(l.startswith("Longbridge Lake") for l in labels(session)), labels(session)


def test_the_list_is_replaced_after_each_move_and_emptied_by_a_jump(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    step_east_and_search(session)
    assert labels(session)
    _, done = step_east_and_search(session)    # 700 m to 1,700 m east: nothing more
    assert labels(session) == [] and done.earcons == []
    assert crossed_group(session)["empty"] == "Nothing crossed or passed on the last move."
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    step_east_and_search(session)
    session.run("goto.set", text="50.95, -1.40")
    assert labels(session) == []


def test_a_layer_that_is_off_or_out_of_its_zoom_range_is_left_out(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    session.run("layers.set", layer="rivers", field="on", value=False)
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    step_east_and_search(session)
    assert not any("Itchen" in l for l in labels(session))
    session.run("layers.set", layer="rivers", field="on", value=True)
    session.run("layers.set", layer="rivers", field="max_zoom_m", value=1000)
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    step_east_and_search(session)
    assert not any("Itchen" in l for l in labels(session))


def test_the_earcon_can_be_switched_off(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    session.run("settings.set", field="earcon_on_crossed_added", value=False)
    session.panel(open=["crossed"])   # open, so the search is not kept until it is (DP234)
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    _, done = step_east_and_search(session)
    assert labels(session) and done.earcons == []


def test_a_newer_move_throws_away_an_unfinished_search(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    session.run("move.east")
    job = session.crossed_job()
    session.run("move.east")                      # before the first search has finished
    assert session.crossed_search(job) is None
    assert session.crossed_finish(job, []).panel_stale is False


def test_a_held_run_lists_what_the_whole_run_crossed(session):
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    place(session, lat, lon - 2200 / m_per_deg_lon(lat), 1000)
    session.run("move.east")                      # the press: 1,200 m west of the river after it
    session.crossed_job()
    for _ in range(3):
        session.run("move.east", held=True, repeat=True)   # the river is crossed on the second
    r = session.release()
    assert r.background
    session.crossed_now()
    assert any(l.startswith("River Itchen, crossed") for l in labels(session)), labels(session)


def test_shift_and_a_number_goes_to_that_group_for_as_many_groups_as_there_are(session):
    """The PO's answer, 8 November 2026: Shift+1 for the first group, Shift+2 for the second, and
    so on, made from the list of groups, so a new group has its key without more code."""
    groups = [g["id"] for g in session.panel()]
    # The PO's order, 19 November 2026 (INF-10, P3-T29a): the Crossing group went, Passed over is the sixth.
    # P4-T8c (21 November 2026): Bookmarks is the eighth, on Shift+8.
    assert groups == ["within", "nearby", "bordering", "contains", "overlapping", "crossed", "search", "bookmarks"]
    for number, group in enumerate(groups, start=1):
        for region in ("map", "panel"):
            assert session.press(f"Shift+{number}", region).focus == {"region": "panel", "group": group,
                                                                       "heading": True}   # P3-T19c
    assert session.press(f"Shift+{len(groups) + 1}", "map") is None   # no ninth group, so no key
    keys = session.keys()   # in no menu (the PO, 30 November 2026): F1 help lists them
    items = {c.name: (c.label, keys.get(c.name, "")) for c in registry.load()}
    assert items["panel.within"] == ("Go to Within", "Shift+1")
    assert items["panel.nearby"] == ("Go to Nearby", "Shift+2")
    assert items["panel.bordering"] == ("Go to Bordering", "Shift+3")
    assert items["panel.contains"] == ("Go to Contained by", "Shift+4")
    assert items["panel.overlapping"] == ("Go to Overlapping", "Shift+5")
    assert items["panel.crossed"] == ("Go to Passed over", "Shift+6")
    assert items["panel.search"] == ("Go to Search", "Shift+7")
    assert "panel.crossing" not in items


def test_the_announcement_does_not_wait_for_the_search(session):
    """NFR-1: the move's own time is the same whatever the search would cost, because it is not done there."""
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    calls = []
    real = session.store.along_path
    session.store.along_path = lambda *a, **k: calls.append(1) or real(*a, **k)
    place(session, lat, lon - 300 / m_per_deg_lon(lat), 1000)
    session.run("move.east")
    assert calls == []


def test_it_works_over_the_north_pole_and_across_the_180_degree_line(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 89.9, "lon": 179.9, "zoom_m": 1000000, "step_m": 25000})
    s.start()
    s.run("orientation.cycle")                    # cardinal facing, north
    r = s.run("move.north")
    assert r.background
    assert s.crossed_now() is not None            # the search runs without an error over the pole
    s.world.lat, s.world.lon = 0.0, 179.99
    s.run("move.east")
    assert s.crossed_now() is not None
    s.store.close()


@pytest.mark.skipif(world_pack_path() is None, reason="the world pack is not built on this computer")
def test_a_100_km_step_across_luxembourg_lists_it_passed_over_on_the_world_pack():
    s = MapSession(packs=[world_pack_path()], saved_state={"lat": 49.75, "lon": 5.4, "zoom_m": 250000,
                                                           "step_m": 100000})
    s.start()
    started = time.perf_counter()
    s.run("move.east")
    s.crossed_now()
    assert any(l.startswith("Luxembourg, passed over") for l in labels(s)), (labels(s), time.perf_counter() - started)
    s.store.close()


def test_details_of_a_listed_river_or_station_give_its_type_and_no_area(session):
    session.set_current_feature("osm:n638908005")
    lines = session.details().splitlines()
    assert lines[:2] == ["Southampton Central", "Type: railway station"]
    assert not any(l.startswith("Area:") for l in lines)


def nearby_labels(s):
    return [i["label"] for i in next(g for g in s.panel() if g["id"] == "nearby")["items"]]


def test_a_place_you_are_at_is_not_nearby(session):
    """P3-T29b, INF-7 (changes P2-T18e, where it was listed "here"): standing on a point, it is left out of
    Nearby, and Nearby still has its count; a place merely near is still listed."""
    session.run("settings.set", field="nearby_count", value=4)   # four others are within 5 kilometres
    place(session, *STATION, 1000)
    session.areas = session._here()
    labels_here = nearby_labels(session)
    assert not [l for l in labels_here if l.startswith("Southampton Central")], labels_here
    assert len(labels_here) == 4, labels_here
    place(session, STATION[0] + 200 / M_PER_DEG_LAT, STATION[1], 1000)   # 200 metres off it, it is nearby
    session.areas = session._here()
    assert [l for l in nearby_labels(session) if l.startswith("Southampton Central, ")], nearby_labels(session)


def test_a_line_you_are_on_is_not_nearby(session):
    """P2-T18e, the PO at 45 N, 100 W: the graticule's 100 degrees west was listed as "100
    degrees west, 0 metres north". A line you are on is not nearby, as an area you are in is not."""
    line = max(sample("osm:r7703089")["geometry"]["coordinates"], key=len)
    lon, lat = line[len(line) // 2]
    place(session, lat, lon, 1000)
    session.areas = session._here()
    assert not [l for l in nearby_labels(session) if l.startswith("River Itchen")], nearby_labels(session)
    place(session, lat, lon + 200 / m_per_deg_lon(lat), 1000)   # 200 metres off it, it is nearby again
    session.areas = session._here()
    assert [l for l in nearby_labels(session) if l.startswith("River Itchen, ")], nearby_labels(session)


def test_a_step_that_ends_on_a_point_lists_it_here(session):
    lat, lon = STATION
    place(session, lat, lon - 1000 / m_per_deg_lon(lat), 1000)
    step_east_and_search(session)
    session.world.lat, session.world.lon = lat, lon   # exactly on it, as the step's own rounding may not be
    assert "Passed nearby to Southampton Central, here" in labels(session), labels(session)


def test_a_place_passed_nearby_says_passed_nearby_to_its_name(session):
    lat, lon = STATION
    place(session, lat + 300 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    step_east_and_search(session)
    assert any(l.startswith("Passed nearby to Southampton Central, closest 300 metres, ") for l in labels(session)), labels(session)


def test_passed_over_has_no_along_the_path_its_subgroups_open_by_distance_and_ctrl_s_goes_round_their_orders(session):
    """P4-T14h (PO, tidy-up 2 desktop 8.3): the order along the path is dropped."""
    lat, lon = STATION
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    step_east_and_search(session)
    first = labels(session)
    assert len(first) > 1, first
    assert crossed_group(session)["label"].endswith(("item", "items"))   # its subgroups have the orders (P6-T105)
    for heading in crossed_group(session)["items"]:   # nearest first under each layer's heading (P4-T17bf)
        assert heading["label"].endswith(", by distance") and "along the path" not in heading["label"]
        opening = [i["distance_m"] for i in heading["children"]]
        assert opening == sorted(opening), opening
    first_heading = crossed_group(session)["items"][0]["id"]
    session.run("panel.select", item=first_heading, group="crossed")
    orders = len(session._subgroup_cycle("crossed", first_heading))   # by size too, for areas and lines
    seen = []
    for _ in range(orders):
        session.run("panel.sort")
        label = crossed_group(session)["items"][0]["label"]
        assert "along the path" not in label and "natural" not in label, label
        seen.append(label.rsplit(", ", 1)[1])
    assert len(set(seen)) == orders and {"by name", "by distance"} <= set(seen), seen
    for _ in range(orders):
        session.run("panel.sort_back")
    assert labels(session) == first


# P4-T17bf (DP233, DP234; ANN-2, INF-10, NFR-1): a subgroup for each layer, a search the web does in parts, and a
# search kept until the group is opened while it is closed and its earcon is off.

def test_passed_over_has_a_heading_for_each_layer_in_the_layer_order(session):
    lat, lon = STATION
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    step_east_and_search(session)
    group = crossed_group(session)
    headings = group["items"]
    assert headings and all(panel_table.is_heading(h["id"]) for h in headings), headings
    order = list(dict.fromkeys(layer.id for layer in session.layers.layers()))
    ids = [h["id"].removeprefix("heading:crossed:") for h in headings]
    assert ids == sorted(ids, key=order.index), ids
    for h in headings:   # "Rivers 1": the layer's name and how many of it
        assert h["label"] == f"{h['name']} {len(h['children'])}, by distance", h["label"]
    assert group["label"].startswith(f"Passed over, {len(features(session))} items")


@pytest.mark.usefixtures("subgroups_open")
def test_a_layer_of_more_than_25_shows_its_nearest_25_then_run_report_holding_them_all(session):
    from types import SimpleNamespace
    from mapcore.store.store import Passed

    lat, lon = session.world.lat, session.world.lon
    many = [Passed(SimpleNamespace(id=f"test:{k}", name=f"Lane {k}", layer="roads"), "crossed",
                   lat + k * 0.0005, lon, 0.0, k) for k in range(30)]
    few = [Passed(SimpleNamespace(id="test:r", name="A river", layer="rivers"), "crossed", lat, lon + 0.01, 0.0, 1.0)]
    session.crossed = many + few
    session._panel_cache = None
    headings = crossed_group(session)["items"]
    roads = next(h for h in headings if h["id"] == "heading:crossed:roads")
    assert roads["label"].endswith(", 25 of 30 shown, by distance")   # P5-T8f
    shown = [c for c in roads["children"] if not c.get("report")]
    assert [c["id"] for c in shown] == [f"test:{k}" for k in range(25)]   # nearest first
    line = roads["children"][-1]
    assert line["report"] and line["label"] == "Run report, 30 items"
    gid, title, values, ids = session._reports.lists[line["id"]]
    assert (gid, len(ids), values["layer"]) == ("crossed", 30, roads["name"])
    rivers = next(h for h in headings if h["id"] == "heading:crossed:rivers")
    assert [c["id"] for c in rivers["children"]] == ["test:r"]


def test_the_web_search_in_parts_finds_what_the_whole_search_finds(session, test_pack):
    lat, lon = STATION
    start = (lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat))
    place(session, *start, 5000)
    step_east_and_search(session)
    whole = labels(session)
    place(session, *start, 5000)
    session.run("move.east")
    parts = 0
    while (r := session.crossed_more(budget_s=0.0)).background:
        parts += 1
    assert parts > 1, "a search of no time hands back at every step"
    assert labels(session) == whole and r.earcons == ["crossed_added"]


def test_a_move_during_the_web_search_drops_it_and_searches_the_new_move(session):
    lat, lon = STATION
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    session.run("move.east")
    assert session.crossed_more(budget_s=0.0).background   # part of the first move's search
    session.run("move.west")   # a key pressed meanwhile: answered at once, the old search dropped
    while session.crossed_more(budget_s=0.0).background:
        pass
    first_gen = session._crossed_gen
    assert session._crossed_run is None and labels(session)
    assert session.crossed_more().background is False and session._crossed_gen == first_gen


def test_the_store_steps_give_what_along_path_gives(session):
    from mapcore.store.store import _run_steps

    lat, lon = STATION
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    session.run("move.east")
    path = session.crossed_job()["path"]
    whole = session.store.along_path(path, 500.0)
    steps = session.store.along_path_steps(path, 500.0)
    assert [(p.area.id, p.kind) for p in _run_steps(steps)] == [(p.area.id, p.kind) for p in whole] and whole


def test_closed_with_its_earcon_off_the_search_waits_until_the_group_is_opened(session):
    """DP234: nothing is searched while you step, so a long hold or a run of taps is never slowed."""
    lat, lon = STATION
    session.run("settings.set", field="earcon_on_crossed_added", value=False)
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    session.panel(open=[])
    r = session.run("move.east")
    assert not r.background and session.crossed_waiting() and not session.crossed_due()
    group = crossed_group(session)
    assert group["filled"] is False and group["label"] == "Passed over" and group["items"] == []
    session.run("move.west")   # the last move only is kept
    path = session._crossed_waiting["path"]
    session.panel(open=["crossed"])   # opened: the shell starts the search
    assert session.crossed_due() and not session.crossed_waiting()
    job = session.crossed_job()
    assert job["path"] == path
    session.crossed_finish(job, session.crossed_search(job))
    assert labels(session)


def test_a_held_key_is_kept_as_one_path_while_the_group_is_closed(session):
    lat, lon = STATION
    session.run("settings.set", field="earcon_on_crossed_added", value=False)
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 1000)
    session.run("move.east", held=True)
    for _ in range(3):
        assert not session.run("move.east", held=True, repeat=True).background
    session.release()
    path = session._crossed_waiting["path"]
    east = geodesy.inverse(*path[0], *path[-1])[0]
    assert 3500 < east < 4500, east   # the four steps of the hold, as one


def test_open_or_with_its_earcon_on_the_search_runs_after_each_move(session):
    lat, lon = STATION
    place(session, lat - 500 / M_PER_DEG_LAT, lon - 2500 / m_per_deg_lon(lat), 5000)
    assert session.run("move.east").background   # the earcon is on at first
    session.run("settings.set", field="earcon_on_crossed_added", value=False)
    session.panel(open=["crossed"])
    assert session.run("move.east").background
