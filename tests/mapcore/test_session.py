"""The map session over the test pack: commands in, responses out, with exact wording (AD-2, 3.4, NFR-5).

The approved wording of the walks is in tests/acceptance/scripts. These tests hold the rest:
history, repeat, remapping, the key describer, held keys, F3, settings, details and saving.
"""
from pathlib import Path
from urllib.parse import parse_qs

import pytest
import yaml

import mapcore
from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    yield s
    s.store.close()


def test_start_announces_the_place(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    r = s.start()
    assert spoken(r) == ["TobyMap. Kent, England, United Kingdom. Press F1 for keys."]
    assert r.redraw and r.panel_stale and r.details_stale


def test_the_map_is_named_with_the_start_less_the_window_title(test_pack):
    # The screen reader reads the window's title, then the map's name, as the window appears (P2-T17d).
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    assert s.start_label() == "Kent, England, United Kingdom. Press F1 for keys."


def test_a_move_that_changes_nothing_is_only_a_tick(session):
    r = session.press("Up")
    assert spoken(r) == [] and r.earcons == ["tick"]


def test_every_command_tells_the_shell_to_stop_the_voice_except_one_that_starts_a_label(session):
    """P2-T17n, SON-3: a key press never leaves the voice talking over the screen reader."""
    assert session.run("move.south").stop_voice
    assert session.run("speech.repeat").stop_voice
    assert session.run_many([("move.north", {}), ("move.south", {})]).stop_voice
    session.run("sound.mute")
    assert session.run("move.south").stop_voice


def test_unknown_keys_are_left_to_the_shell(session):
    assert session.press("F9") is None
    assert session.press("Y") is None


def test_ctrl_shift_space_opens_the_location_history(session):
    r = session.press("Ctrl+Shift+Space")       # DP158: the announcement history is now the location history
    assert r.dialog["kind"] == "history" and r.dialog["lines"] == ["Here: Kent, England, United Kingdom"]


def test_nothing_to_repeat(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    assert spoken(s.press("Shift+Space")) == ["Nothing to repeat."]


def test_repeat_says_the_last_announcement_again(session):
    session.press("Space")
    assert spoken(session.press("Shift+Space")) == ["Kent, England, United Kingdom"]


def test_ten_joined_moves_describe_only_the_last_place(session):
    r = session.run_many([("move.south", {})] * 10)
    assert session.world.lat < 50.0
    assert len(r.announcements) <= 1
    assert spoken(r) == ["France"]   # 250 km south: one description, of the last place


def test_held_moves_are_all_made_but_nothing_is_said_until_release(session):
    out = [session.run("move.south", held=True) for _ in range(3)]
    assert all(not r.announcements and not r.earcons for r in out)
    assert session.world.lat < 51.2 - 0.5
    done = session.release()
    assert spoken(done) == ["North Atlantic Ocean"]
    assert not session.release().announcements   # a second release says nothing


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def hold(s, clock, seconds: float):
    """Hold a key for `seconds`, stepping when hold_due() says, as the shells' timers do.
    Returns the times of the steps and of the drawings asked for."""
    steps, draws = [], []
    end = clock.now + seconds
    while True:
        due = s.hold_due()
        if clock.now + due > end + 1e-6:
            break
        clock.now += due
        r = s.run(s.holding, held=True, repeat=True)
        assert r.earcons == ["tick"] and not r.announcements
        steps.append(clock.now)
        if r.redraw:
            draws.append(clock.now)
    clock.now = end
    return steps, draws


def test_a_held_key_steps_after_the_repeat_delay_then_at_the_repeat_rate(test_pack):
    """DP129, DP140: the shell's timer steps when the core says: after the delay
    (500 ms), then at the rate (6 a second), whatever the system's key repeat does.
    Each of those steps ticks, and nothing is said until the release."""
    clock = FakeClock()
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    assert s.hold_due() is None                           # no key held
    first = s.run("move.south")                           # the press steps and speaks at once
    assert spoken(first) and first.redraw
    assert s.hold_due() == pytest.approx(0.5)
    steps, _ = hold(s, clock, 2.0)
    assert steps[0] == pytest.approx(100.5)
    assert [round(b - a, 6) for a, b in zip(steps, steps[1:])] == [round(1 / 6, 6)] * (len(steps) - 1)
    assert len(steps) == 10                               # 1.5 seconds after the delay, 6 a second
    assert spoken(s.release())
    assert s.hold_due() is None


def test_the_repeat_delay_and_rate_are_settings(test_pack):
    clock = FakeClock()
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    s.run("settings.set", field="repeat_delay_ms", value=200)
    s.run("settings.set", field="repeat_rate", value=10)
    s.run("move.south")
    steps, _ = hold(s, clock, 1.0)
    assert len(steps) == 9                                # 0.8 seconds after the delay, 10 a second


def test_a_late_timer_keeps_the_beat_and_never_makes_two_steps_at_once(test_pack):
    clock = FakeClock()
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    s.run("move.south")
    clock.now += 0.5 + 0.05                               # 50 ms late: the next is still on the beat
    s.run("move.south", held=True, repeat=True)
    assert s.hold_due() == pytest.approx(1 / 6 - 0.05)
    clock.now += 1.0                                      # very late: the next is half a step from now
    s.run("move.south", held=True, repeat=True)
    assert s.hold_due() == pytest.approx(1 / 12)


def test_while_a_key_is_held_the_map_is_drawn_at_most_4_times_a_second_then_once_after(test_pack):
    """DP140: the drawing never holds up the steps. Held steps ask for a drawing
    at most held_draw_rate times a second; the release always draws."""
    clock = FakeClock()
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    s.run("settings.set", field="repeat_rate", value=10)
    s.run("move.south")
    steps, draws = hold(s, clock, 3.0)
    assert len(steps) == 26
    assert 9 <= len(draws) <= 10                          # 2.5 seconds of steps, 4 drawings a second
    assert all(b - a >= 0.249 for a, b in zip(draws, draws[1:]))
    assert s.release().redraw


def test_held_steps_leave_the_panel_and_details_until_the_release(session):
    r = session.run("move.south")
    assert r.panel_stale and r.details_stale
    r = session.run("move.south", held=True, repeat=True)
    assert not r.panel_stale and not r.details_stale
    done = session.release()
    assert done.panel_stale and done.details_stale and done.redraw


def test_the_hold_says_how_many_steps_will_move_for_the_web_clicks(test_pack):
    """The web page plays each click at its due time without waiting for the
    worker, so the core says how many of the next steps will move (DP140)."""
    s = MapSession(packs=[test_pack], saved_state={"lat": 89.0, "lon": 0, "zoom_m": 250000, "step_m": 25000})
    s.start()
    s.run("move.south")
    info = s.hold_info()
    assert info["command"] == "move.south" and info["delay_ms"] == 500 and info["every_ms"] == pytest.approx(1000 / 6)
    assert info["unlimited"] and info["left"] == 13 and info["tick"]
    s.release()
    s.run("move.north")                                   # back to 89 north: 4 more 25 km steps, then the pole
    info = s.hold_info()
    assert not info["unlimited"] and info["left"] == 4
    assert (s.world.lat, s.world.lon) == (pytest.approx(89.0, abs=0.01), 0)   # the probe never moves you
    s.run("sound.mute")
    assert s.hold_info()["tick"] is False                 # muted: the page plays no clicks
    s.release()
    assert s.hold_info() is None


def test_drawings_go_into_the_trace_in_their_parts(session):
    from mapcore import diagnostics

    session.scene(800, 600)
    session.frame_painted(12.5)
    event = session.trace[-1]
    assert event["command"] == "draw" and event["paint_ms"] == 12.5
    assert event["choose_ms"] >= 0 and event["project_ms"] >= 0 and event["points"] > 0
    session.press("Space")
    diagnostics.add_shell(session, key_pressed_at=None, handed_over_at=event["at"] + 1)
    assert "handed_to_screen_reader_ms" in session.trace[-1] and "handed_to_screen_reader_ms" not in event
    assert "painting 12.5 ms" in diagnostics.report(session)


def test_release_after_a_hold_that_changed_nothing_plays_no_tick_of_its_own(session):
    """Each held step has clicked already, so a tick on the release was a second click
    when the key was let go (Phase 2 web checklist 2.10)."""
    r = session.run("move.north", held=True, repeat=True)
    assert r.earcons == ["tick"]
    done = session.release()
    assert "tick" not in done.earcons and not done.announcements and done.redraw


def test_holding_across_a_border_speaks_the_place_it_ends_in_against_where_it_began(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 50.9753, "lon": 1.2, "zoom_m": 25000, "step_m": 25000})
    s.start()
    for _ in range(2):
        s.run("move.east", held=True)
    assert spoken(s.release()) == ["Pas-de-Calais, Hauts-de-France, France"]


def test_a_block_at_the_pole_is_silent(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": -89.9, "lon": 0, "zoom_m": 250000, "step_m": 25000})
    s.start()
    r = s.run("move.south")
    assert r.earcons == ["blocked"] and not r.announcements and not r.redraw


def test_the_key_describer_describes_and_does_nothing(session):
    r = session.press("Shift+F1")
    assert "Key describer on" in spoken(r)[0]
    before = (session.world.lat, session.world.zoom_index)
    assert spoken(session.press("Up")) == ["Up: Step north or forward"]
    assert spoken(session.press("Page Up")) == ["Page Up: Zoom out"]
    assert spoken(session.press("F9")) == ["F9: no command."]
    assert (session.world.lat, session.world.zoom_index) == before
    assert spoken(session.press("Shift+F1")) == ["Key describer off."]
    assert not session.describing
    assert session.press("Up").earcons == ["tick"]


def test_the_key_describer_is_the_same_in_every_region(session):
    """PO feedback on checklist 2.2: the describer says what a key does anywhere,
    and Tab is caught and does nothing."""
    session.press("Shift+F1")
    for region in ("map", "panel", "details"):
        assert spoken(session.press("Down", region)) == ["Down: Step south or back"]
        assert spoken(session.press("Tab", region)) == ["Tab: no command."]
        assert spoken(session.press("Shift+Tab", region)) == ["Shift+Tab: no command."]
    assert session.world.lat == KENT["lat"]


def test_the_key_describer_lists_every_command_on_a_key(session, monkeypatch):
    """A key with one command on the map and another in the panel says both."""
    from mapcore.commands import registry

    real = registry.for_platform
    extra = registry.Command(name="panel.sort", label="Sort the list", region="panel", menu="",
                             platforms=("desktop", "web"))
    monkeypatch.setattr(registry, "for_platform", lambda platform: [c for c in real(platform) if c.name != extra.name] + [extra])
    session.settings.keys["panel.sort"] = "Down"
    session.press("Shift+F1")
    assert spoken(session.press("Down", "panel")) == [
        "Down: Step south or back, on the map. Sort the list, in the Information panel."]


def test_f1_lists_the_commands_for_the_focused_region_with_keys(session):
    on_map = session.press("F1", "map").dialog["text"]
    assert "Step north or forward: Up" in on_map and "Heading: H" in on_map
    in_panel = session.press("F1", "panel").dialog["text"]
    assert "Step north or forward" not in in_panel and "Go to Details: F4" in in_panel
    assert "Link step to view: S" in on_map and "Link step to view" not in in_panel
    assert "Send a Braille-only message: in the Speech menu" in on_map
    assert "Network mode: N" in on_map and "Travel forward on a scratch journey in network mode: Shift+Up" in on_map   # P5-T2s


def test_f1_lists_the_driving_keys_and_settings_has_the_speed(session):   # P5-T6e
    on_map = session.press("F1", "map").dialog["text"]
    assert "Start driving: Ctrl+Up" in on_map
    assert "Drive faster: Ctrl+Page Up" in on_map and "Drive slower: Ctrl+Page Down" in on_map
    assert "The next move while driving" not in on_map
    from mapcore import settings as setting_schema
    movement = next(t for t in setting_schema.schema()["tabs"] if t["id"] == "movement")
    speed = next(f for f in movement["fields"] if f["id"] == "drive_speed")
    assert speed["label"] == "Driving speed, in steps a second" and speed["default"] == 2


def test_remapping_to_a_key_in_use_names_the_other_command(session):
    r = session.run("keys.remap", command="where.heading", key="C")
    assert spoken(r) == ["C is already used by Coordinates. Choose another key."]
    assert session.settings.keys == {}
    r = session.run("keys.remap", command="where.heading", key="Ctrl+Q")
    assert spoken(r) == ["Heading is now Ctrl+Q."] and r.settings_changed
    assert session.press("Ctrl+Q").announcements and session.press("H") is None
    assert session.run("keys.remap", command="where.heading", key="H").settings_changed
    assert session.settings.keys == {}


def test_a_global_key_clashes_with_a_map_key(session):
    r = session.run("keys.remap", command="where.heading", key="F2")
    assert "already used by Go to the map" in spoken(r)[0]


def test_an_invalid_key_is_refused(session):
    assert "not a key" in spoken(session.run("keys.remap", command="where.heading", key="Control+Q"))[0]


def test_f2_f3_f4_go_to_the_regions_from_anywhere(session):
    for region in ("map", "panel", "details", "menu"):
        assert session.press("F2", region).focus == {"region": "map"}
        assert session.press("F4", region).focus == {"region": "details"}
    first = session.press("F3", "map").focus
    assert first["region"] == "panel" and first["item"] == session.areas[0].id


def test_f3_goes_back_to_the_item_last_focused(session):
    nearby_item = session.panel()[1]["items"][0]["id"]
    session.run("panel.select", item=nearby_item)
    assert session.press("F3", "details").focus["item"] == nearby_item
    session.run("move.north")
    assert session.press("F3", "map").focus["item"] in {i["id"] for g in session.panel() for i in g["items"]}


def test_the_panel_has_within_and_nearby_with_levels(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 43.08, "lon": -79.08, "zoom_m": 5000, "step_m": 100})
    s.start()
    within, nearby, _crossed = s.panel()[:3]
    assert [i["name"] for i in within["items"]] == ["Niagara Region", "Ontario", "Canada"]
    assert all(", centre " in i["label"] for i in within["items"])   # its centre's distance and direction (P2-T17k)
    assert nearby["items"][0]["label"].startswith("United States, 410 metres east")
    assert all(i["level"] == 1 for g in (within, nearby) for i in g["items"])
    assert {i["id"] for i in within["items"]}.isdisjoint({i["id"] for i in nearby["items"]})


def test_within_says_a_current_line_or_place_first_as_here_or_by_distance_and_direction():
    """The approved wording of Within's first item (P3-T29h, the PO's answer R3)."""
    from mapcore.describe import say
    assert say("within.current_here", name="Winchester") == "Winchester, here"
    assert say("within.current_item", name="River Itchen", distance="300 metres", direction="north") \
        == "River Itchen, 300 metres north"


def test_within_says_a_line_you_are_on():
    """The approved wording of a line you are standing on, in Within (the PO, 11 December 2026: "You are on the
    A2")."""
    from mapcore.describe import say
    assert say("within.on", name="A2") == "On A2"


def test_where_am_i_names_a_town_you_are_near():
    """The approved wording of Space with a town near (P3-T28p, Q6, LOC-5)."""
    from mapcore.describe import say
    assert say("place.near", name="Winchester", place="Hampshire, England, United Kingdom") \
        == "Near Winchester. Hampshire, England, United Kingdom"


def test_where_am_i_starts_with_a_current_line_or_place_you_are_at():
    """The approved wording of Space with a current line or place you are at (P4-T14d, checklist step 3.3)."""
    from mapcore.describe import say
    place = say("place.near", name="Winchester", place="Hampshire, England, United Kingdom")
    assert say("place.current_here", name="River Itchen", place=place) \
        == "River Itchen, here. Near Winchester. Hampshire, England, United Kingdom"


def test_contains_says_an_area_you_are_in_and_a_line_or_place_where_you_are():
    """The approved wording of Contains' items without a distance (P3-T29c, INF-4)."""
    from mapcore.describe import say
    assert say("contains.inside", name="Hampshire") == "Hampshire, you are inside"
    assert say("contains.here", name="River Itchen") == "River Itchen, here"


def test_a_long_list_ends_in_run_report():
    """The wording of the line after a long list's first 25, and of its report (P4-T17ba1, DP227): it replaces
    Contains' "About 1,349 more not listed" and Bordering's "more, farther away" (P4-T17a, P4-T17q)."""
    from mapcore.describe import say
    assert say("report.line", count="30,285") == "Run report, 30,285 items"
    assert say("report.title_shores", name="Baltic Sea", layer="Islands", count="30,285") == \
        "Shores of Baltic Sea, Islands, 30,285 items"
    assert say("report.title_contains", layer="Villages", name="Somerset", count="312") == \
        "Villages in Somerset, 312 items"
    assert say("report.item", name="Gotland", distance="120 kilometres", direction="north-east") == \
        "Gotland, 120 kilometres north-east"
    assert say("report.shown", shown="23,147", count="30,285") == "23,147 of 30,285 items shown"


def test_a_point_of_interest_is_said_with_its_type_after_its_name():
    """The approved wording of an item of a say_type layer, such as a bus stop (P4-T1f, design 3.10)."""
    from mapcore.describe import say
    assert say("poi_categories.with_type", name="Broadway (Stop E)", type="bus stop") \
        == "Broadway (Stop E), bus stop"
    assert say("poi_categories.words.bench") == "bench"


def test_a_bus_stop_says_its_side_of_the_road():
    """The approved wording of a bus stop's side of the road, the way you travel (P5-T13k)."""
    from mapcore.describe import say, templates
    what = say("network.stop_side", what="bus stop, Dean Road", side=templates()["network_sides"]["left"])
    assert say("network.moved", distance="77 metres", place=what + ".") == "Moved 77 metres to bus stop, Dean Road, on the left."


def test_overlapping_says_areas_lines_crossing_and_along_and_a_lines_areas():
    """The approved wording of Overlapping (P3-T29e, INF-5, INF-6), with the Crossing group's words moved in."""
    from mapcore.describe import say
    where = say("overlapping.where", distance="4 kilometres", direction="north")
    assert where == "4 kilometres north"
    assert say("overlapping.where_inside") == "you are inside" and say("overlapping.where_here") == "here"
    assert say("share.percent", share=14) == "14 percent"
    assert say("share.little") == "less than 1 percent"
    assert say("overlapping.item", name="New Forest National Park", where=where, mine="14 percent",
               theirs="92 percent", current="Hampshire") == ("New Forest National Park, 4 kilometres north, 14 percent "
                                                             "of Hampshire and 92 percent of New Forest National Park "
                                                             "overlap")
    assert say("overlapping.item", name="Burrow Island", where=where, mine="less than 1 percent", theirs="24 percent",
               current="Hampshire") == ("Burrow Island, 4 kilometres north, less than 1 percent of Hampshire and 24 "
                                        "percent of Burrow Island overlap")
    assert say("overlapping.crossing_heading", count=3) == "Lines crossing its border 3"
    assert say("overlapping.crosses_border", name="A8", times=say("overlapping.times_2"), distance="6 kilometres",
               direction="south-west") == "A8, crosses twice, nearest 6 kilometres south-west"
    assert say("overlapping.times_1") == "once" and say("overlapping.times_n", count=5) == "5 times"
    assert say("overlapping.point", number=1, name="A8", distance="6 kilometres", direction="south-west") \
        == "Crossing 1 of A8, 6 kilometres south-west"
    # A line that crosses once has one crossing, said without a number (P3-T32k).
    assert say("overlapping.point_one", name="M3", distance="48 kilometres", direction="north-east") \
        == "Crossing of M3, 48 kilometres north-east"
    # The Search group's first order, as the search ranked the results or a query found them (P3-T32k).
    assert say("panel.order_natural_search") == "best match first"
    assert say("panel.order_natural_nearest") == "nearest first"
    # A search result where you are (P3-T32l): its direction, or "here", or "you are inside".
    assert say("search.item", description="Winchester, England, United Kingdom", where="north-west") \
        == "Winchester, England, United Kingdom, north-west"
    assert say("search.item", description="Winchester, England, United Kingdom", where="here") \
        == "Winchester, England, United Kingdom, here"
    assert say("overlapping.crosses", name="A8", where=where) == "A8, 4 kilometres north, crosses it"
    assert say("overlapping.along_heading", count=1) == "Lines along its border 1"
    assert say("overlapping.along", name="Rhine", where=where) == "Rhine, 4 kilometres north, along its border"
    assert say("overlapping.partly", name="Hampshire", where="you are inside", share="70 percent",
               current="River Itchen") \
        == "Hampshire, you are inside, 70 percent of River Itchen is inside it"
    assert say("overlapping.partly_little", name="France", where=where, current="Rhine") \
        == "France, 4 kilometres north, less than 1 percent of Rhine is inside it"
    assert say("overlapping.order_from_start") == "from its start"
    assert say("overlapping.none", name="Brockenhurst") == "Nothing overlaps Brockenhurst."


def test_moving_through_the_panel_changes_neither_details_nor_the_map(session):
    """P6-T83: only Enter activates an item, so Details stays with the current feature and nothing is drawn."""
    r = session.run("panel.select", item=session.areas[-1].id, group="within")
    assert not (r.redraw or r.details_stale or r.panel_stale or r.announcements or r.sounds)
    assert session.details().splitlines()[0] == "Kent"
    assert not session.scene(400, 300)["highlight"]


def test_the_current_feature_is_the_active_item_of_within(session):
    """P6-T83: said first as Active, and bold; Enter on another makes that one active."""
    def within():
        return next(g for g in session.panel() if g["id"] == "within")["items"]
    assert [i["name"] for i in within() if i.get("bold")] == ["Kent"] == [i["name"] for i in within() if i["label"].startswith("Active, ")]
    session.run("panel.select", item=session.areas[-1].id, group="within")
    assert [i["name"] for i in within() if i.get("bold")] == ["Kent"]   # moving to it is not choosing it
    session.press("Enter", "panel")
    assert [i["name"] for i in within() if i.get("bold")] == ["United Kingdom"]


def test_details_name_type_parents_area_and_source(session):
    lines = session.details().splitlines()
    assert lines[0] == "Kent" and lines[1] == "Type: county of England"   # its tier and the area above (P3-T17)
    assert lines[2].startswith("Part of:") and any(line.startswith("Shape and name: OpenStreetMap, ODbL licence") for line in lines)


def test_the_sounds_in_help_can_be_played(session):
    """DP134: Help, The sounds lists each sound, and each can be played from the list."""
    d = session.run("help.earcons").dialog
    assert d["kind"] == "sounds" and d["play"] == "Play"
    assert d["items"][0] == {"event": "tick", "label": "Moved, click.wav: A step that changed nothing."}
    assert session.run("sound.preview", event="blocked").earcons == ["blocked"]
    assert not session.run("sound.preview", event="blocked").announcements


def test_mute_drops_the_earcons_and_is_a_setting(session):
    session.world.step_index = 0
    session.press("Ctrl+M")
    assert session.press("Up").earcons == [] and session.settings["mute"]
    session.press("Ctrl+M")
    assert session.press("Up").earcons == ["tick"]


def test_settings_are_checked(session):
    assert session.run("settings.set", field="units", value="furlongs").announcements
    assert session.settings["units"] == "metric"
    assert session.run("settings.set", field="nearby_count", value=3).settings_changed
    assert len(session.panel()[1]["items"]) <= 3


def test_the_visible_map_is_width_by_height(session):
    """V gives both sides (DP99). The zoom distance is drawn 300 pixels from the centre
    (DP138), so a 600 pixel side is twice the zoom, and a bigger window shows more."""
    session.map_size = (800, 600)
    assert spoken(session.press("V")) == ["Visible map: 67 kilometres wide by 50 kilometres high."]
    session.map_size = (600, 600)
    assert spoken(session.press("V")) == ["Visible map: 50 kilometres wide by 50 kilometres high."]
    session.map_size = (600, 900)
    assert spoken(session.press("V")) == ["Visible map: 50 kilometres wide by 75 kilometres high."]
    session.map_size = (1200, 1200)            # a bigger window shows more (DP138)
    assert spoken(session.press("V")) == ["Visible map: 100 kilometres wide by 100 kilometres high."]


def test_the_zoom_is_the_distance_to_the_nearer_edge(session):
    """NAV-13, DP138: a point 25 km north is 300 pixels up, the top edge of an 800 by 600 map."""
    from mapcore.render import globe, scene

    view = scene.view_for(session.world, 800, 600)
    lat_edge = session.world.lat + 25000 / 6371008.8 * 180 / 3.141592653589793
    x, y = globe.to_screen(view, 800, 600, lat_edge, session.world.lon)
    assert abs(y) < 1.0 and abs(x - 400) < 1.0


def test_imperial_zoom_and_step_are_round_numbers(session):
    """Checklist 7.5, DP136: imperial zoom and step are round sizes, and Page Up goes on through them."""
    session.run("settings.set", field="units", value="imperial")
    assert "View 20 miles, step 10 miles." in spoken(session.press("H"))[0]     # nearest to 25 kilometres
    assert spoken(session.press("Page Up")) == ["View 50 miles."]
    assert spoken(session.press("Page Down")) == ["View 20 miles."]


def test_only_the_size_that_changed_is_said(session):
    """PO feedback on checklist 7, second pass: the zoom keys say the zoom, the step
    keys the step. Linked, both change, so both are said."""
    assert spoken(session.press("Page Down")) == ["View 20 kilometres."]
    said = spoken(session.press("Shift+Page Down"))[0]
    assert said.startswith("Step ") and "Scale" not in said
    session.run("step.link", on=True)
    said = spoken(session.press("Page Up"))[0]
    assert said.startswith("View 50 kilometres, step ")


def test_linked_both_are_said_even_when_the_nearest_step_is_the_same(session):
    """Web checklist 16.2, desktop 16.2 (P2-T17j, NAV-2, NAV-13): linked, the step is the one in
    the list nearest a quarter of the zoom. With the step sizes of P3-T0f every scale from 1 to
    1,000 kilometres has its own step, so Page Up changes both; both are still said, as NAV-2 asks.
    The same step for two zooms remains below 1 kilometre, tested next."""
    session.press("S")
    assert session.world.step_m == 5000
    assert spoken(session.press("Page Up")) == ["View 100 kilometres, step 10 kilometres."]
    assert session.world.step_m == 10000
    assert spoken(session.press("Page Up")) == ["View 200 kilometres, step 25 kilometres."]
    assert spoken(session.press("Page Down")) == ["View 100 kilometres, step 10 kilometres."]


def test_linked_the_step_keys_say_both_even_when_the_nearest_zoom_is_the_same(session):
    """P2-T17j, NAV-2: the step keys, linked, say the zoom and the step too. Steps of 25 and
    10 metres both give a zoom of 100 metres, the smallest."""
    session.press("S")
    for _ in range(8):   # 5 kilometres down to 10 metres
        said = spoken(session.press("Shift+Page Down"))[0]
        assert said.startswith("View ") and ", step " in said, said
    assert said == "View 200 metres, step 10 metres."


def test_s_links_the_step_to_the_zoom_on_the_map_only(session):
    """PO note on checklist 13.6: S for Link step to zoom. On the map only, so letters in the
    Information panel and Details still go to the item starting with that letter."""
    r = session.press("S")
    assert session.world.link and spoken(r)[0].startswith("Step linked to view.")
    session.press("S")
    assert not session.world.link
    for region in ("panel", "details"):
        assert session.press("S", region) is None and session.press("A", region) is None
    assert not session.world.link


def test_at_the_end_of_the_list_only_that_size_is_said(session):
    for _ in range(40):
        r = session.press("Shift+Page Down")
    assert spoken(r)[0].startswith("Smallest step. Step ") and "Scale" not in spoken(r)[0]


def test_coordinates_have_the_places_the_step_needs(session):
    """PO feedback on checklist 4, second pass: a 25 kilometre step needs one decimal place."""
    assert spoken(session.press("C")) == ["51.2 degrees north, 1.2 degrees east"]
    session.run("settings.set", field="coordinate_places", value="fixed")
    assert spoken(session.press("C")) == ["51.20000 degrees north, 1.20000 degrees east"]


def test_symbol_keys_are_said_as_words(session):
    """PO feedback on checklist 2, second pass: "Ctrl+Comma", not "Ctrl+,", for any symbol."""
    assert "Settings: Ctrl+Comma" in session.press("F1", "map").dialog["text"]
    session.press("Shift+F1")
    assert spoken(session.press("Ctrl+,")) == ["Ctrl+Comma: Settings"]
    assert spoken(session.press("Ctrl+/")) == ["Ctrl+Slash: no command."]
    session.press("Shift+F1")
    r = session.run("keys.remap", command="where.heading", key="Ctrl+,")
    assert spoken(r) == ["Ctrl+Comma is already used by Settings. Choose another key."]
    r = session.run("keys.remap", command="where.heading", key="Ctrl+;")
    assert spoken(r) == ["Heading is now Ctrl+Semicolon."]
    assert next(c for c in session.key_table() if c["name"] == "where.heading")["key_text"] == "Ctrl+Semicolon"


def test_f1_starts_with_short_lines(session):
    """PO feedback on checklist 2, second pass: one short sentence a line."""
    lines = session.press("F1", "map").dialog["text"].splitlines()
    assert lines[0] == "These are the commands that work when the Map has focus."
    assert all(len(line) < 80 for line in lines[:3])


def test_state_and_settings_come_back_after_a_restart(test_pack):
    a = MapSession(packs=[test_pack], saved_state=dict(KENT))
    a.start()
    a.run("settings.set", field="units", value="imperial")
    a.run("move.south")
    a.run("zoom.in")
    saved = a.save()
    b = MapSession(packs=[test_pack], settings=saved["settings"], saved_state=saved["state"])
    assert b.settings["units"] == "imperial"
    assert (b.world.lat, b.world.lon, b.world.zoom_m, b.world.step_m) == (
        a.world.lat, a.world.lon, a.world.zoom_m, a.world.step_m)
    assert spoken(b.start())[0].endswith("Press F1 for keys.")


def test_a_saved_link_comes_back(test_pack):
    a = MapSession(packs=[test_pack], saved_state=dict(KENT))
    a.run("step.link", on=True)
    saved = a.save()
    b = MapSession(packs=[test_pack], settings=saved["settings"], saved_state=saved["state"])
    assert b.world.link and b.settings["link"]


def test_about_keeps_its_lines_so_each_is_read_on_its_own(session):
    import mapcore

    lines = session.run("help.about").dialog["text"].splitlines()
    assert lines == [
        f"TobyMap version {mapcore.version()}.",
        "An accessible map for blind and partially sighted people.",
        "TobyMap is free software under the GNU General Public License version 3.",
        "The spatial voice is Alba, a Scottish English voice from Piper voices, made from recordings by the "
        "University of Edinburgh, licensed CC-BY 4.0.",
        "Every library and its licence is in Licence notices, in the Help menu.",
    ]


def test_about_data_gives_the_attribution(session):
    text = session.run("help.about_data").dialog["text"]
    assert "OpenStreetMap" in text and "ODbL" in text


def test_getting_started_opens_the_page_that_comes_with_tobymap(session):
    """P6-T114: the first item of Help, and the words."""
    r = session.run("help.getting_started")
    assert r.open_url == "help/getting-started.html"
    assert [a["text"] for a in r.announcements] == ["Opening Getting started in your web browser."]


def test_licence_notices_open_the_page_that_comes_with_tobymap(session):
    """P6-T121: a visitor to the website has no installed folder to look in."""
    r = session.run("help.licences")
    assert r.open_url == "help/licences.html"
    assert [a["text"] for a in r.announcements] == ["Opening Licence notices in your web browser."]


@pytest.mark.parametrize("platform, words", [("desktop", "desktop version"), ("browser", "web version")])
def test_report_a_problem_opens_a_new_issue_with_nothing_about_the_place(platform, words):
    """P6-T117, DP345: an issue is public, so only the version and the packs go into it."""
    s = MapSession(platform=platform, packs=[])
    s.start()
    r = s.run("help.report_problem")
    address, query = r.open_url.split("?")
    assert address == "https://github.com/Chessel85/TobyMap/issues/new"
    assert parse_qs(query) == {"template": ["problem.yml"], "packs": ["None"],
                               "version": [f"{mapcore.version()}, {words}"]}
    assert [a["text"] for a in r.announcements] == [
        "Opening a new issue on GitHub in your web browser. You need a GitHub account, which is free, and anyone can "
        "read what you send."]


def test_report_a_problem_names_the_packs_in_use(session):
    pack = session.store.packs[0].manifest
    fields = parse_qs(session.run("help.report_problem").open_url.split("?")[1])
    assert set(fields) == {"template", "version", "packs"}
    assert (pack.get("title") or pack["name"]) in fields["packs"][0]


def test_the_report_form_has_the_fields_tobymap_fills_in(session):
    """P6-T117: GitHub ignores an unknown field or a missing form without a word."""
    fields = parse_qs(session.run("help.report_problem").open_url.split("?")[1])
    folder = Path(__file__).parents[2] / ".github" / "ISSUE_TEMPLATE"
    form = yaml.safe_load((folder / fields.pop("template")[0]).read_text(encoding="utf-8"))
    parts = {p["id"]: p for p in form["body"] if "id" in p}
    assert set(fields) <= set(parts)
    assert [i for i, p in parts.items() if p.get("validations", {}).get("required")] == ["description"]
    assert all(p["attributes"]["render"] == "text" for p in parts.values() if p["type"] == "textarea")


def test_the_earcons_help_lists_the_files(session):
    assert "click.wav" in session.run("help.earcons").dialog["text"]


def test_braille_only_message_is_on_its_own_channel(session):
    r = session.run("speech.braille_test")
    assert r.announcements[0]["channel"] == "braille" and "Braille" in r.announcements[0]["text"]


def test_a_click_moves_the_location_and_describes_the_place(session):
    from mapcore.render import globe, scene as scene_mod

    view = scene_mod.view_for(session.world, 800, 600)
    x, y = globe.to_screen(view, 800, 600, 50.9, 1.2)
    r = session.run("map.click", x=x, y=y, width=800, height=600)
    assert abs(session.world.lat - 50.9) < 0.01 and abs(session.world.lon - 1.2) < 0.01
    assert spoken(r) == ["North Atlantic Ocean"]


def test_hover_is_silent_unless_switched_on(session):
    assert not session.run("map.hover", x=400, y=300, width=800, height=600).announcements
    session.run("settings.set", field="hover_announce", value=True)
    assert spoken(session.run("map.hover", x=400, y=300, width=800, height=600)) == ["Kent"]
    assert (session.world.lat, session.world.lon) == pytest.approx((51.2, 1.2))


def test_the_wheel_changes_the_zoom_one_step(session):
    assert spoken(session.run("map.zoom_to", direction=-1))[0].startswith("View 20 kilometres")
    assert spoken(session.run("map.zoom_to", direction=1))[0].startswith("View 50 kilometres")


# After a zoom, only what changed among the areas Space would say (P4-T14a, the PO's notes on 1.9 and 1.10):
# the smallest area added, or, when none was added but some went, the smallest left. Space still says them all.

def _zoom_to(session, zoom_m):
    session.world.zoom_index = session.world.zoom_list.index(zoom_m)


def test_a_zoom_that_leaves_out_the_county_says_the_first_area_left(session):
    _zoom_to(session, 100000)
    assert spoken(session.press("Space")) == ["Kent, England, United Kingdom"]
    assert spoken(session.press("Page Up")) == ["View 500 kilometres. England"]
    assert spoken(session.press("Space")) == ["England, United Kingdom"]


def test_a_zoom_that_brings_back_the_county_says_only_the_county(session):
    _zoom_to(session, 250000)
    assert spoken(session.press("Page Down")) == ["View 200 kilometres. Kent"]
    assert spoken(session.press("Space")) == ["Kent, England, United Kingdom"]


def test_a_zoom_that_changes_no_area_says_only_the_zoom(session):
    _zoom_to(session, 100000)
    assert spoken(session.press("Page Down")) == ["View 100 kilometres."]


def test_a_zoom_that_adds_one_area_and_leaves_out_another_says_the_one_added(session):
    session.run("layers.set", layer="regions", field="min_zoom_m", value=250000)   # England only from 250 km
    _zoom_to(session, 100000)
    assert spoken(session.press("Space")) == ["Kent, United Kingdom"]
    assert spoken(session.press("Page Up")) == ["View 500 kilometres. England"]
    assert spoken(session.press("Page Down")) == ["View 200 kilometres. Kent"]


def test_a_zoom_that_leaves_no_area_says_why(session):
    session.run("layers.set", layer="countries", field="max_zoom_m", value=1000000)
    _zoom_to(session, 1000000)
    assert spoken(session.press("Page Up")) == ["View 5,000 kilometres. No data at this zoom level"]
    # Nothing was said before, so the whole place is said (orchestrator, P4-T14a).
    assert spoken(session.press("Page Down")) == ["View 2,000 kilometres. England, United Kingdom"]


def test_the_wheel_and_a_burst_of_zooms_say_only_what_changed_too(session):
    _zoom_to(session, 100000)
    assert spoken(session.run("map.zoom_to", direction=1)) == ["View 500 kilometres. England"]
    assert spoken(session.run("map.zoom_to", direction=-1)) == ["View 200 kilometres. Kent"]
    # A burst is compared with what Space would have said before its first zoom (ANN-3).
    assert spoken(session.run_many([("zoom.out", {})] * 4)) == ["View 5,000 kilometres. United Kingdom"]
    assert spoken(session.run_many([("zoom.in", {})] * 4)) == ["View 200 kilometres. Kent"]


def test_the_trace_records_commands_and_what_was_said(session):
    session.press("Space")
    last = session.trace[-1]
    assert last["command"] == "where.am_i" and last["spoken"] == ["Kent, England, United Kingdom"] and last["ms"] >= 0


def test_the_start_option_overrides_the_saved_place_but_keeps_the_zoom(test_pack):
    saved = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}
    s = MapSession(packs=[test_pack], saved_state=saved, start_at="-16.5,179.99")
    assert (s.world.lat, s.world.lon) == (-16.5, 179.99)
    assert s.world.zoom_m == 25000
    ignored = MapSession(packs=[test_pack], saved_state=saved, start_at="nowhere")
    assert (ignored.world.lat, ignored.world.lon) == pytest.approx((51.2, 1.2))


