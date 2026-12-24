"""The scan of shape mode (P6-T27; TCH-5, TCH-1, AD-10): each scan row heard as a sweep from left to right, a high
tone over land, a low tone outside, a click at the edge, panned across; Up and Down by a row, stopping at the first
and last; the rows covering what is in view; every row played; the row in words; the number of rows a setting."""
from types import SimpleNamespace

import numpy as np
import pytest
import shapely

from mapcore.session import MapSession
from mapcore.shape import measures as M
from mapcore.shape import scan

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


# Made-up shapes --------------------------------------------------------------------------------------------------

def _square_shape(half_deg=1.0):
    return M.prepare([shapely.box(-half_deg, -half_deg, half_deg, half_deg)], neighbours=[])


def _camera(zoom_m):
    return SimpleNamespace(lat=0.0, lon=0.0, zoom_m=zoom_m, heading=0.0, orientation="north-fixed")


def test_a_row_through_a_square_is_land_in_the_middle_only():
    shape = _square_shape()
    land = scan.land_of(shape)
    # 600 km at 300 px: the window is 1,600 km across, the square about 222 km.
    middle = scan.row(shape, land, _camera(600_000), W, H, number=10, rows=20)
    assert middle.number == 10 and len(middle.inside) == scan.SAMPLES
    runs = middle.runs
    assert len(runs) == 1
    first, after = runs[0]
    assert first > 0 and after < scan.SAMPLES
    assert abs((first + after) / 2 - scan.SAMPLES / 2) <= 1   # centred
    top = scan.row(shape, land, _camera(600_000), W, H, number=1, rows=20)
    assert not top.inside.any()


def test_the_rows_cover_what_is_in_view():
    shape = _square_shape()
    land = scan.land_of(shape)
    # Zoomed in on the square's middle, every sample of every row is over land.
    close = _camera(20_000)
    assert all(scan.row(shape, land, close, W, H, n, 20).inside.all() for n in (1, 10, 20))


def test_a_rows_notes_a_tone_for_each_sample_and_a_click_at_each_edge():
    row = scan.Row(number=3, inside=np.array([False, False, True, True, False]))
    notes = scan.notes(row, start_s=1.0, sweep_s=1.0)
    sounds = [n[0] for n in notes]
    assert sounds == [scan.OUTSIDE, scan.OUTSIDE, scan.EDGE, scan.LAND, scan.LAND, scan.EDGE, scan.OUTSIDE]
    starts = [n[1] for n in notes]
    assert starts == sorted(starts) and starts[0] == 1.0 and starts[-1] == pytest.approx(1.8)
    assert notes[2][1] == notes[3][1] == pytest.approx(1.4)   # the click as the land begins
    directions = [n[2] for n in notes if n[0] != scan.EDGE]
    assert directions == sorted(directions)
    assert directions[0] == pytest.approx(-scan.PAN_DEG + scan.PAN_DEG / 5)
    assert directions[2] == pytest.approx(0.0)   # the middle sample straight ahead
    assert row.runs == [(2, 4)]


def test_a_small_island_between_the_cells_middles_is_heard_and_its_pitch_is_low():
    """P6-T35: each sample is a cell of the row, heard as land when any land is in it, the higher the more of it is
    land. A thin island, as Shetland in the United Kingdom's top rows, fell between the middle points."""
    shape = _square_shape()
    big = scan.land_of(shape)
    # A sliver of land, a hundredth of a cell wide, off the middle of a cell in the top row.
    camera = _camera(600_000)
    row = scan.row(shape, big, camera, W, H, number=10, rows=20)
    full = [i for i in range(scan.SAMPLES) if row.share[i] > 0.999]
    assert full, "cells wholly over the square are all land"
    edge = [i for i in range(scan.SAMPLES) if 0 < row.share[i] < 0.999]
    assert edge, "a cell the square's edge crosses is part land"
    x0, y0, x1, y1 = shapely.total_bounds(shape.parts[0].geom)
    sliver = shapely.box(x0, y0, x0 + (x1 - x0) / 400, y1)
    thin = shapely.multipolygons([sliver])
    row = scan.row(shape, thin, camera, W, H, number=10, rows=20)
    assert row.inside.sum() == 1 and 0 < row.share.max() < 0.2
    notes = [n for n in scan.notes(row, 0.0, 1.0) if n[0] == scan.LAND]
    assert len(notes) == 1 and 0.5 <= notes[0][3] < 0.6   # nearly an octave below all land
    assert scan.pitch_of(1.0) == 1.0 and scan.pitch_of(0.0) == 0.5


