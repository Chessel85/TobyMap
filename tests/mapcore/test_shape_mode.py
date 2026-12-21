"""Shape mode (P6-T26; TCH-5, VIS-2, ACC-7, DP331 to DP334): Ctrl+I enters it on the current area, its own keys,
the view fitted to the area, the Information panel's measures and choices, and leaving back where you were. It
replaces Isolate, on the same key."""
import pytest

from mapcore.commands import registry
from mapcore.session import MapSession
from mapcore.shape import mode as mode_mod

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
FIJI = {"lat": -16.5, "lon": 179.99, "zoom_m": 1000000, "step_m": 1000}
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


def finish_background(s, r):
    """The shell's background worker: the measures' work, done at once."""
    while r.background:
        job = s.crossed_job()
        if job is None:
            break
        r = s.crossed_finish(job, s.crossed_search(job))
    return r


def test_ctrl_i_enters_shape_mode_on_the_current_area_and_says_so(make):
    s = make()
    area = s._shape_area()
    r = s.press("Ctrl+I")
    said = spoken(r)[0]
    assert said.startswith(f"Shape mode: {area.name}. North at the top; the view is ")
    assert said.endswith("Press M for every measure, Ctrl+I to leave.")
    assert s.shape is not None and s.shape.area.id == area.id
    assert s.toggles()["shape.toggle"]
    assert r.redraw and r.panel_stale and r.menus_changed
    assert s.map_label() == f"Shape mode: {area.name}"
    assert s.shape_view() == {"panel": True, "close": "Close shape mode", "name": area.name}


def test_the_measures_are_said_when_shape_mode_opens(make):
    s = make()
    r = finish_background(s, s.press("Ctrl+I"))
    assert s.shape.described, "the measures are worked out"
    first = s.shape.described[0]["words"]
    assert any(first in t for t in spoken(r)) or any("The shape of" in t for t in spoken(r))
    assert spoken(s.press("1")) == [first]
    every = spoken(s.press("M"))[0]
    assert every == " ".join(d["words"] for d in s.shape.described)


def test_a_large_area_is_worked_out_in_the_background(make, monkeypatch):
    s = make()
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    r = s.press("Ctrl+I")
    assert r.background and "Working out its shape." in spoken(r)[0]
    assert s.shape.working
    assert spoken(s.press("M")) == [f"Still working out the shape of {s.shape.area.name}."]
    groups = s.panel()
    assert groups[0]["empty"] == "Working out the shape." and not groups[0]["items"]
    job = s.crossed_job()
    assert job is not None and job.get("shape")
    done = s.crossed_finish(job, s.crossed_search(job))
    assert spoken(done)[0].startswith(f"The shape of {s.shape.area.name} is worked out.")
    assert done.panel_stale and not s.shape.working and s.shape.described


def test_the_web_worker_does_the_background_work_in_parts(make, monkeypatch):
    s = make(platform="web")
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    s.press("Ctrl+I")
    r = s.crossed_more(budget_s=0.0)
    while r.background and r == s.Response(background=True):
        r = s.crossed_more(budget_s=0.0)
    assert s.shape.described and r.panel_stale


def test_background_work_for_an_earlier_visit_is_dropped(make, monkeypatch):
    s = make()
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    s.press("Ctrl+I")
    job = s.crossed_job()
    s.press("Ctrl+I")   # left before it was done
    assert s.shape is None
    assert s.crossed_search(job) is None
    assert spoken(s.crossed_finish(job, None)) == []


def test_it_starts_on_the_whole_area_fitted_to_the_window(make):
    s = make()
    s.press("Ctrl+I")
    area = s.shape.area
    lat, lon = mode_mod.box_centre(area.record["bbox"])
    assert (s.shape.lat, s.shape.lon) == pytest.approx((lat, lon))
    w_m, h_m = mode_mod.geodesy.box_size_m(area.record["bbox"])
    across = s.shape.across_m(W)
    assert across >= w_m and s.shape.zoom_m * H / mode_mod.ZOOM_RADIUS_PX >= h_m * 0.999
    assert across < 2 * max(w_m, h_m * W / H)   # fitted, not far out


def test_the_view_shows_only_the_area_in_shape_modes_colours(make):
    s = make(FIJI)
    everything = s.scene(W, H)
    s.press("Ctrl+I")
    fiji = s.shape.area
    frame = s.scene(W, H)
    assert set(frame["shape_area"]) == {fiji.id}
    assert len(set(everything["shape_area"])) > 1
    xy = frame["coords"].reshape(-1, 2)
    # Both sides of the 180 degree line are drawn next to each other, in the middle of the window.
    assert xy[:, 0].min() < W / 2 < xy[:, 0].max()
    assert frame["cross"] is None
    s.press("Ctrl+I")
    assert len(set(s.scene(W, H)["shape_area"])) > 1