def test_the_key_map_and_key_file_wording_is_approved():
    """The approved wording of Settings, Keys: key maps and key files (P3-T31b)."""
    from mapcore.describe import say
    words = say("ui")
    assert (words["keymap_label"], words["keys_save"], words["keys_open"], words["keys_reset"]) \
        == ("Key map", "Save keys as", "Open key file", "Reset keys")
    assert words["key_files"] == "Key files (*.json)"
    assert say("keys.keymap_chosen", name="Alternative") == "Key map: Alternative."
    assert say("keys.reset_done", name="Alternative") == "Your keys are reset. The keys are those of the Alternative key map."
    assert say("keys.opened", name="Alternative") == "Key file opened. The key map is Alternative."
    assert say("keys.bad_file") == "That is not a key file TobyMap can read, so your keys are not changed."


def test_a_tiny_area_wording_is_approved():
    """The approved wording of an area too small to say as 0.1 square kilometres or more (P4-T17k)."""
    from mapcore.describe import say
    assert say("area_under", value="0.1", unit="square kilometres") == "less than 0.1 square kilometres"
    assert say("details.area", value=say("area_under", value="0.1", unit="square kilometres"))         == "Area: less than 0.1 square kilometres"


def test_no_network_wording_is_approved():
    """The approved wording of network mode where no open pack has a network (P5-T1i, phase 5 plan)."""
    from mapcore.describe import say
    assert say("network.none") == "No network here."