# In shape mode ------------------------------------------------------------------------------------------------------

@pytest.fixture
def s(test_pack):
    session = MapSession(packs=[test_pack], saved_state=dict(KENT))
    session.start()
    session.map_size = (W, H)
    session.press("Ctrl+I")
    while session.shape.working:
        job = session.crossed_job()
        session.crossed_finish(job, session.crossed_search(job))
    yield session
    session.store.close()


def test_down_plays_the_top_row_then_the_next(s):
    r = s.press("Down")
    assert s.shape.row == 1
    notes = r.sweep
    assert notes and all(n["sound"] in (scan.LAND, scan.OUTSIDE, scan.EDGE) for n in notes)
    tones = [n for n in notes if n["sound"] != scan.EDGE]
    assert len(tones) == scan.SAMPLES
    assert [n["at_s"] for n in notes] == sorted(n["at_s"] for n in notes)
    assert tones[0]["pan"] < -0.9 and tones[-1]["pan"] > 0.9
    assert all(n["file"]["event"] == n["sound"] for n in notes)
    s.press("Down")
    assert s.shape.row == 2


def test_up_and_down_stop_at_the_first_and_last_rows(s):
    s.press("Down")
    r = s.press("Up")
    assert s.shape.row == 1 and spoken(r) == ["Top row."] and not r.sweep
    for _ in range(scan.ROWS_DEFAULT + 2):
        r = s.press("Down")
    assert s.shape.row == scan.ROWS_DEFAULT and spoken(r) == ["Bottom row."]


def test_up_at_first_plays_the_top_row_too(s):
    """P6-T33: the scan starts at the top row, whether Up or Down comes first."""
    r = s.press("Up")
    assert s.shape.row == 1 and r.sweep


def test_ctrl_home_and_ctrl_end_go_to_the_top_and_bottom_without_a_scan(s):
    """P6-T34: they only move; the next arrow plays the top row or the bottom row."""
    for _ in range(5):
        s.press("Down")
    r = s.press("Ctrl+End")
    assert not r.sweep and spoken(r) == ["Bottom row."]
    r = s.press("Up")
    assert s.shape.row == scan.ROWS_DEFAULT and r.sweep
    r = s.press("Ctrl+Home")
    assert not r.sweep and spoken(r) == ["Top row."]
    r = s.press("Down")
    assert s.shape.row == 1 and r.sweep


def test_ctrl_space_pauses_a_scan_and_space_goes_on_from_there(s, monkeypatch):
    """P6-T35."""
    now = [100.0]
    s.clock = lambda: now[0]
    whole = s.press("Enter").sweep
    assert whole
    now[0] += 3.0
    r = s.press("Ctrl+Space")
    assert r.sweep == [] and spoken(r) == ["Paused."]
    now[0] += 10.0   # time paused does not count
    r = s.press("Space")
    assert r.sweep and r.sweep[0]["at_s"] >= 0.0 and len(r.sweep) < len(whole)
    gone = [n for n in whole if n["at_s"] >= 3.0]
    assert len(r.sweep) == len(gone)
    assert [n["at_s"] for n in r.sweep] == pytest.approx([n["at_s"] - 3.0 for n in gone], abs=1e-3)
    now[0] += 1.0
    s.press("Ctrl+Space")
    assert s.shape.paused["at"] == pytest.approx(4.0)
    now[0] += 60.0
    s.press("Space")
    now[0] += 60.0   # long finished
    assert spoken(s.press("Ctrl+Space")) == ["No scan playing."]


