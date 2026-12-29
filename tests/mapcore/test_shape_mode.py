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
    assert said.startswith(f"Shape mode: {area.name}. North at the top; scale ")
    assert said.endswith("Press Ctrl+I to leave.") and "every measure" not in said
    assert s.shape is not None and s.shape.area.id == area.id
    assert s.toggles()["shape.toggle"]
    assert r.redraw and r.panel_stale and r.menus_changed
    assert s.map_label() == f"Shape mode: {area.name}"
    assert s.shape_view() == {"panel": True, "title": f"Shape mode: {area.name}", "name": area.name, "busy": None,
                              "keys": "shape"}


def test_the_measures_are_said_when_shape_mode_opens(make):
    s = make()
    r = finish_background(s, s.press("Ctrl+I"))
    assert s.shape.described, "the measures are worked out"
    first = s.shape.described[0]["words"]
    assert any(first in t for t in spoken(r)) or any("The shape of" in t for t in spoken(r))
    assert spoken(s.press("1")) == [first]
    assert spoken(s.press("2")) == [s.shape.described[1]["words"]]
    # Tall or wide, and Shape and outline, are the only measures: M and 3 to 7 went (P6-T72, P6-T73).
    assert len(s.shape.described) == 2
    for key in ("M", "3", "4", "5", "6", "7"):
        command = s.command_for_key(key, "map")
        assert command is None or not command.name.startswith("shape."), key
        r = s.press(key)
        assert r is None or not spoken(r), key


def test_a_large_area_is_worked_out_in_the_background(make, monkeypatch):
    s = make()
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 0.0)
    r = s.press("Ctrl+I")
    assert r.background and "Working out its shape." in spoken(r)[0]
    assert s.shape.working
    assert spoken(s.press("1")) == [f"Still working out the shape of {s.shape.area.name}."]
    groups = s.panel()
    assert groups[2]["empty"] == "Working out the shape." and not groups[2]["items"]
    job = s.crossed_job()
    assert job is not None and job.get("shape")
    done = s.crossed_finish(job, s.crossed_search(job))
    assert spoken(done)[0].startswith(f"The shape of {s.shape.area.name} is worked out.")
    assert done.panel_stale and not s.shape.working and s.shape.described


def test_a_large_outline_is_joined_in_the_background_so_the_first_words_come_at_once(make, monkeypatch):
    """P6-T34: the United Kingdom's outline took 12 seconds to join before shape mode said anything."""
    s = make()
    monkeypatch.setattr("mapcore.shape.mode.HEAVY_POINTS", 0)
    monkeypatch.setattr("mapcore.shape.commands.WAIT_S", 60.0)
    r = s.press("Ctrl+I")
    assert r.background and s.shape.working and s.shape.shape is None
    assert "Working out its shape." in spoken(r)[0]
    # P6-T36: the shells click every second while it is worked out, and stop when it is ready.
    busy = s.shape_view()["busy"]
    assert busy["every_ms"] == 1000 and busy["earcon"]["event"] == "shape_working"
    finish_background(s, r)
    assert s.shape.described and s.shape_view()["busy"] is None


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
    """P6-T30: fitted to the land itself, so it touches the top and bottom of the window, or its left and right,
    with only a sliver to spare, and none of it is cut off."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    area = s.shape.area
    assert s.shape.fitted
    x0, y0, x1, y1 = s._shape_land_screen(clamp=False)
    assert x0 >= -1 and y0 >= -1 and x1 <= W + 1 and y1 <= H + 1
    share = max((x1 - x0) / W, (y1 - y0) / H)
    assert 0.95 < share <= 1.0
    lat, lon = mode_mod.box_centre(area.record["bbox"])
    assert abs(s.shape.lat - lat) < 1.0 and abs(s.shape.lon - lon) < 1.0


def test_the_scan_covers_the_land_and_not_the_space_round_it(make):
    """P6-T30: the rows go from the land's top to its bottom, and each from its left edge to its right."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    rows = [s._shape_scan_row(n).inside for n in range(1, s._shape_rows() + 1)]
    assert rows[0].any() or rows[1].any(), "land at the top"
    assert rows[-1].any() or rows[-2].any(), "land at the bottom"
    assert any(r[0] or r[1] for r in rows) and any(r[-1] or r[-2] for r in rows), "land at both sides"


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