def test_entering_and_leaving_network_mode_wording_is_approved():
    """The approved wording of entering and leaving network mode (P5-T2c; user experience description 5.5, DP274,
    DP283)."""
    from mapcore.describe import say
    assert say("network.not_on_line") == "Not on a line."
    assert say("network.entered_on", line="West End Road", distance="120 metres",
               where="Spring Road and Chessel Avenue") \
        == "Network mode. West End Road, 120 metres ahead to Spring Road and Chessel Avenue."
    junction = say("network.junction", names="Spring Road and Catherines Close")
    assert say("network.entered_at", said=say("network.at_junction", junction=junction)) \
        == "Network mode. Junction of Spring Road and Catherines Close."
    assert say("network.entered_at", said=say("network.at_junction", junction=say("network.dead_end"))) \
        == "Network mode. Dead end."
    assert say("network.to_dead_end") == "a dead end"
    assert say("network.left") == "Left network mode."
    assert say("network.left_to", orientation="North-fixed.") == "Left network mode. North-fixed."
    assert say("network.facing_set") == "In network mode you face along the line. Press N to leave network mode."
    assert say("movement.mode.network") == "Network mode."


def test_the_choices_at_a_junction_wording_is_approved():
    """The approved wording of the choices at a junction (P5-T2e; user experience description 5.5), with their
    directions (P5-T2f). Turning round part way along says network.part_way (P5-T2g)."""
    from mapcore.describe import say
    assert say("network.choice", direction="Right", name="Chessel Avenue", distance="220 metres",
               where="Westfield Road and Hill Lane") == "Right, Chessel Avenue, 220 metres, to Westfield Road and Hill Lane."
    assert say("network.choice_absolute", direction="north-east", name="Spring Road", distance="140 metres",
               where="Catherines Close") == "Spring Road, north-east, 140 metres, to Catherines Close."
    assert say("network.choice_back", name="Spring Road", distance="140 metres", where="Catherines Close") \
        == "Back, Spring Road, the way you came, 140 metres, to Catherines Close."


