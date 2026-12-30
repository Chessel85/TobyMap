"""A road, a railway or a river in shape mode (P6-T96; TCH-5): its main route through carriageways, side channels and
gaps; its measures; the raster scan and Roaming either high or low; and driving, following and tracing along it."""
import math

import numpy as np
import pytest
import shapely

from mapcore.describe import templates
from mapcore.session import MapSession
from mapcore.shape import line as L
from mapcore.shape import scan as S

TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}
KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600


def spoken(r):
    said = [a["text"] for a in r.announcements if a["channel"] == "speech"]
    return said + ([r.voice["text"]] if r.voice is not None and r.voice["text"] not in said else [])


def lines(*of):
    return [shapely.LineString(points) for points in of]


def long(xy):
    return float(np.hypot(*np.diff(xy, axis=0).T).sum())


# The main route -------------------------------------------------------------------------------------------------

def test_a_motorway_is_followed_once_not_out_on_one_carriageway_and_back_on_the_other():
    # Two carriageways 30 metres apart that meet at the west end only: the ends furthest apart along them are both east.
    way, ring, gaps = L.route(lines([(0, 0), (4000, 0), (10000, 0)], [(10000, 30), (6000, 30), (0, 0)]))
    assert not ring and gaps == []
    assert 9_990 <= long(way) <= 10_100
    assert way[0][0] < 100 and way[-1][0] > 9_900   # from its west end


def test_a_road_taller_than_it_is_wide_starts_at_its_north_end():
    way, _ring, _gaps = L.route(lines([(0, 0), (500, 9000)]))
    assert tuple(way[0]) == (500, 9000) and tuple(way[-1]) == (0, 0)


def test_a_river_is_followed_the_way_it_flows_past_its_side_channels():
    stem = [(9000, 0), (6000, 500), (3000, 0), (0, 0)]   # it flows west
    side = [(6000, 500), (4500, 1500), (3000, 0)]
    way, ring, _gaps = L.route(lines(stem, side), flows=True)
    assert not ring and way.tolist() == [list(p) for p in stem]


def test_a_gap_is_crossed_and_told_and_a_pack_tiles_cut_is_not():
    way, _ring, gaps = L.route(lines([(0, 0), (4000, 0)], [(4003, 0), (6000, 0)], [(7500, 0), (9000, 0)]))
    assert long(way) == pytest.approx(9000, abs=5)
    assert gaps == [pytest.approx(1500, abs=2)]