def test_the_drawing_reads_only_the_area_itself(make, monkeypatch):
    """P6-T30: shape mode decodes only its area's own entries, never every layer in view and then keeps one,
    which took 8 seconds for the United States in the world pack."""
    from mapcore.render import scene as scene_mod

    s = make(FIJI)
    s.press("Ctrl+I")
    s.scene(W, H)   # the builder made
    looked_up = []
    real = scene_mod.SceneBuilder._feature

    def counting(self, p, number):
        got = real(self, p, number)
        looked_up.append(got[0])
        return got
    monkeypatch.setattr(scene_mod.SceneBuilder, "_feature", counting)
    s._scene._features.clear()
    s.scene(W, H)
    assert looked_up and set(looked_up) == {s.shape.area.id}


def _scale(s, zoom_m):
    from mapcore.describe import words
    return words.distance_text(zoom_m, s._units())


def _arrival_xy(s):
    """Where the view's middle falls in the view shape mode arrived at, in pixels."""
    from types import SimpleNamespace

    from mapcore.render import globe
    from mapcore.render.scene import view_for

    lat, lon, zoom_m = s.shape.arrival
    camera = SimpleNamespace(lat=lat, lon=lon, zoom_m=zoom_m, heading=s.shape.heading,
                             orientation="free" if s.shape.heading else "north-fixed")
    view = view_for(camera, W, H, heading_up=True)
    px, py, _depth = globe.project_points(view, [s.shape.lat], [s.shape.lon])
    r = globe._radius(view, W, H)
    return W / 2 + r * float(px[0]), H / 2 - r * float(py[0])


def test_page_down_divides_the_scale_by_3_into_the_middle_grid_position(make):
    """P6-T32: the shape grid in thirds. Page Down keeps the middle, so it lands on the middle grid position."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.zoom_m
    assert s.shape.arrival == pytest.approx((s.shape.lat, s.shape.lon, whole))
    r = s.press("Page Up")
    assert spoken(r) == ["All of the shape is in view."] and s.shape.zoom_m == pytest.approx(whole)
    r = s.press("Page Down")
    assert r.redraw and s.shape.zoom_m == pytest.approx(whole / 3)
    assert spoken(r) == [f"Scale {_scale(s, whole / 3)}. Position 2 across and 2 down in grid 3 by 3."]
    assert _arrival_xy(s) == pytest.approx((W / 2, H / 2), abs=1.0)
    r = s.press("Page Down")
    assert spoken(r) == [f"Scale {_scale(s, whole / 9)}. Position 5 across and 5 down in grid 9 by 9."]
    assert _arrival_xy(s) == pytest.approx((W / 2, H / 2), abs=1.0)
    # The world never moved.
    assert (s.world.lat, s.world.lon) == pytest.approx((KENT["lat"], KENT["lon"]))


def test_shift_and_an_arrow_move_one_grid_position_and_stop_at_the_edge(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.zoom_m
    x0, y0, x1, y1 = s.shape.extent   # the grid cuts up the land's box, not the window (P6-T46)
    r = s.press("Shift+Up")
    assert r.earcons == ["blocked"] and not spoken(r) and not r.redraw   # no words, as at any other limit (P6-T55)
    s.press("Page Down")
    r = s.press("Shift+Up")
    assert r.redraw and spoken(r) == ["2 across, 1 down."]   # moving says only where (P6-T33)
    assert s.press("Shift+Up").earcons == ["blocked"]
    assert spoken(s.press("Shift+Left")) == ["1 across, 1 down."]
    assert _arrival_xy(s) == pytest.approx((x0 + (x1 - x0) / 6, y0 + (y1 - y0) / 6), abs=2.0)
    assert s.press("Shift+Left").earcons == ["blocked"]
    s.press("Shift+Right")
    assert spoken(s.press("Shift+Right")) == ["3 across, 1 down."]
    assert s.press("Shift+Right").earcons == ["blocked"]
    for _ in range(2):
        s.press("Shift+Down")
    assert s.press("Shift+Down").earcons == ["blocked"]
    s.settings.set("mute", True)   # with no sound to hear, in words
    r = s.press("Shift+Down")
    assert spoken(r) == ["The bottom of the grid."] and not r.earcons
    s.settings.set("mute", False)
    assert _arrival_xy(s) == pytest.approx((x1 - (x1 - x0) / 6, y1 - (y1 - y0) / 6), abs=2.0)
    # Page Down from 3, 3 goes to the middle of it, 8, 8 of 9 by 9; Page Up back to the one it is in.
    assert spoken(s.press("Page Down"))[0].endswith("Position 8 across and 8 down in grid 9 by 9.")
    s.press("Shift+Left")
    assert spoken(s.press("Page Up"))[0].endswith("Position 3 across and 3 down in grid 3 by 3.")
    r = s.press("Page Up")
    assert spoken(r) == [f"Scale {_scale(s, whole)}. Position 1 across and 1 down in grid 1 by 1."]
    assert s.shape.zoom_m == pytest.approx(whole) and s.shape.fitted


def test_home_goes_back_to_the_scale_on_arrival(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.zoom_m
    s.press("Page Down")
    s.press("Shift+Up")
    r = s.press("Home")
    assert spoken(r) == [f"The whole area again. Scale {_scale(s, whole)}."]
    assert s.shape.level == 0 and s.shape.zoom_m == pytest.approx(whole)
    assert spoken(s.press("Page Down"))[0].endswith("Position 2 across and 2 down in grid 3 by 3.")


def test_end_goes_to_the_closest_scale_keeping_the_middle(make):
    """P6-T33: End, the closest scale at once."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.zoom_m
    r = s.press("End")
    assert r.redraw and mode_mod.GRID_CLOSEST_M <= s.shape.zoom_m < 3 * mode_mod.GRID_CLOSEST_M
    n = s.shape.grid_size
    assert spoken(r) == [f"Scale {_scale(s, whole / n)}. Position {(n + 1) // 2} across and {(n + 1) // 2} down in grid "
                         f"{n} by {n}."]
    assert spoken(s.press("End")) == ["The view can go no closer."]
    assert _arrival_xy(s) == pytest.approx((W / 2, H / 2), abs=1.0)