def test_the_river_words_are_approved():
    """The approved wording of which way you face on a river (P5-T13l) and where a river divides (P5-T13n)."""
    from mapcore.describe import say
    assert say("network.entered_on", line=say("network.downstream", name="River Test"), distance="330 metres",
               where=say("network.to_divide", name="the River Test")) \
        == "Network mode. River Test, downstream, 330 metres ahead to where the River Test divides."
    assert say("network.choice_back", name=say("network.upstream", name="River Test"),
               distance="140 metres", where="Catherines Close") \
        == "Back, River Test, upstream, the way you came, 140 metres, to Catherines Close."
    assert say("network.divides", name="the River Test") == "Where the River Test divides"
    assert say("network.flowing_away", name="Upper Carrier", direction="on the right",
               way=say("network.ways.downstream")) == "Upper Carrier on the right, downstream."
    assert say("network.flowing_away_absolute", name="Upper Carrier", direction="south",
               way=say("network.ways.downstream")) == "Upper Carrier, south, downstream."
    assert say("network.continues_flowing", name="River Test", way=say("network.ways.upstream")) \
        == "River Test continues ahead, upstream."


def test_the_network_mode_words_are_approved():
    """The approved wording of a junction on arrival, each link, and part way along (P5-T2g; user experience
    description 5.5, DP269, DP273)."""
    from mapcore.describe import say, words
    junction = say("network.junction", names="Spring Road and Catherines Close")
    roads = " ".join([say("network.continues", name="Spring Road"),
                      say("network.leads_away", name="Catherines Close", direction=words.network_side_text(90, "words"))])
    assert say("network.at_junction_roads", junction=junction, roads=roads) == (
        "Junction of Spring Road and Catherines Close. Spring Road continues ahead. Catherines Close on the right.")
    assert say("network.at_junction_roads", junction=say("network.dead_end"),
               roads=say("network.ends_here", name="Catherines Close")) == "Dead end. Catherines Close ends here."
    assert say("network.leads_away_absolute", name="Catherines Close", direction="north-east") \
        == "Catherines Close, north-east."
    assert [words.network_side_text(b, "words") for b in (0, 30, 90, 150, 180, 210, 270, 330)] == [
        "ahead", "slightly to the right", "on the right", "sharply to the right", "behind", "sharply to the left",
        "on the left", "slightly to the left"]
    assert say("network.choice", direction="Right", name=say("network.one_way_against", name="Market Street"),
               distance="120 metres", where="High Street") \
        == "Right, Market Street, one way, against the traffic, 120 metres, to High Street."
    assert say("network.one_way_with", name="Market Street") == "Market Street, one way, with the traffic"
    assert say("network.dual_carriageway", name="Bypass") == "Bypass, dual carriageway"
    assert say("network.to_other_end", name="Spring Road") == "the other end of Spring Road"
    assert say("network.choice", direction="Right", name="Chessel Avenue", distance="2 kilometres",
               where=say("network.in_place", where="Moorgreen Road", place="West End")) \
        == "Right, Chessel Avenue, 2 kilometres, to Moorgreen Road, in West End."
    assert say("network.choice", direction="Left", name="footpath", distance="60 metres", where="Spring Road") \
        == "Left, footpath, 60 metres, to Spring Road."