def test_zoom_and_move_work_within_it(make):
    s = make()
    s.press("Ctrl+I")
    whole = s.shape.zoom_m
    r = s.press("Page Down")
    assert s.shape.zoom_m == pytest.approx(whole / 2) and r.redraw
    assert spoken(r)[0].startswith("The view is ") and spoken(r)[0].endswith(" across.")
    start = (s.shape.lat, s.shape.lon)
    r = s.press("Shift+Up")
    assert s.shape.lat > start[0] and spoken(r) == ["View moved north."]
    for _ in range(30):
        r = s.press("Shift+Up")
    assert spoken(r) == ["The view is at the north edge of the area."]
    assert s.shape.lat == pytest.approx(s.shape.area.record["bbox"][3])
    r = s.press("Home")
    assert s.shape.zoom_m == pytest.approx(whole) and spoken(r)[0].startswith("The whole area again.")
    for _ in range(3):
        r = s.press("Page Up")
    assert spoken(r) == ["The view can go no wider."]
    # The world never moved.
    assert (s.world.lat, s.world.lon) == pytest.approx((KENT["lat"], KENT["lon"]))


def test_the_maps_keys_do_not_work_in_shape_mode(make):
    s = make()
    s.press("Ctrl+I")
    r = s.run("move.north")
    assert spoken(r) == ["Not in shape mode. Press Ctrl+I to leave it."]
    assert (s.world.lat, s.world.lon) == pytest.approx((KENT["lat"], KENT["lon"]))
    assert s.run("zoom.in").redraw   # Zoom in from the Map menu zooms the view
    assert s.command_for_key("C", "map").name == "shape.choice"
    assert s.command_for_key("C", "panel") is None or s.command_for_key("C", "panel").region != "shape"


def test_shape_mode_keys_do_nothing_outside_it(make):
    s = make()
    assert spoken(s.run("shape.measures")) == []
    assert s.command_for_key("C", "map").name == "where.coordinates"