def test_page_down_while_paused_goes_into_the_ninth_the_scan_had_reached(s):
    now = [0.0]
    s.clock = lambda: now[0]
    rows = s._shape_rows()
    s.press("Enter")
    # Near the end of the last row: the bottom right ninth.
    now[0] = rows * (scan.WHOLE_ROW_S + scan.WHOLE_GAP_S) - scan.WHOLE_GAP_S - 0.02
    s.press("Ctrl+Space")
    r = s.press("Page Down")
    assert spoken(r)[0].endswith("Position 3 across and 3 down in grid 3 by 3.")
    assert s.shape.paused is None


def test_space_plays_the_current_row_again(s):
    r = s.press("Space")
    assert s.shape.row == 1 and r.sweep
    s.press("Down")
    down = s.press("Down")
    assert s.press("Space").sweep == []   # still playing: stopped (P6-T53)
    assert s.press("Space").sweep == down.sweep and s.shape.row == 3
    s.press("Ctrl+End")
    s.press("Space")
    assert s.shape.row == scan.ROWS_DEFAULT


def test_a_new_grid_position_starts_the_scan_at_the_top_row_again(s):
    for _ in range(4):
        s.press("Down")
    s.press("Page Down")
    s.press("Down")
    assert s.shape.row == 1
    s.press("Down")
    s.press("Shift+Left")
    s.press("Up")
    assert s.shape.row == 1


def test_the_middle_rows_cross_the_area(s):
    s.run("shape.row_down")
    middle = scan.ROWS_DEFAULT // 2
    s.shape.row = middle - 1
    r = s.press("Down")
    assert any(n["sound"] == scan.LAND for n in r.sweep)
    assert any(n["sound"] == scan.EDGE for n in r.sweep)


def test_enter_plays_every_row_top_to_bottom(s):
    r = s.press("Enter")
    tones = [n for n in r.sweep if n["sound"] != scan.EDGE]
    assert len(tones) == scan.ROWS_DEFAULT * scan.SAMPLES
    assert tones[scan.SAMPLES]["at_s"] == pytest.approx(scan.WHOLE_ROW_S + scan.WHOLE_GAP_S)
    assert spoken(r) == []


def test_w_says_the_row_in_words(s):
    s.shape.row = scan.ROWS_DEFAULT // 2
    text = spoken(s.press("W"))[0]
    assert text.startswith(f"Row {scan.ROWS_DEFAULT // 2} of {scan.ROWS_DEFAULT}: land from ")
    assert text.endswith(" percent across.")
    s.shape.row = 1
    assert spoken(s.press("W"))[0].startswith("Row 1 of 21: ")
    s.shape.row = None
    assert spoken(s.press("W")) == ["No row yet. Press Down for the top row."]


def test_row_words_for_made_up_rows(s):
    t = s._shape_row_text
    assert t(scan.Row(4, np.zeros(32, bool)), 20) == "Row 4 of 20: no land."
    assert t(scan.Row(4, np.ones(32, bool)), 20) == "Row 4 of 20: land all the way across."
    inside = np.zeros(32, bool)
    inside[8:16] = True
    inside[24:28] = True
    assert t(scan.Row(4, inside), 20) == "Row 4 of 20: land from 25 to 50 percent across, and from 75 to 88 percent across."


def test_the_number_of_rows_is_a_setting(s):
    """To the nearest multiple of 3, as each step closer in divides by 3 (P6-T46)."""
    s.settings.values["shape_scan_rows"] = 10
    s.shape.row = 8
    s.press("Down")
    assert s.shape.row == 9
    assert spoken(s.press("Down")) == ["Bottom row."]
    r = s.press("Enter")
    assert len([n for n in r.sweep if n["sound"] != scan.EDGE]) == 9 * scan.SAMPLES
    s.settings.values["shape_scan_rows"] = 5
    s.press("Up")
    assert s.shape.row == 6   # fewer rows: the row is kept inside them