def test_the_roundabout_and_merged_junction_words_are_approved():
    """The approved wording of roundabouts and staggered crossroads (P5-T2m; user experience description 5.5, DP267,
    DP268)."""
    from mapcore.describe import say
    assert say("network.roundabout", count=4) == "Roundabout, 4 exits"
    assert say("network.mini_roundabout", count=3) == "Mini roundabout, 3 exits"
    assert say("network.staggered", names="High Street, Mill Lane and Church Road") \
        == "Staggered crossroads of High Street, Mill Lane and Church Road"
    assert say("network.exits")[:3] == ["First exit", "Second exit", "Third exit"]
    assert say("network.exits")[-1] == "Tenth exit"
    assert say("network.exit_number", number=11) == "Exit 11"
    assert say("network.exit_choice", exit="First exit", direction="left", name="Station Road",
               distance="300 metres", where="High Street") \
        == "First exit, left, Station Road, 300 metres, to High Street."
    assert say("network.exit_choice_absolute", exit="First exit", direction="west", name="Station Road",
               distance="300 metres", where="High Street") \
        == "First exit, Station Road, west, 300 metres, to High Street."
    assert say("network.exit_away", exit="First exit", name="West Avenue", direction="on the left") \
        == "First exit, West Avenue on the left."
    assert say("network.exit_away_absolute", exit="First exit", name="West Avenue", direction="west") \
        == "First exit, West Avenue, west."