def test_the_panel_lists_the_measures_the_choices_and_the_parts(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    name = s.shape.area.name
    groups = s.panel()
    assert [g["id"] for g in groups] == ["shape_measures", "shape_choice", "shape_parts", "shape_view"]
    measures, choice, parts, _view = groups
    assert measures["label"] == f"Measures of {name}, 7 items"
    titles = ["Long or round", "Compact, solid and smooth", "Tapering", "Balance", "Parts", "Coast and border",
              "Widest point"]
    for item, title, d in zip(measures["items"], titles, s.shape.described):
        assert item["label"] == f"{title}: {d['words']} {d['numbers']}"
    assert choice["label"] == "Show"
    assert [i["label"] for i in choice["items"]] == ["The whole area, chosen", "The largest part"]
    assert parts["items"][0]["label"].startswith("Part 1, the largest: ")
    assert parts["items"][1]["label"].startswith("Part 2: ") and "of the largest part" in parts["items"][1]["label"]
    assert parts["label"].startswith(f"Parts of {name}, ")


def test_c_chooses_the_largest_part_or_the_whole_area_and_one_part_comes_from_the_list(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.measures
    r = finish_background(s, s.press("C"))
    assert s.shape.choice == "largest" and s.shape.measures.parts == 1
    assert spoken(r)[0].startswith("Showing the largest part. ")
    assert s.shape.measures.area_km2 < whole.area_km2
    r = finish_background(s, s.press("C"))
    assert s.shape.choice == "whole" and s.shape.measures.parts == whole.parts
    assert spoken(r)[0].startswith("Showing the whole area. ")
    r = finish_background(s, s.run("panel.go", item="shape:part:2", group="shape_parts"))
    assert s.shape.choice == "part" and s.shape.part == 2 and s.shape.measures.part == 2
    assert spoken(r)[0].startswith("Showing part 2. ")
    assert "chosen" in s.panel()[2]["items"][1]["label"]
    assert s.panel()[1]["items"][-1]["label"] == "Part 2, chosen"
    finish_background(s, s.press("C"))
    assert s.shape.choice == "whole"
    finish_background(s, s.run("panel.go", item="shape:choice:largest", group="shape_choice"))
    assert s.shape.choice == "largest"


def test_the_third_choice_and_shift_c_are_gone(make):
    from mapcore.shape import measures as M

    assert "near" not in M.CHOICES
    assert "shape.choice_back" not in {c.name for c in registry.load()}
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    assert s.command_for_key("Shift+C", "shape") is None


def _drawn_area_m2(s, frame):
    """The land drawn, in the shape's projection, from the frame's screen points."""
    import numpy as np
    import shapely
    from mapcore.render import globe
    from mapcore.render.scene import view_for

    view = view_for(s.shape.camera(), W, H, heading_up=True)
    xy = frame["coords"].reshape(-1, 2)
    lonlat = []
    for x, y in xy:
        at = globe.from_screen(view, W, H, float(x), float(y))
        lonlat.append((at[1], at[0]))
    return np.array(lonlat)


def test_a_chosen_part_alone_is_drawn_and_the_view_fits_it(make):
    import shapely

    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    whole_zoom = s.shape.zoom_m
    whole_shapes = len(s.scene(W, H)["shapes"]) - 1
    r = finish_background(s, s.run("panel.go", item="shape:part:2", group="shape_parts"))
    assert r.redraw or s.shape.measures is not None
    part = s.shape.shape.parts[1]
    assert s.shape.zoom_m < whole_zoom, "the view is fitted to the part, closer in"
    frame = s.scene(W, H)
    assert 0 < len(frame["shapes"]) - 1 < whole_shapes
    # Every point drawn is on or beside part 2.
    lonlat = _drawn_area_m2(s, frame)
    xy = s.shape.shape.projection.forward(lonlat)
    reach = 0.02 * max(s.shape.across_m(W), 1.0)
    assert shapely.dwithin(part.geom, shapely.points(xy), reach).all()
    # Home fits the part again, and says so.
    s.press("Page Up")
    r = s.press("Home")
    assert spoken(r)[0].startswith("All of part 2 again. The view is ")
    finish_background(s, s.run("panel.go", item="shape:choice:whole", group="shape_choice"))
    assert s.shape.zoom_m == pytest.approx(whole_zoom)
    assert len(s.scene(W, H)["shapes"]) - 1 == whole_shapes
    assert spoken(s.press("Home"))[0].startswith("The whole area again.")


def test_the_scan_hears_only_the_chosen_part(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    s.press("Down")
    whole = s.shape.land.area
    finish_background(s, s.press("C"))
    s.press("Down")
    assert s.shape.land.area == pytest.approx(s.shape.shape.parts[0].geom.area)
    assert s.shape.land.area < whole


def test_the_view_moves_only_within_the_chosen_part(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    finish_background(s, s.run("panel.go", item="shape:part:2", group="shape_parts"))
    west, south, east, north = s.shape.box
    whole = s.shape.area.record["bbox"]
    assert north <= whole[3] + 1e-6 and south >= whole[1] - 1e-6
    s.press("Page Down")
    for _ in range(30):
        r = s.press("Shift+Up")
    assert s.shape.lat == pytest.approx(north)


def test_enter_on_a_measure_says_it(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    r = s.run("panel.go", item="shape:measure:widest", group="shape_measures")
    assert spoken(r) == [s.shape.described[6]["words"]]


def test_shift_and_a_number_go_to_shape_modes_groups(make):
    s = make()
    s.press("Ctrl+I")
    assert s.press("Shift+2").focus == {"region": "panel", "group": "shape_choice", "heading": True}
    assert s.press("Shift+3").focus["group"] == "shape_parts"
    assert s.press("Shift+8").focus["group"] == "shape_view"


def test_the_hide_key_hides_and_shows_the_panel(make):
    s = make()
    s.press("Ctrl+I")
    r = s.press("H")
    assert spoken(r) == ["Information panel hidden."] and r.focus == {"region": "map"}
    assert s.shape_view()["panel"] is False
    assert spoken(s.press("H")) == ["Information panel shown."] and s.shape_view()["panel"]


def test_ctrl_i_and_close_leave_it_back_where_you_were(make):
    s = make()
    s.press("Ctrl+I")
    s.press("Page Down")
    s.press("Shift+Left")
    r = s.press("Ctrl+I")
    assert spoken(r) == ["Left shape mode."] and s.shape is None
    assert (s.world.lat, s.world.lon, s.world.zoom_m) == pytest.approx((KENT["lat"], KENT["lon"], KENT["zoom_m"]))
    assert not s.toggles()["shape.toggle"] and s.shape_view() is None
    s.press("Ctrl+I")
    # The Close button sends the same command, from the Information panel too (ACC-7).
    assert spoken(s.press("Ctrl+I", region="panel")) == ["Left shape mode."]


def test_a_jump_leaves_shape_mode(make):
    s = make()
    s.press("Ctrl+I")
    r = s.run("goto.set", text="51.5, -0.1")
    assert s.shape is None and spoken(r)[0].startswith("Left shape mode. ")


def test_no_area_here_says_so(make):
    s = make({"lat": 0.0, "lon": -150.0, "zoom_m": 1000, "step_m": 1000})
    if s.areas:
        pytest.skip("the test pack has an area here")
    assert spoken(s.press("Ctrl+I")) == ["No area here for shape mode."]
    assert s.shape is None


def test_f1_in_shape_mode_lists_its_keys(make):
    s = make()
    s.press("Ctrl+I")
    text = s.press("F1").dialog["text"]
    assert "Shape mode" in text and "Say every measure: M" in text and "Step north or forward" not in text


def test_isolate_is_gone():
    names = {c.name for c in registry.load()}
    assert "isolate.toggle" not in names and "shape.toggle" in names
    assert registry.by_name("shape.toggle").menu == "Map"