@pytest.mark.parametrize("missing", [0, 1])   # one with a small break is a ring still
def test_a_ring_road_is_gone_once_round_clockwise_from_its_top(missing):
    def circle(radius):
        turn = np.linspace(0, 2 * math.pi, 361)[:361 - 2 * missing]
        return [(radius * math.cos(a), radius * math.sin(a)) for a in turn]
    way, ring, _gaps = L.route(lines(circle(5000), circle(5030)))
    assert ring and tuple(way[0]) == tuple(way[-1])
    assert long(way) == pytest.approx(2 * math.pi * 5000, rel=0.02)
    assert way[0][1] > 4_990
    assert way[len(way) // 4][0] > 4_000   # clockwise: a quarter of the way round is east


def test_a_long_dual_carriageway_that_meets_at_both_ends_is_not_a_ring():
    _way, ring, _gaps = L.route(lines([(0, 0), (4000, 25), (8000, 0)], [(8000, 0), (4000, -25), (0, 0)]))
    assert not ring


# The measures ---------------------------------------------------------------------------------------------------

def test_a_line_due_east_has_its_measures_with_no_height():
    m = L.measure(L.prepare(lines([(0.0, 0.0), (0.5, 0.0), (1.0, 0.0)])), 111_000.0)
    said = L.describe(m)
    assert said[0]["words"] == "It runs east and west, with hardly any height."
    assert said[1]["words"] == "Nearly straight: 110 kilometres along the main route, running east."
    assert not any("ratio" in n for n in said[0]["numbers"])


def test_only_a_line_that_does_not_go_round_the_globe_has_a_shape():
    assert L.fits({"bbox": [-1.4, 50.9, -0.4, 51.4]}) and L.fits({"bbox": [170.0, 0.0, -170.0, 1.0]})
    assert not L.fits({"bbox": [-180.0, 0.0, 180.0, 0.0]}) and not L.fits({})


# In shape mode --------------------------------------------------------------------------------------------------

@pytest.fixture
def town(test_network_pack):
    """Shape mode on the longest road of the made-up town, with a clock the test moves."""
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    s.map_size = (W, H)
    s.now = 1000.0
    s.clock = lambda: s.now
    roads = {link.feature for link in links(s) if link.feature}
    road = max((s.store.feature(f) for f in roads), key=s.store.length_km)
    s._go_to(road.record["point"][1], road.record["point"][0], None, None)
    s.set_current_feature(road.id)
    s.road = road
    s.said = spoken(s.press("Ctrl+I"))
    yield s
    s.store.close()


def links(s):
    nets, out = s.store.network, {}
    for x, y in s.store.packs[0].network_tiles("roads"):
        rec = nets._record(0, "roads", x, y)
        for number in rec.links.tolist():
            out.setdefault(number, nets.link_near(0, "roads", number, x, y))
    return list(out.values())


def choose(s, way):
    return spoken(s.run("panel.go", item=f"shape:listen:{way}", group="shape_listen"))


def go_on(s, most=5000):
    said = []
    while s.shape.drive is not None and most:
        s.now += max(s.shape_drive_due(), 0.01)
        said += spoken(s.run("shape.drive_step"))
        most -= 1
    return said


def test_ctrl_i_on_a_road_shows_its_shape(town):
    assert town.shape.area.id == town.road.id and town.shape.line
    assert town.said[0].startswith(f"Shape mode: {town.road.name}. North at the top; scale ")
    assert spoken(town.press("2"))[0].split(": ")[1].startswith(("6", "7", "8", "9", "1", "2", "3", "4", "5"))
    assert "along the main route" in spoken(town.press("2"))[0]
    assert [g["label"].split(",")[0] for g in town.panel()] == [
        f"Showing {town.road.name}", "Listen", f"Measures of {town.road.name}", "View"]
    frame = town.scene(W, H)
    assert len(frame["line_runs"]) > 1 and set(frame["line_area"]) == {town.road.id}
    assert frame["line_styles"][0] == {"stroke": "#ffff00", "width": 4}


def test_the_scan_of_a_road_is_high_or_low_with_nothing_between_and_no_clicks(town):
    town.settings.set("shape_scan_rows", 21)
    heard = set()
    for number in range(1, 22):
        r = town.run("shape.row_down") if number > 1 else town.press("Down")
        high = {n["pitch"] for n in r.sweep if n["sound"] == S.LAND}
        low = {n["pitch"] for n in r.sweep if n["sound"] == S.OUTSIDE}
        assert len(high) <= 1 and len(low) <= 1
        heard |= {n["sound"] for n in r.sweep}
    assert heard == {S.LAND, S.OUTSIDE}


def test_a_scan_row_in_words_says_the_line_not_land(town):
    said = []
    for _ in range(21):
        town.press("Down")
        said += spoken(town.press("W"))
    assert len(said) == 21 and not any("land" in t for t in said)
    assert any(": the line from " in t or t.endswith(": the line all the way across.") for t in said)


def test_a_nearly_straight_road_is_not_stretched_to_the_whole_height_of_the_sound(town):
    assert L.with_room((0, 10, 100, 12)) == (0, -1.5, 100, 23.5)
    assert L.with_room((0, 0, 100, 60)) == (0, 0, 100, 60)
    x0, y0, x1, y1 = town.shape.extent
    assert min(x1 - x0, y1 - y0) >= 0.249 * max(x1 - x0, y1 - y0)


@pytest.mark.parametrize("way, chosen", [("trace", "Tracing the line. "), ("drive", "Driving. "),
                                         ("follow", "Following a beacon. ")])
def test_each_way_along_a_road_goes_from_its_start_to_its_end(town, way, chosen):
    assert choose(town, way)[0].startswith(chosen)
    assert spoken(town.press("Ctrl+End")) == ["Half way along the main route."]
    assert spoken(town.press("Ctrl+Home")) == ["Start of the main route."]
    town.press("Space")
    drive = town.shape.drive
    assert drive.at_m < 0.2 * drive.length_m
    said = go_on(town)
    assert town.shape.drive is None, "it came to the end"
    assert not any("o'clock" in t or "Coast" in t or "start" in t for t in said)
    assert (said[-1:] == ["End of the main route."]) if way != "trace" else said == []


def test_closer_in_only_the_road_in_view_is_traced(town):
    choose(town, "trace")
    town.run("shape.zoom_in")
    s = town.shape
    whole = long(s.shape.line.route)
    for col in range(3):
        for row in range(3):
            s.grid_col, s.grid_row = col, row
            s.place(W, H)
            s.drive = None
            r = town.press("Space")
            if s.drive is None:
                assert spoken(r) == ["None of the main route is in view."]
            else:
                assert 0 < long(s.drive.xy) < whole


def test_roaming_a_road_beeps_high_on_it_and_pulses_faster_near_it(town):
    choose(town, "roam")
    assert not any(i["label"].startswith("What you hear") for g in town.panel() for i in g["items"])
    for heard in ("share", "cell", "point"):
        town.settings.set("shape_roam_heard", heard)
        sounds = set()
        for row in range(town._shape_rows()):
            for col in range(town._shape_columns()):
                town._shape_roam_put(col, row)
                sounds.add(town._shape_roam_note()["sound"])
        assert sounds == {S.LAND, S.OUTSIDE}, heard
    from mapcore.shape.roam import PULSE_NEAR_S

    lat, lon = town.shape.shape.projection.inverse(*town.shape.shape.line.route[0])
    town._shape_roam_cell()
    town.shape.roam = (*town.shape.roam[:3], (lat, lon))
    assert town._shape_roam_pulse()["interval_s"] == pytest.approx(PULSE_NEAR_S, abs=0.01)


def test_f1_and_the_key_describer_use_a_lines_words(town):
    text = str(town.press("F1").dialog or "") + " ".join(spoken(town.press("F1")))
    assert "Say the measure Length and bends" in text and "Shape and outline" not in text


def test_an_areas_words_are_as_they_were(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    s.map_size = (W, H)
    s.press("Ctrl+I")
    assert not s.shape.line and s._shape_said("drive.choices.trace") == "Tracing the edge"
    s.store.close()


def test_every_word_of_a_line_stands_for_one_of_an_areas():
    def names(node, path=""):
        for key, value in node.items():
            yield from names(value, f"{path}{key}.") if isinstance(value, dict) else [path + key]
    mode = templates()["shape_mode"]
    usual = set(names({k: v for k, v in mode.items() if k != "line"}))
    own = {n for n in names(mode["line"]) if not n.startswith("labels.")}
    assert own - usual == {"drive.end"}