def test_the_border_words_are_approved():
    """The approved wording of network mode on borders (P5-T2l; user experience description 5.5, DP279), each area
    by its side from the way you face (P5-T13o)."""
    from mapcore.describe import say
    sides = say("network.border_sides", other="Hampshire", other_side=say("network.sides.right"),
                area="West Sussex", area_side=say("network.sides.left"))
    assert sides == "Hampshire on the right, West Sussex on the left."
    where = say("network.border_where_begins", name="English Channel")
    assert say("network.entered_border", area="West Sussex", facing="south-west", sides=sides,
               distance="19 kilometres", where=where) \
        == ("Network mode, border of West Sussex. Facing south-west. Hampshire on the right, West Sussex on the left. "
            "19 kilometres to where English Channel begins.")
    assert say("network.border_part_way", area="West Sussex", facing="north-east", sides=sides, along="19 kilometres",
               distance="22 kilometres", where=say("network.border_where_begins", name="Surrey")) \
        == ("Border of West Sussex. Facing north-east. Hampshire on the right, West Sussex on the left. "
            "19 kilometres along, 22 kilometres to where Surrey begins.")
    assert say("network.border_next_tripoint") == "the next tripoint"
    assert say("network.border_where_none") == "where the mapped areas end"
    assert say("network.border_end") == "the end of the border"
    assert say("network.border_now", other="English Channel", side="right") == "Now English Channel on the right."
    assert say("network.border_now_round", area="Surrey", other="Kent", side="left") \
        == "Border of Surrey. Now Kent on the left."
    assert say("network.border_still", other="Kent", side="right") == "Kent still on the right."
    assert say("network.border_ends_here") == "The border ends here."
    assert say("network.choice", direction="Right", name=say("network.border_between", one="Surrey", two="Kent"),
               distance="12 kilometres", where=say("network.border_where_begins", name="London")) \
        == "Right, between Surrey and Kent, 12 kilometres, to where London begins."
    assert say("network.choice_back", name=say("network.border_other", other="Surrey", side="right"),
               distance="12 kilometres", where=say("network.border_where_begins", name="London")) \
        == "Back, Surrey on the right, the way you came, 12 kilometres, to where London begins."
    assert say("network.border_nothing") == "no area"
    # The edge of the street detail (P5-T2n, DP271).
    assert say("network.detail_ends.roads") == "End of the street detail. Only main roads beyond here."
    assert say("network.detail_ends.railways") == "End of the railway detail. Only main lines beyond here."
    assert say("network.detail_ends.waterways") == "End of the waterway detail. Only rivers beyond here."
    assert say("network.entered_on", line="Long Road", distance="120 metres",
               where=say("network.to_detail_end.roads")) \
        == "Network mode. Long Road, 120 metres ahead to the end of the street detail."
    assert say("network.to_detail_end.railways") == "the end of the railway detail"
    assert say("network.to_detail_end.waterways") == "the end of the waterway detail"
    # Slip roads and motorway junctions (P5-T13e, DP293), and the end of the main roads (P5-T13d, DP295).
    assert say("network.slip_road") == "Slip road"
    assert say("network.slip_road_to", places="Eastleigh and Southampton Airport") \
        == "Slip road to Eastleigh and Southampton Airport"
    assert say("network.exit_to", junction=say("network.motorway_junction", ref="5"), places="Eastleigh") \
        == "Junction 5, exit to Eastleigh"
    assert say("network.exit_to", junction=say("network.motorway_junction_named", name="Stoneham", ref="5"),
               places="Eastleigh") == "Stoneham, junction 5, exit to Eastleigh"
    assert say("network.exit_unsigned", junction="Junction 5") == "Junction 5, exit"
    assert say("network.exit_only_to", places="Eastleigh") == "Exit to Eastleigh"
    assert say("network.left_out", road="B4245") == "End of the main roads. B4245 is not in your packs"
    assert say("network.left_out_unnamed") == "End of the main roads. The road here is not in your packs"
    assert say("network.to_left_out") == "the end of the main roads"
    assert say("network.part_way", line="Spring Road", along="100 metres", distance="40 metres",
               where="Catherines Close") == "Spring Road, 100 metres along, 40 metres to Catherines Close."
    # Travel arriving says the distance moved first (P5-T13f).
    assert say("network.moved", distance="94 metres", place="junction of Peartree Avenue and Brownlow Avenue") \
        == "Moved 94 metres to junction of Peartree Avenue and Brownlow Avenue"


