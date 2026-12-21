"""Shape mode's view (P6-T28; TCH-5, VIS-2, DP332): its colours and brightness in a dialog with OK and Cancel,
colours too close together refused (7 to 1), turning the view so the long side lies across and back, a thicker
outline, and the 10 slice lines. All are settings, kept between visits."""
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
           "shape_turned", "shape_thick", "shape_slices")
    d = Settings().to_dict()["values"]
    for i in ids:
        assert i in d
    assert (d["shape_colour"], d["shape_background"], d["shape_brightness"]) == ("yellow", "black", 100)
    assert not (d["shape_turned"] or d["shape_thick"] or d["shape_slices"])
    in_dialog = {f["id"] for tab in settings_mod.schema()["tabs"] for f in tab["fields"]}
    assert not in_dialog & set(ids)
    again = Settings.from_dict({"values": {"shape_colour": "cyan", "shape_turned": True}})
    assert again["shape_colour"] == "cyan" and again["shape_turned"]


def test_brightness_dims_a_colour():
    assert themes.dimmed("#ffff00", 100) == "#ffff00"
    assert themes.dimmed("#ffff00", 50) == "#808000"
    assert themes.dimmed("#ffffff", 10) == "#1a1a1a"


# The colours dialog ------------------------------------------------------------------------------------------

def test_t_opens_the_colours_dialog_with_ok_and_cancel(make):
    s = in_shape_mode(make())
    d = s.press("T").dialog
    assert d["kind"] == "fields" and d["submit"] == "shape.colours_apply"
    assert d["ok"] == "OK" and d["cancel"] == "Cancel"
    assert [f["id"] for f in d["fields"]] == ["shape_colour", "shape_brightness", "shape_background",
                                              "shape_background_brightness"]
    assert d["fields"][0]["value"] == "yellow" and d["fields"][0]["kind"] == "choice"
    # Nothing changes until OK: opening it, or Cancel, which runs nothing, keeps the colours.
    assert s.settings["shape_colour"] == "yellow"


def test_ok_keeps_the_colours_and_redraws(make):
    s = in_shape_mode(make())
    r = s.run("shape.colours_apply", values={"shape_colour": "white", "shape_brightness": 80,
                                             "shape_background": "dark_blue", "shape_background_brightness": 100})
    assert r.error is None and r.redraw and r.settings_changed
    assert spoken(r) == ["Colours kept."]
    assert s.settings["shape_colour"] == "white" and s.settings["shape_brightness"] == 80
    frame = s.scene(W, H)
    assert frame["current_style"]["stroke"] == themes.dimmed("#ffffff", 80)
    assert frame["background"] == "#00008b"


def test_colours_too_close_together_are_refused_and_nothing_changes(make):
    s = in_shape_mode(make())
    r = s.run("shape.colours_apply", values={"shape_colour": "yellow", "shape_brightness": 30,
                                             "shape_background": "black", "shape_background_brightness": 100})
    ratio = themes.contrast(themes.dimmed("#ffff00", 30), "#000000")
    assert ratio < 7
    assert r.error == (f"The shape and the background are too close together: {ratio:.1f} to 1. "
                       "They need at least 7 to 1.")
    assert s.settings["shape_brightness"] == 100 and not r.settings_changed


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
    from mapcore.shape import measures as M
    assert spoken(r) == [f"View moved {M._point(heading, 8)}."]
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


# The thicker outline and the slice lines ----------------------------------------------------------------------

def test_the_thicker_outline(make):
    s = in_shape_mode(make())
    thin = s.scene(W, H)["current_style"]["width"]
    r = s.press("O")
    assert spoken(r) == ["Thicker outline on."] and s.settings["shape_thick"]
    assert s.scene(W, H)["current_style"]["width"] == 3 * thin
    assert spoken(s.press("O")) == ["Thicker outline off."]


def test_the_slice_lines(make):
    s = in_shape_mode(make())
    assert s.scene(W, H)["network"] is None
    r = s.press("S")
    assert spoken(r) == ["Slice lines shown."] and s.settings["shape_slices"]
    net = s.scene(W, H)["network"]
    assert net is not None and net["junction"] is None
    assert len(net["runs"]) - 1 == 11   # the lines that cut it into 10 slices, both ends with them
    m = s.shape.measures
    assert len(m.slice_lines) == 11 and all(len(line) >= 2 for line in m.slice_lines)
    # The lines are drawn in the background colour, with the shape's colour round them, so they show on both.
    assert net["style"]["stroke"] == "#000000" and net["style"]["halo"] == "#ffff00"
    assert spoken(s.press("S")) == ["Slice lines hidden."]
    assert s.scene(W, H)["network"] is None


def test_the_slice_lines_run_across_the_long_side():
    from mapcore.shape import measures as M
    import shapely
    from shapely import affinity
    rect = [affinity.rotate(shapely.box(-2, -0.5, 2, 0.5), 60, origin=(0, 0))]
    m = M.measure(M.prepare(rect, []))
    first, last = m.slice_lines[0], m.slice_lines[-1]
    from mapcore.geo import geodesy
    mid = lambda line: ((line[0][0] + line[-1][0]) / 2, (line[0][1] + line[-1][1]) / 2)
    d, bearing, _b = geodesy.inverse(*mid(first), *mid(last))
    assert d == pytest.approx(m.long_m, rel=0.02)
    assert min(abs(bearing - 30.0), abs(bearing - 210.0)) < 2.0
    assert (m.centre_lat, m.centre_lon) == pytest.approx((0.0, 0.0), abs=0.01)


# The panel ---------------------------------------------------------------------------------------------------

def test_the_panel_has_the_view_choices(make):
    s = in_shape_mode(make())
    group = next(g for g in s.panel() if g["id"] == "shape_view")
    labels = [i["label"] for i in group["items"]]
    assert labels == ["Turn the view so the long side lies across: off", "Thicker outline: off",
                      "Slice lines: off", "Colours and brightness"]
    s.run("panel.go", item="shape:view:slices")
    assert s.settings["shape_slices"]
    group = next(g for g in s.panel() if g["id"] == "shape_view")
    assert group["items"][2]["label"] == "Slice lines: on"