def test_rows_and_columns_are_set_in_the_listen_group(s):
    """P6-T68: for the raster scan and Roaming alike, each a multiple of 3, or the box says so and stays."""
    for choice in ("scan", "roam"):
        s.run("panel.go", item=f"shape:listen:{choice}", group="shape_listen")
        labels = [i["label"] for i in s.panel()[1]["items"]]
        assert "Rows: 21" in labels and "Columns: 33" in labels
    s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    d = s.run("panel.go", item="shape:listen:columns", group="shape_listen").dialog
    assert d["title"] == "Columns" and [f["id"] for f in d["fields"]] == ["shape_scan_columns"]
    for wrong in (10, 3, 63):
        r = s.run("shape.drive_set_apply", values={"shape_scan_columns": wrong})
        assert r.error == "Enter a multiple of 3, from 6 to 60." and s.settings["shape_scan_columns"] == 33
    r = s.run("shape.drive_set_apply", values={"shape_scan_columns": 60})
    assert spoken(r) == ["Columns: 60."]
    tones = [n for n in s.press("Down").sweep if n["sound"] != scan.EDGE]
    assert len(tones) == 60
    # More columns take longer, so each sound lasts as long as before.
    assert tones[1]["at_s"] == pytest.approx(scan.ROW_S / 33, abs=0.001)
    s.run("shape.drive_set_apply", values={"shape_scan_columns": 6})
    tones = [n for n in s.press("Down").sweep if n["sound"] != scan.EDGE]
    assert len(tones) == 6 and s.shape.row == 1   # from the top again, on the new cells


def test_muted_the_scan_says_so(s):
    s.settings.values["mute"] = True
    r = s.press("Down")
    assert spoken(r) == ["Sound is muted, so the scan has nothing to play."] and not r.sweep


def test_any_other_key_stops_a_sweep_and_leaving_does_too(s):
    s.press("Enter")
    assert s.press("1").sweep == []
    s.press("Down")
    assert s.press("Ctrl+I").sweep == []
    assert s.press("Space").sweep is None   # outside shape mode, nothing to stop


def test_the_scan_waits_for_the_measures(s, monkeypatch):
    s.press("Ctrl+I")
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    s.press("Ctrl+I")
    assert s.shape.working
    assert spoken(s.press("Down")) == [f"Still working out the shape of {s.shape.area.name}."]


def test_the_earcons_are_listed():
    from mapcore.describe import earcon_list

    events = {e["event"] for e in earcon_list()}
    assert {scan.LAND, scan.OUTSIDE, scan.EDGE} <= events


def test_the_rows_tones_fall_a_little_from_top_to_bottom():
    """P6-T36: half an octave from the top row to the bottom; the clicks at the edges keep one pitch."""
    assert scan.row_pitch(1, 20) == pytest.approx(2 ** 0.25)
    assert scan.row_pitch(20, 20) == pytest.approx(2 ** -0.25)
    assert scan.row_pitch(1, 1) == 1.0
    inside = np.array([False, True, True, False])
    top = scan.notes(scan.Row(number=1, inside=inside), 0.0, 1.0, rows=20)
    bottom = scan.notes(scan.Row(number=20, inside=inside), 0.0, 1.0, rows=20)
    for a, b in zip(top, bottom):
        if a[0] == scan.EDGE:
            assert a[3] == b[3] == 1.0
        else:
            assert a[3] / b[3] == pytest.approx(2 ** 0.5)


def test_outlines_that_cross_themselves_are_mended_and_joined(monkeypatch):
    """P6-T46: Canada's shape failed on one. Whether a join fails on such an outline depends on its points, so the
    first join is made to."""
    bow = shapely.Polygon([(0, 0), (2, 2), (2, 0), (0, 2)])
    real, tried = shapely.union_all, []

    def union_all(shapes, **kwargs):
        tried.append(shapes)
        if len(tried) == 1:
            raise shapely.errors.GEOSException("TopologyException")
        return real(shapes, **kwargs)
    monkeypatch.setattr(shapely, "union_all", union_all)
    joined = scan.join([bow, shapely.box(5, 0, 6, 1)])
    assert joined.is_valid and joined.area == pytest.approx(3.0) and len(shapely.get_parts(joined)) == 3