def test_where_you_are_in_network_mode_wording_is_approved():
    """Space and Details in network mode (P5-T2o, NAV-11; user experience description 5.5, "Where you are")."""
    from mapcore.describe import say
    assert say("network.where", said="Junction of Spring Road and Catherines Close. Spring Road continues ahead. "
               "Catherines Close on the right.", place="Townhill Park, Southampton, Hampshire") \
        == ("Junction of Spring Road and Catherines Close. Spring Road continues ahead. Catherines Close on the right. "
            "Townhill Park, Southampton, Hampshire")
    assert say("network.border_at", area="West Sussex", facing="east",
               sides="Kent on the right, West Sussex on the left.", distance="30 kilometres",
               where=say("network.border_where_begins", name="Sussex")) \
        == "Border of West Sussex. Facing east. Kent on the right, West Sussex on the left. 30 kilometres to where " \
           "Sussex begins."
    assert say("network.border_at_end", area="West Sussex") == "Border of West Sussex. The border ends here."
    # The coast (P5-T13o, P5-T13r).
    sides = say("network.coast_sides", land="Hampshire", land_side="left", sea="English Channel", sea_side="right")
    assert sides == "Hampshire on the left, English Channel on the right."
    assert say("network.entered_coast", facing="east", sides=sides, distance="1.9 kilometres",
               where=say("network.border_where_begins", name="West Sussex")) \
        == ("Network mode, coast. Facing east. Hampshire on the left, English Channel on the right. 1.9 kilometres to "
            "where West Sussex begins.")
    assert say("network.coast_part_way", facing="east", sides=sides, along="1 kilometre", distance="900 metres",
               where=say("network.coast_to_mouth", name="Eastney Lake")) \
        == ("Coast. Facing east. Hampshire on the left, English Channel on the right. 1 kilometre along, 900 metres to "
            "the mouth of Eastney Lake.")
    assert say("network.coast_tripoint", one="Hampshire", two="West Sussex") \
        == "Where Hampshire and West Sussex meet on the coast"
    assert say("network.coast_now", land="West Sussex", side="left") == "Now West Sussex on the left."
    assert say("network.coast_river_mouth", water="English Channel") == "River mouth, English Channel"
    assert say("network.coast_river_mouth_only") == "River mouth"
    assert say("network.coast_to_river_mouth") == "a river mouth"
    assert say("network.coast_end") == "the end of the coast"
    assert say("network.coast_ends") == "End of the coast"
    assert say("network.choice_back", name=say("network.coast_link", land="Portsmouth", side="right"),
               distance="2.2 kilometres", where=say("network.coast_to_river_mouth")) \
        == "Back, coast, Portsmouth on the right, the way you came, 2.2 kilometres, to a river mouth."
    assert say("network.coast_at", junction="Mouth of Salterns Lake, English Channel", facing="north-west",
               sides="Portsmouth on the left, English Channel on the right.", distance="2.2 kilometres",
               where="a river mouth") \
        == ("Mouth of Salterns Lake, English Channel. Facing north-west. Portsmouth on the left, English Channel on "
            "the right. 2.2 kilometres to a river mouth.")
    # Enter on "Nearest point" in Bordering (P5-T13p).
    assert say("panel.border_gone", name="West Sussex", place="Buriton, East Hampshire, Hampshire") \
        == "Nearest point on the border of West Sussex. Buriton, East Hampshire, Hampshire"
    road = say("details.network_name_kind", name="Cedar Road", kind="residential street")
    assert say("details.network_road", name=road, distance="280 metres", direction="on the right",
               where="a dead end") == "Cedar Road, residential street, 280 metres, on the right, to a dead end."
    assert say("details.network_road_back", name=road, distance="280 metres", direction="behind",
               where="a dead end") \
        == "Cedar Road, residential street, 280 metres, behind, the way you came, to a dead end."
    assert say("details.network_exit", exit="First exit", line="West Avenue, 250 metres, on the left, to a dead end.") \
        == "First exit, West Avenue, 250 metres, on the left, to a dead end."
    assert say("details.network_length", value="400 metres") == "Length: 400 metres"
    assert say("details.network_ahead", distance="100 metres", where="Church Road") \
        == "Ahead, 100 metres to Church Road."
    assert say("details.network_behind", distance="300 metres", where="a dead end") \
        == "Behind, 300 metres to a dead end."
    assert say("details.network_kinds.rail") == "railway line"


