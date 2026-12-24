"""Shape mode's view (P6-T28; TCH-5, VIS-2, DP332): its colours and brightness in a dialog with OK and Cancel,
turning the view so the long side lies across and back, and the edge's
thickness and colour (P6-T76). All are settings, kept between visits."""
import math

import numpy as np
import pytest

from mapcore import settings as settings_mod
from mapcore.render import themes
from mapcore.session import MapSession
from mapcore.settings import Settings

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def make(test_pack):
    made = []

    def _make(state=KENT, **kw):
        s = MapSession(packs=[test_pack], saved_state=dict(state), **kw)
        s.start()
        s.map_size = (W, H)
        made.append(s)
        return s

    yield _make
    for s in made:
        s.store.close()


def in_shape_mode(s):
    r = s.press("Ctrl+I")
    while r.background:
        job = s.crossed_job()
        if job is None:
            break
        r = s.crossed_finish(job, s.crossed_search(job))
    assert s.shape is not None and s.shape.measures is not None
    return s


# The settings -------------------------------------------------------------------------------------------------

def test_the_view_settings_are_kept_with_the_rest_but_not_in_the_settings_dialog():
    ids = ("shape_colour", "shape_brightness", "shape_background", "shape_background_brightness",
           "shape_edge_colour", "shape_edge_brightness", "shape_edge_thickness", "shape_turned")
    d = Settings().to_dict()["values"]
    for i in ids:
        assert i in d
    assert (d["shape_colour"], d["shape_background"], d["shape_brightness"]) == ("yellow", "black", 100)
    assert not d["shape_turned"] and (d["shape_edge_thickness"], d["shape_edge_colour"]) == ("1", "yellow")
    in_dialog = {f["id"] for tab in settings_mod.schema()["tabs"] for f in tab["fields"]}
    assert not in_dialog & set(ids)
    again = Settings.from_dict({"values": {"shape_colour": "cyan", "shape_turned": True}})
    assert again["shape_colour"] == "cyan" and again["shape_turned"]
    assert again["shape_edge_colour"] == "cyan"   # saved before the edge had a colour of its own (P6-T76)
    both = Settings.from_dict({"values": {"shape_colour": "cyan", "shape_edge_colour": "red"}})
    assert both["shape_edge_colour"] == "red"
    # Settings saved with the old thicker outline and slice lines (P6-T76): the first is an edge of 3.
    old = Settings.from_dict({"values": {"shape_thick": True, "shape_slices": True}})
    assert old["shape_edge_thickness"] == "3" and "shape_slices" not in old.values
    assert Settings.from_dict({"values": {"shape_thick": False}})["shape_edge_thickness"] == "1"


def test_brightness_dims_a_colour():
    assert themes.dimmed("#ffff00", 100) == "#ffff00"
    assert themes.dimmed("#ffff00", 50) == "#808000"
    assert themes.dimmed("#ffffff", 10) == "#1a1a1a"


# The colours dialog ------------------------------------------------------------------------------------------

def test_t_opens_the_colours_dialog_with_ok_and_cancel(make):
    s = in_shape_mode(make())
    d = s.press("T").dialog
    assert d["kind"] == "fields" and d["submit"] == "shape.view_apply"
    assert d["ok"] == "OK" and d["cancel"] == "Cancel"
    assert [f["id"] for f in d["fields"]] == ["shape_colour", "shape_brightness", "shape_edge_colour",
                                              "shape_edge_brightness", "shape_background",
                                              "shape_background_brightness"]
    assert [f["label"] for f in d["fields"]] == [
        "Foreground colour", "Foreground brightness, in percent", "Edge colour", "Edge brightness, in percent",
        "Background colour", "Background brightness, in percent"]
    assert d["fields"][0]["value"] == "yellow" and d["fields"][0]["kind"] == "choice"
    # Nothing changes until OK: opening it, or Cancel, which runs nothing, keeps the colours.
    assert s.settings["shape_colour"] == "yellow"


def test_ok_keeps_the_colours_and_redraws(make):
    s = in_shape_mode(make())
    r = s.run("shape.view_apply", values={"shape_colour": "white", "shape_brightness": 80,
                                             "shape_edge_colour": "red", "shape_edge_brightness": 50,
                                             "shape_background": "dark_blue", "shape_background_brightness": 100})
    assert r.error is None and r.redraw and r.settings_changed
    assert spoken(r) == ["Colours kept."]
    assert s.settings["shape_colour"] == "white" and s.settings["shape_brightness"] == 80
    frame = s.scene(W, H)
    assert s._shape_theme()["plain_land"] == themes.dimmed("#ffffff", 80)
    assert frame["current_style"]["stroke"] == themes.dimmed(themes.palette()["red"], 50)
    assert frame["background"] == "#00008b"


def test_any_colours_may_be_chosen_however_close_together(make):
    # The PO leaves it to the user (P6-T77): nothing is refused, even the same colour twice.
    s = in_shape_mode(make())
    r = s.run("shape.view_apply", values={"shape_background": "yellow"})
    assert r.error is None and spoken(r) == ["Background colour: yellow."]
    assert s.settings["shape_background"] == s.settings["shape_colour"] == "yellow"


# Turning the view (DP332) -------------------------------------------------------------------------------------