def test_the_closest_scale_is_about_100_metres(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    for _ in range(20):
        r = s.press("Page Down")
        if spoken(r) == ["The view can go no closer."]:
            break
    assert spoken(r) == ["The view can go no closer."]
    assert mode_mod.GRID_CLOSEST_M <= s.shape.zoom_m < 3 * mode_mod.GRID_CLOSEST_M


def test_hiding_the_panel_fits_the_view_to_the_wider_map(make):
    """P6-T34: H hides the panel; the map grows, and the view is fitted to it, at the same grid
    position."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    before = s.shape.zoom_m
    r = s.map_resized(W + 400, H)
    assert r.redraw and s.shape.arrival is not None
    x0, y0, x1, y1 = s._shape_land_screen(clamp=False)
    assert max((x1 - x0) / (W + 400), (y1 - y0) / H) > 0.95
    s.press("Page Down")
    s.press("Shift+Up")
    where = (s.shape.level, s.shape.grid_col, s.shape.grid_row)
    s.map_resized(W, H)
    assert (s.shape.level, s.shape.grid_col, s.shape.grid_row) == where
    assert before > 0


def test_the_scan_reads_a_finer_outline_at_a_small_scale(make):
    """P6-T32: at each grid position the scan reads the outline in view at about a pixel, so what is heard is as
    fine as what is drawn; at the scale on arrival it uses the outline the measures use."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    assert s._shape_scan_land() is s._shape_land()
    for _ in range(3):
        s.press("Page Down")
    fine = s._shape_scan_land()
    assert fine is not s._shape_land()
    pixel = s.shape.across_m(W) / W
    assert s.shape.fine_tolerance <= pixel
    assert s._shape_scan_land() is fine, "kept for this grid position"
    rows = [s._shape_scan_row(n) for n in range(1, s._shape_rows() + 1)]
    assert len(rows) == s._shape_rows()
    s.press("Shift+Left")
    assert s._shape_scan_land() is not fine


def test_the_maps_keys_do_not_work_in_shape_mode(make):
    s = make()
    s.press("Ctrl+I")
    r = s.run("move.north")
    assert spoken(r) == ["Not in shape mode. Press Ctrl+I to leave it."]
    assert (s.world.lat, s.world.lon) == pytest.approx((KENT["lat"], KENT["lon"]))
    assert s.run("zoom.in").redraw   # Zoom in from the Map menu zooms the view
    assert s.command_for_key("End", "map").name == "shape.closest"


def test_shape_mode_keys_do_nothing_outside_it(make):
    s = make()
    assert spoken(s.run("shape.measure_1")) == []
    assert s.command_for_key("C", "map").name == "where.coordinates"


def test_the_panel_lists_the_measures_the_show_tree_and_the_view(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    name = s.shape.area.name
    groups = s.panel()
    # P6-T35: the Parts group went, as the Show group's tree holds every part. P6-T67: Show is first.
    assert [g["id"] for g in groups] == ["shape_choice", "shape_listen", "shape_measures", "shape_view"]
    choice, _listen, measures, _view = groups
    assert measures["label"] == f"Measures of {name}, 2 items"
    titles = ["Tall or wide", "Shape and outline"]
    assert len(measures["items"]) == 2
    for item, title, d in zip(measures["items"], titles, s.shape.described):
        assert item["label"] == f"{title}: {d['words']}"
        # Closed, opening to its numbers, a line each (P6-T68).
        assert item["expandable"] and [c["label"] for c in item["children"]] == d["numbers"]
        assert all(c["level"] == 2 for c in item["children"])
    assert choice["label"] == f"Showing {name}"
    # The area itself, active and bold (P6-T83), opening to its parts, largest first (Fiji's test pack has no groups).
    [area] = choice["items"]
    assert area["label"] == f"Active, {name}" and area["bold"] and area["expandable"]
    assert area["id"] == "shape:choice:whole"
    kids = area["children"]
    parts = s.shape.shape.parts
    # The largest 25, then Run report for all of them (P6-T35).
    assert [k["id"] for k in kids[:25]] == [f"shape:tree:{p.number}" for p in parts[:25]]
    assert all(k["level"] == 2 for k in kids)
    first = parts[0]
    assert kids[0]["label"] == words_start(f"{s._shape_part_words(first)}, {s._shape_share_words(first)}")
    assert not kids[0].get("bold")
    if len(parts) > 25:
        assert len(kids) == 26 and kids[-1]["label"] == f"Run report, {len(parts):,} items"


def test_run_report_lists_every_part_of_a_level_largest_first_and_shows_one(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    parts = s.shape.shape.parts
    if len(parts) <= 25:
        pytest.skip("Fiji in the test pack needs more than 25 parts")
    line = s.panel()[0]["items"][0]["children"][-1]
    r = s.run("panel.go", item=line["id"], group="shape_choice")
    assert r.dialog["kind"] == "report" and r.dialog["title"] == f"{s.shape.area.name}, {len(parts):,} items"
    assert r.dialog["sort"] == "size" and r.dialog["sorts"][0]["label"] == "Largest first"
    rows = s.report_rows(0, 30)
    assert rows[0]["label"] == words_start(f"{s._shape_part_words(parts[0])}, {s._shape_share_words(parts[0])}") \
        or rows[0]["label"] == f"{s._shape_part_words(parts[0])}, {s._shape_share_words(parts[0])}"
    assert rows[29]["id"] == f"shape:tree:{parts[29].number}"
    r = finish_background(s, s.run("report.go", row=29))
    assert s.shape.choice == "part" and s.shape.part == parts[29].number
    assert r.focus == {"region": "panel", "group": "shape_choice", "heading": True}


def words_start(text):
    return text[0].upper() + text[1:]


def test_a_part_from_the_show_tree_is_shown_alone_and_c_is_gone(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    whole = s.shape.measures
    assert "shape.choice" not in {c.name for c in registry.load()}   # P6-T33: the Show tree does what C did
    r = finish_background(s, s.run("panel.go", item="shape:tree:1", group="shape_choice"))
    assert s.shape.choice == "part" and s.shape.part == 1 and s.shape.measures.parts == 1
    assert spoken(r)[0].startswith(f"Showing {s._shape_part_words(s.shape.shape.parts[0])}. ")
    assert s.shape.measures.area_km2 < whole.area_km2
    r = finish_background(s, s.run("panel.go", item="shape:tree:2", group="shape_choice"))
    assert s.shape.choice == "part" and s.shape.part == 2 and s.shape.measures.part == 2
    second = s._shape_part_words(s.shape.shape.parts[1])
    assert spoken(r)[0].startswith(f"Showing {second}. ")
    tree = s.panel()[0]["items"][0]
    assert not tree.get("bold") and [k["id"] for k in tree["children"] if k.get("bold")] == ["shape:tree:2"]
    assert tree["children"][1]["label"].lower().startswith(f"active, {second}".lower())
    # The active item can be in a closed branch, so the heading names it (P6-T83).
    assert s.panel()[0]["label"] == f"Showing {second}"
    r = finish_background(s, s.run("panel.go", item="shape:choice:whole", group="shape_choice"))
    assert s.shape.choice == "whole" and s.shape.measures.parts == whole.parts
    assert spoken(r)[0].startswith("Showing the whole area. ")


def test_groups_of_islands_among_the_parts():
    """P6-T33: the parts grouped by the groups of islands they are in, groups inside groups; a group at the largest
    part, and a group of one part, left out; of two groups of the same parts, the wider."""
    from mapcore.shape import measures as M

    parts = [M.Part(number=n, area_km2=a, lat=0.0, lon=0.0, geom=None) for n, a in
             [(1, 1000.0), (2, 50.0), (3, 40.0), (4, 30.0), (5, 20.0), (6, 10.0), (7, 5.0)]]
    isles = ("isles", "British Isles", 9e5)
    heb = ("heb", "Hebrides", 3e4)
    inner = ("inner", "Inner Hebrides", 1e4)
    outer = ("outer", "Outer Hebrides", 1e4)
    hawaii, southeast = ("haw", "Hawaiian Islands", 3e4), ("se", "Southeastern Hawaiian Islands", 2.8e4)
    found = {1: [isles], 2: [inner, heb, isles], 3: [inner, heb, isles], 4: [outer, heb, isles],
             5: [hawaii, southeast], 6: [hawaii, southeast], 7: [("lone", "Rockall group", 1.0)]}
    groups = M.make_groups(parts, found, outside={"isles"})
    names = [g.name for g in groups]
    assert names == ["Hebrides", "Inner Hebrides", "Hawaiian Islands"]   # largest first
    heb_g, inner_g, haw_g = groups
    assert sorted(heb_g.parts) == [2, 3, 4] and heb_g.parent is None and heb_g.children == [inner_g.number]
    assert inner_g.parent == heb_g.number and sorted(inner_g.parts) == [2, 3]
    assert haw_g.area_km2 == 30.0 and haw_g.parent is None
    shape = M.Shape(projection=None, parts=parts, groups=groups)
    assert [p.number for p in M.chosen_parts(shape, "group", inner_g.number)] == [2, 3]


def test_the_show_tree_puts_each_part_in_its_smallest_group(make):
    from mapcore.shape import measures as M

    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    numbers = [p.number for p in s.shape.shape.parts]
    if len(numbers) < 4:
        pytest.skip("Fiji in the test pack needs four parts")
    outer = M.Group(number=1, name="Outer group", area_km2=0.0, parts=numbers[1:4], children=[2])
    inner = M.Group(number=2, name="Inner group", area_km2=0.0, parts=numbers[2:4], parent=1)
    for g in (outer, inner):
        g.area_km2 = sum(p.area_km2 for p in s.shape.shape.parts if p.number in g.parts)
    s.shape.shape.groups = [outer, inner]
    s._panel_cache = None
    kids = s.panel()[0]["items"][0]["children"]
    ids = [k["id"] for k in kids]
    assert "shape:group:1" in ids and f"shape:tree:{numbers[0]}" in ids and f"shape:tree:{numbers[1]}" not in ids
    group = kids[ids.index("shape:group:1")]
    assert group["label"].startswith("Outer group, 3 parts, ")
    assert {k["id"] for k in group["children"]} == {"shape:group:2", f"shape:tree:{numbers[1]}"}
    assert all(k["level"] == 3 for k in group["children"])
    # Enter on a group shows it, as a double click does; Right and Left open and close it (P6-T83).
    assert s.run("panel.select", item="shape:group:2", group="shape_choice").sweep
    r = finish_background(s, s.run("panel.go", item="shape:group:2", group="shape_choice", click=True))
    assert not r.toggle_items and s.panel()[0]["label"] == "Showing Inner group"
    inner_item = next(k for k in s.panel()[0]["items"][0]["children"] if k["id"] == "shape:group:1")["children"]
    inner_item = next(k for k in inner_item if k["id"] == "shape:group:2")
    assert inner_item["bold"] and inner_item["label"].startswith("Active, Inner group, 2 parts, ")
    assert s.shape.choice == "group" and s.shape.measures.parts == 2
    assert spoken(r)[0].startswith("Showing Inner group. ")
    assert spoken(s.press("Home"))[0].startswith("All of Inner group again. ")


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
    r = finish_background(s, s.run("panel.go", item="shape:tree:2", group="shape_choice"))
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
    assert spoken(r)[0].startswith(f"All of {s._shape_part_words(part)} again. Scale ")
    finish_background(s, s.run("panel.go", item="shape:choice:whole", group="shape_choice"))
    assert s.shape.zoom_m == pytest.approx(whole_zoom)
    assert len(s.scene(W, H)["shapes"]) - 1 == whole_shapes
    assert spoken(s.press("Home"))[0].startswith("The whole area again.")


def test_the_scan_hears_only_the_chosen_part(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    s.press("Down")
    whole = s.shape.land.area
    finish_background(s, s.run("panel.go", item="shape:tree:1", group="shape_choice"))
    s.press("Down")
    assert s.shape.land.area == pytest.approx(s.shape.shape.parts[0].geom.area)
    assert s.shape.land.area < whole


def test_the_view_moves_only_within_the_chosen_part(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    finish_background(s, s.run("panel.go", item="shape:tree:2", group="shape_choice"))
    west, south, east, north = s.shape.box
    whole = s.shape.area.record["bbox"]
    assert north <= whole[3] + 1e-6 and south >= whole[1] - 1e-6
    s.press("Page Down")
    for _ in range(3):
        r = s.press("Shift+Up")
    # The shape grid is the view fitted to the part (P6-T32): its top row's middle is a sixth of the way down.
    assert r.earcons == ["blocked"] and not spoken(r)
    assert south < s.shape.lat < north


def test_enter_does_nothing_on_an_item_that_only_opens_and_a_double_click_opens_it(make):
    """P6-T83: a measure's words are its name already, and Colours and brightness holds what is set."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    for item, group in (("shape:measure:character", "shape_measures"), ("shape:view:colours", "shape_view")):
        r = s.run("panel.go", item=item, group=group)
        assert not r.toggle_items and not spoken(r)
        r = s.run("panel.go", item=item, group=group, click=True)
        assert r.toggle_items == [{"group": group, "item": item}] and not spoken(r)
    number = s.shape.described[1]["numbers"][0]
    assert spoken(s.run("panel.go", item="shape:measure:character:0", group="shape_measures")) == [number]


def test_shift_and_a_number_go_to_shape_modes_groups(make):
    s = make()
    s.press("Ctrl+I")
    assert s.panel()[0]["label"] == f"Showing {s.shape.area.name}"   # the area Ctrl+I was pressed on (P6-T67)
    assert s.press("Shift+1").focus == {"region": "panel", "group": "shape_choice", "heading": True}
    assert s.press("Shift+2").focus["group"] == "shape_listen"
    assert s.press("Shift+3").focus["group"] == "shape_measures"
    assert s.press("Shift+4").focus["group"] == "shape_view"


def test_enter_on_a_measures_number_says_it(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    r = s.run("panel.go", item="shape:measure:long:0", group="shape_measures")
    assert spoken(r)[0].startswith("Width, east to west: ")


def test_ctrl_down_and_ctrl_up_step_through_shape_modes_groups(make):
    """P6-T66: as in the main map's panel; at the last and first group the focus stays and its heading is said."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    for gid in ("shape_listen", "shape_measures", "shape_view"):
        assert s.press("Ctrl+Down", "panel").focus == {"region": "panel", "group": gid, "heading": True}
    r = s.press("Ctrl+Down", "panel")
    assert r.focus["group"] == "shape_view" and spoken(r) == ["View"]
    for gid in ("shape_measures", "shape_listen", "shape_choice"):
        assert s.press("Ctrl+Up", "panel").focus["group"] == gid
    r = s.press("Ctrl+Up", "panel")
    assert r.focus["group"] == "shape_choice" and spoken(r) == [f"Showing {s.shape.area.name}"]


def test_only_shape_modes_keys_work_in_it(make):
    """P6-T67: shape mode's own, F1, the key describer, F2, Repeat and Ctrl+I; every other key says so."""
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    refused = ["Not in shape mode. Press Ctrl+I to leave it."]
    for key in ("F3", "F4", "Ctrl+F", "Ctrl+G", "Ctrl+B", "Ctrl+Shift+L", "Ctrl+Shift+V", "Ctrl+Shift+P", "Ctrl+M",
                "Ctrl+,", "Ctrl+Shift+H", "Shift+5", "Shift+8", "Shift+M"):
        for region in ("map", "panel"):
            r = s.press(key, region)
            assert spoken(r) == refused and r.dialog is None and r.focus is None, (key, region)
    for key in ("Ctrl+S", "Ctrl+Shift+S", "Ctrl+Enter", "Ctrl+X"):
        assert spoken(s.press(key, "panel")) == refused, key
    assert s.shape is not None and not s.settings["mute"]
    assert s.press("F2", "panel").focus == {"region": "map"}
    assert s.press("F1").dialog["kind"] == "text"
    s.press("P")
    said = s.last_spoken
    assert spoken(s.press("Shift+Space")) == [said]
    s.press("Ctrl+I")
    assert s.press("F4").focus == {"region": "details"}


def test_details_is_about_the_place_again_after_shape_mode(make):
    s = make()
    before = s.details()
    finish_background(s, s.press("Ctrl+I"))
    s.run("panel.select", item="shape:choice:whole", group="shape_choice")
    s.press("Ctrl+I")
    assert s.details() == before


def test_the_status_line_and_buttons_are_not_shown_in_shape_mode(make):
    s = make()
    assert s.controls()["show"]
    s.press("Ctrl+I")
    assert not s.controls()["show"]
    s.press("Ctrl+I")
    assert s.controls()["show"]


def test_the_key_describer_knows_only_shape_modes_keys(make):
    s = make()
    finish_background(s, s.press("Ctrl+I"))
    s.press("Shift+F1")
    assert spoken(s.press("Ctrl+F")) == ["Ctrl+F: no command."]
    assert spoken(s.press("Shift+1")) == ["Shift+1: Go to Show"]
    assert spoken(s.press("Shift+4")) == ["Shift+4: Go to View"]
    assert spoken(s.press("1")) == ["1: Say the measure Tall or wide"]
    s.press("Shift+F1")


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
    # From the Information panel too.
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
    assert "Shape mode" in text and "Say the measure Shape and outline: 2" in text and "Say every measure" not in text and "Step north or forward" not in text
    assert "Go to Show: Shift+1" in text and "Leave shape mode: Ctrl+I" in text
    for gone in ("Details", "F3", "Search", "Layers", "Settings", "Within", "menu"):
        assert gone not in text, gone
    text = s.press("F1", "panel").dialog["text"]
    assert "Go to the next group: Ctrl+Down" in text and "Say the measure" not in text and "Sort" not in text
    assert s.run("help.keys", region="map").dialog["text"] == s.press("F1").dialog["text"]   # as the web page asks


def test_isolate_is_gone():
    names = {c.name for c in registry.load()}
    assert "isolate.toggle" not in names and "shape.toggle" in names
    assert registry.by_name("shape.toggle").menu == "Map"


# Part names, shares and the beep (P6-T30) ------------------------------------------------------------------------

def _part(number, km2, lat=0.0, lon=0.0, name=None):
    from mapcore.shape import measures as M
    import shapely
    return M.Part(number, km2, lat, lon, shapely.box(0, 0, 1, 1), name)


def test_a_part_is_named_after_the_island_region_or_county_of_its_size():
    from types import SimpleNamespace
    from mapcore.shape import mode

    def area(ident, layer, km2, name):
        return SimpleNamespace(id=ident, layer=layer, area_km2=km2, name=name)

    country = area("c", "countries", 9_000_000, "United States")
    held = {
        (1.0, 1.0): [area("n", "regions", 200_000, "Nebraska"), area("h", "counties", 6_000, "Holt County"), country],
        (2.0, 2.0): [area("a", "regions", 1_500_000, "Alaska"), country],
        (3.0, 3.0): [area("kb", "counties", 17_000, "Kodiak Island Borough"), area("k", "islands", 9_400, "Kodiak Island"),
                     area("a", "regions", 1_500_000, "Alaska")],
        (4.0, 4.0): [],
    }
    store = SimpleNamespace(at=lambda lat, lon, layers=None: held[(lat, lon)])
    parts = [_part(1, 7_900_000, 1.0, 1.0), _part(2, 1_400_000, 2.0, 2.0), _part(3, 8_900, 3.0, 3.0),
             _part(4, 5, 4.0, 4.0)]
    list(mode.name_parts(store, country, parts))
    assert [p.name for p in parts] == [None, "Alaska", "Kodiak Island", None]


def test_a_part_is_never_named_after_an_area_that_holds_the_whole_one():
    """P6-T49: England's Show group had Great Britain in it. The sizes are the world pack's."""
    from types import SimpleNamespace
    from mapcore.shape import mode

    britain = SimpleNamespace(id="gb", layer="islands", area_km2=218_623, name="Great Britain")
    wight = SimpleNamespace(id="w", layer="islands", area_km2=380, name="Isle of Wight")
    store = SimpleNamespace(at=lambda lat, lon, layers=None: [britain] if lat == 1.0 else [wight])
    for ident, largest, name in (("england", 129_550, None), ("united kingdom", 217_765, "Great Britain")):
        parts = [_part(1, largest, 1.0, 1.0), _part(2, 379, 2.0, 2.0)]
        list(mode.name_parts(store, SimpleNamespace(id=ident), parts))
        assert [p.name for p in parts] == [name, "Isle of Wight"]


def test_the_words_for_a_part_and_its_share(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    total = s.shape.shape.area_km2
    assert s._shape_part_words(_part(1, 10)) == "the mainland"
    assert s._shape_part_words(_part(7, 10)) == "part 7"
    assert s._shape_part_words(_part(7, 10, name="Kodiak Island")) == "Kodiak Island"
    assert s._shape_share_words(_part(1, total * 0.84)) == "84 percent"
    assert s._shape_share_words(_part(1, total * 0.004)) == "0.4 percent"
    # Below 0.1 percent, by orders of magnitude (P6-T34).
    assert s._shape_share_words(_part(1, total * 0.0009)) == "under 0.1 percent"
    assert s._shape_share_words(_part(1, total * 0.0001)) == "under 0.1 percent"
    assert s._shape_share_words(_part(1, total * 0.00009)) == "under 0.01 percent"
    assert s._shape_share_words(_part(1, total * 0.000005)) == "under 0.001 percent"
    assert s._shape_share_words(_part(1, total * 1e-12)) == "under 0.000001 percent"


def test_moving_onto_a_part_beeps_from_where_it_lies_in_the_whole(make):
    s = make(FIJI)
    finish_background(s, s.press("Ctrl+I"))
    beeps = {}
    for p in s.shape.shape.parts[:2]:
        r = s.run("panel.select", item=f"shape:tree:{p.number}", group="shape_choice")
        assert r.sweep and len(r.sweep) == 1 and r.sweep[0]["at_s"] == 0.0
        beeps[p.number] = r.sweep[0]
    import numpy as np
    xy = s.shape.shape.projection.forward(np.array([[p.lon, p.lat] for p in s.shape.shape.parts[:2]]))
    one, two = beeps[1], beeps[2]
    # Further east sounds further right, and further north higher.
    assert (xy[0][0] < xy[1][0]) == (one["pan"] < two["pan"]) or abs(xy[0][0] - xy[1][0]) < 1.0
    assert (xy[0][1] < xy[1][1]) == (one["pitch"] < two["pitch"]) or abs(xy[0][1] - xy[1][1]) < 1.0
    assert all(isinstance(b["pitch"], float) for b in (one, two))
    # Twice the scan's loudness (P6-T34), and the same from the Show group's tree.
    s.run("panel.select", item="shape:measure:ratio", group="shape_measures")
    scan_gain = s._shape_notes([s._shape_scan_row(1)], 1.0, 0.0)[0]["gain"]
    assert one["gain"] == pytest.approx(2.0 * scan_gain)
    assert s.run("panel.select", item="shape:tree:1", group="shape_choice").sweep[0] == one
    # The area itself, from the middle, as everything is in it.
    whole = s.run("panel.select", item="shape:choice:whole", group="shape_choice").sweep
    assert whole and abs(whole[0]["pan"]) < 0.01
    # P6-T35: what is shown sounds from the middle, and the rest from where they lie in it, at the edge beyond it.
    finish_background(s, s.run("panel.go", item="shape:tree:1", group="shape_choice"))
    mainland = s.run("panel.select", item="shape:tree:1", group="shape_choice").sweep[0]
    assert abs(mainland["pan"]) < 0.01
    other = s.run("panel.select", item="shape:tree:2", group="shape_choice").sweep[0]
    assert abs(other["pan"]) > 0.5 or abs(other["pitch"] / mainland["pitch"] - 1.0) > 0.3
    s.settings.set("mute", True)
    assert not s.run("panel.select", item="shape:tree:1", group="shape_choice").sweep


@pytest.mark.parametrize("wide", [2.0, 25.0])
def test_no_ground_falls_between_two_grid_positions(wide):
    """P6-T46: on the globe the sides of a very large area are seen aslant on arrival, so each grid position's view
    is widened there to hold all of its own share. A small area's scale is just divided by 3."""
    from mapcore.render import globe
    from mapcore.render.scene import ZOOM_RADIUS_PX, view_for

    s = mode_mod.ShapeMode(area=None, gen=1, lat=0.0, lon=0.0)
    s.zoom_m = 111_000.0 * wide * 2 * ZOOM_RADIUS_PX / W
    s.arrival, s.extent = (0.0, 0.0, s.zoom_m), (0.0, 0.0, float(W), float(H))
    arrival = view_for(s.camera(), W, H, heading_up=True)
    s.level = 1
    for s.grid_col in range(3):
        for s.grid_row in range(3):
            s.place(W, H)
            view = view_for(s.camera(), W, H, heading_up=True)
            assert s.zoom_m >= s.arrival[2] / 3 and (wide > 5 or s.zoom_m == pytest.approx(s.arrival[2] / 3))
            for i in (0.0, 0.5, 1.0):
                for j in (0.0, 0.5, 1.0):
                    at = globe.from_screen(arrival, W, H, W * (s.grid_col + i) / 3, H * (s.grid_row + j) / 3)
                    px, py, _d = globe.project_points(view, [at[0]], [at[1]])
                    r = globe._radius(view, W, H)
                    assert abs(r * px[0]) <= W / 2 * 1.021 and abs(r * py[0]) <= H / 2 * 1.021


@pytest.mark.parametrize("play", ["Enter", "Down"])
def test_space_stops_a_scan_that_plays_and_ctrl_space_pauses_it(make, play):   # P6-T53
    s = make()
    now = [100.0]
    s.press("Ctrl+I")
    s.clock = lambda: now[0]
    assert s.press(play).sweep
    now[0] += 0.5
    r = s.press("Space")
    assert spoken(r) == ["Stopped."] and r.sweep == [] and s.shape.paused is None
    assert s.press("Space").sweep   # nothing plays now: the row again
    now[0] += 0.5
    assert spoken(s.press("Ctrl+Space")) == ["Paused."]
    r = s.press("Space")   # goes on
    assert r.sweep and not spoken(r)
    now[0] += 60   # ended by itself: Space plays the row again
    assert s.press("Space").sweep