def test_the_network_direction_words_are_approved():
    """Network mode's direction words, the setting Network mode directions' Words (P5-T2f, DP277)."""
    from mapcore.describe import words
    assert [words.network_direction_text(b, "words") for b in (0, 30, 90, 150, 180, 210, 270, 330)] == [
        "ahead", "slightly right", "right", "sharply right", "back", "sharply left", "left", "slightly left"]


def test_bordering_says_an_area_that_touches_at_a_point():
    """The approved wording of an area that meets the current one with under 10 metres of border (P3-T32b)."""
    from mapcore.describe import say
    where = say("overlapping.where", distance="12 kilometres", direction="north-west")   # its nearest point (P3-T32m)
    assert say("bordering.touches", name="Belgium", where=where) == "Belgium, 12 kilometres north-west, touches at a point"
    assert say("hierarchy.across_touches", name="Belgium", direction="north-west") \
        == "Belgium, north-west, touches at a point"


def test_the_stretches_of_coast_wording_is_approved():
    """The approved wording of Bordering's stretches of coast (P3-T30b, the PO's answers to P3-T30a of 20 November
    2026), each said at its nearest point (P3-T32m), from Winchester."""
    from mapcore.describe import say
    name = say("bordering.stretch_sea", sea="English Channel",
               name=say("bordering.stretch_from_to", west="Bournemouth, Christchurch and Poole", east="Southampton"))
    where = say("overlapping.where", distance="21 kilometres", direction="south")
    assert say("bordering.stretch", name=name, where=where, length="83 kilometres", share="44 percent") \
        == "Coast from Bournemouth, Christchurch and Poole to Southampton, English Channel, 21 kilometres south, " \
           "83 kilometres, 44 percent"
    assert say("bordering.stretch_both", west="Hampshire") == "Coast with Hampshire at both ends"
    assert say("bordering.stretch_end_meets", other="Southampton", distance="21 kilometres", direction="south") \
        == "End of the coast, where Southampton meets it, 21 kilometres south"
    assert say("bordering.stretch_end", distance="21 kilometres", direction="south") \
        == "End of the coast, 21 kilometres south"
    assert say("bordering.islands", length="46 kilometres", share="25 percent") == "Coast of islands, 46 kilometres, 25 percent"
    assert say("bordering.island", name="Hayling Island", where=say("overlapping.where", distance="36 kilometres",
                                                                    direction="south-east"), length="35 kilometres") \
        == "Hayling Island, 36 kilometres south-east, 35 kilometres round"
    assert say("bordering.islands_none", length="1 kilometre") == "No island here with 1 kilometre of coast or more."


def test_go_to_opens_with_the_current_coordinates_in_a_form_it_accepts(session):
    """P4-T17aj: the box starts filled with where you are, and what it holds goes back in unchanged."""
    from mapcore.geo import parse

    value = session.run("goto.coordinates").dialog["value"]
    lat, lon = parse.parse_coordinates(value)
    assert abs(lat - session.world.lat) < 1e-4 and abs(lon - session.world.lon) < 1e-4
    assert session.run("goto.set", text=value).error is None


def test_cancel_in_search_leaves_the_search_group_as_it_was(session):
    """P4-T17ah (checklist 8.5): results seen while typing are not kept when you cancel."""
    session.search("austria")
    before = (dict(session.search_found), session.search_title, session.search_order)
    assert before[0]
    d = session.run("search.open").dialog
    session.run(d["query"], text="germany", scope="all")
    assert tuple(session.search_found) != tuple(before[0])
    session.run(d["cancel_command"])
    assert (dict(session.search_found), session.search_title, session.search_order) == before