def test_turning_the_view_puts_the_long_side_across_and_back(make):
    s = in_shape_mode(make())
    m = s.shape.measures
    r = s.press("V")
    assert s.settings["shape_turned"] and r.redraw and r.settings_changed
    assert s.shape.heading == pytest.approx((m.long_bearing - 90.0) % 360.0)
    said = spoken(r)[0]
    assert said.startswith("View turned so the long side lies across: ")
    # The long side's two ends are on the left and the right of the view.
    frame = s.scene(W, H)
    xy = frame["coords"].reshape(-1, 2)
    width, height = np.ptp(xy[:, 0]), np.ptp(xy[:, 1])
    assert width >= height * 0.95
    r = s.press("V")
    assert not s.settings["shape_turned"] and s.shape.heading == 0.0
    assert spoken(r) == ["North at the top again."]


def test_a_turned_view_is_kept_for_the_next_visit_and_said_on_entering(make):
    s = make()
    s.settings.set("shape_turned", True)
    r = s.press("Ctrl+I")
    assert "turned so the long side lies across" in spoken(r)[0]
    in_progress = s.shape
    while r.background:
        job = s.crossed_job()
        if job is None:
            break
        r = s.crossed_finish(job, s.crossed_search(job))
    assert in_progress.heading == pytest.approx((in_progress.measures.long_bearing - 90.0) % 360.0)


def test_moving_a_turned_view_goes_the_way_the_arrow_points_on_screen(make):
    s = in_shape_mode(make())
    s.press("V")
    s.press("Page Down")
    heading = s.shape.heading
    before = (s.shape.lat, s.shape.lon)
    r = s.press("Shift+Up")
    from mapcore.geo import geodesy
    assert spoken(r) == ["2 across, 1 down."]   # the top of the screen, not north (P6-T32)
    _d, bearing, _b = geodesy.inverse(before[0], before[1], s.shape.lat, s.shape.lon)
    assert abs(((bearing - heading) + 180.0) % 360.0 - 180.0) < 5.0


def test_the_scan_rows_follow_the_turned_view(make):
    s = in_shape_mode(make())
    rows = s._shape_rows()
    north = [list(s._shape_scan_row(n).inside) for n in range(1, rows + 1)]
    s.press("V")
    if abs((s.shape.heading + 180.0) % 360.0 - 180.0) > 5.0:   # turned by more than a sliver, either way
        turned = [list(s._shape_scan_row(n).inside) for n in range(1, rows + 1)]
        assert north != turned


# The edge (P6-T76) --------------------------------------------------------------------------------------------

def test_the_edge_is_from_0_to_5_and_o_opens_its_box(make):
    s = in_shape_mode(make())
    one = s.scene(W, H)["current_style"]
    d = s.press("O").dialog
    assert d["title"] == "Edge thickness" and d["submit"] == "shape.view_apply"
    [field] = d["fields"]
    assert field["kind"] == "choice" and field["value"] == "1"
    assert [c[1] for c in field["choices"]] == ["0, no edge", "1", "2", "3", "4", "5"]
    r = s.run("shape.view_apply", values={"shape_edge_thickness": "5"})
    assert spoken(r) == ["Edge thickness: 5."] and r.redraw and r.settings_changed and r.panel_stale
    assert s.scene(W, H)["current_style"]["width"] == 5 * one["width"]
    # None: a hair line in the foreground's colour, whatever the edge's, so a speck of an island still shows.
    s.run("shape.view_apply", values={"shape_edge_colour": "red"})
    r = s.run("shape.view_apply", values={"shape_edge_thickness": "0"})
    assert spoken(r) == ["Edge thickness: 0, no edge."]
    style = s.scene(W, H)["current_style"]
    assert (style["stroke"], style["width"]) == ("#ffff00", 1)


def test_the_slice_lines_are_gone(make):
    s = in_shape_mode(make())
    s.press("S")   # no key of shape mode's now
    assert s.scene(W, H)["network"] is None and "shape_slices" not in s.settings.values


# The panel ---------------------------------------------------------------------------------------------------

def view_group(s):
    return next(g for g in s.panel() if g["id"] == "shape_view")


def test_the_panel_has_the_view_choices(make):
    s = in_shape_mode(make())
    items = view_group(s)["items"]
    assert [i["label"] for i in items] == ["Turn the view so the long side lies across: off", "Edge thickness: 1",
                                           "Colours and brightness"]
    colours = items[2]
    assert colours["expandable"]
    assert [c["label"] for c in colours["children"]] == [
        "Foreground colour: yellow", "Foreground brightness: 100 percent", "Edge colour: yellow",
        "Edge brightness: 100 percent", "Background colour: black", "Background brightness: 100 percent"]
    assert {c["level"] for c in colours["children"]} == {2}


def test_each_item_of_the_view_opens_a_box_of_its_own(make):
    s = in_shape_mode(make())
    items = view_group(s)["items"]
    for item in [items[1], *items[2]["children"]]:
        d = s.run("panel.go", item=item["id"]).dialog
        assert d["title"] == item["label"].split(":")[0] and len(d["fields"]) == 1
    r = s.run("shape.view_apply", values={"shape_edge_colour": "dark_blue"})
    assert spoken(r) == ["Edge colour: dark blue."]
    assert view_group(s)["items"][2]["children"][2]["label"] == "Edge colour: dark blue"
    assert s.settings["shape_colour"] == "yellow"
