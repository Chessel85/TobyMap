"""P6-T12: reference areas (DP311; INF-1, PLT-5, ACC-7).

Shift+R adds the area you are in, or the current feature, to a list kept with your settings; Details compares the
current area with the reference area nearest it in size: "About a quarter the size of Hampshire." Ctrl+Shift+R opens the
Reference areas dialog: smallest first, Remove, OK and Cancel, with removals held until OK.
"""
from __future__ import annotations

import pytest

from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.describe import words
from mapcore.session import MapSession

HAMPSHIRE, ENGLAND, UK = "osm:r172799", "osm:r58447", "osm:r62149"
WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}


def spoken(r) -> list[str]:
    return [a["text"] for a in r.announcements if a["channel"] == "speech"]


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(WINCHESTER))
    s.start()
    yield s
    s.store.close()


def _add(s, identifier):
    s.set_current_feature(identifier)
    return s.run("reference.add")


def _details_line(s, identifier):
    s.run("panel.select", item=identifier)
    return next((t for t in s.details().splitlines() if t.startswith("About ") and "north to south" not in t), None)


# Keys and menus ----------------------------------------------------------------------------------------------------

def test_shift_r_adds_and_ctrl_shift_r_opens_the_dialog_from_the_tools_menu():
    assert registry.by_name("reference.add").menu == "Tools" and registry.by_name("reference.add").region == "map"
    assert registry.by_name("reference.dialog_open").menu == "Tools"
    assert registry.by_name("reference.dialog_open").region == "global"
    windows = keymaps.resolve(None, "desktop", "windows")
    assert windows["reference.add"] == "Shift+R" and windows["reference.dialog_open"] == "Ctrl+Shift+R"
    assert keymaps.resolve(None, "desktop", "mac")["reference.dialog_open"] == "Shift+Cmd+R"
    # Ctrl+Shift+R (Cmd+Shift+R) reloads the page in the browsers.
    assert keymaps.resolve(None, "web", "windows")["reference.dialog_open"] == "Alt+Shift+R"
    assert keymaps.resolve(None, "web", "mac")["reference.dialog_open"] == "Ctrl+Shift+R"
    assert keymaps.resolve(None, "web", "windows")["reference.add"] == "Shift+R"


# Adding ------------------------------------------------------------------------------------------------------------

def test_shift_r_adds_the_area_you_are_in_with_its_size(s):
    r = s.run("reference.add")
    assert spoken(r) == ["Hampshire added to reference areas, 3,700 square kilometres."]
    assert r.settings_changed and r.details_stale
    assert s.settings.reference_areas == [{"id": HAMPSHIRE, "name": "Hampshire", "km2": pytest.approx(3700.274)}]


def test_adding_twice_says_so_and_changes_nothing(s):
    s.run("reference.add")
    r = s.run("reference.add")
    assert spoken(r) == ["Hampshire is already a reference area."] and not r.settings_changed
    assert len(s.settings.reference_areas) == 1


def test_it_adds_the_current_feature_in_hierarchy_mode(s):
    assert spoken(_add(s, ENGLAND)) == ["England added to reference areas, 23,400 square kilometres."]


def test_with_no_area_it_says_so(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": -30.0, "lon": 100.0, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        r = s.run("reference.add")
        assert spoken(r) == ["Not in an area."] and s.settings.reference_areas == []
    finally:
        s.store.close()


def test_the_list_is_in_order_of_size(s):
    for identifier in (UK, HAMPSHIRE, ENGLAND):
        _add(s, identifier)
    assert [r["name"] for r in s.settings.reference_areas] == ["Hampshire", "England", "United Kingdom"]


# Details -----------------------------------------------------------------------------------------------------------

def test_details_says_nothing_with_an_empty_list(s):
    assert _details_line(s, HAMPSHIRE) is None


def test_details_compares_with_the_nearest_in_size_after_width_and_height(s):
    _add(s, ENGLAND)
    _add(s, UK)
    s.run("panel.select", item=HAMPSHIRE)
    lines = s.details().splitlines()
    i = next(k for k, t in enumerate(lines) if t.endswith("north to south."))
    # 3,700 against 23,400 (6.3 times) and 249,000 (67 times): England is nearer; 1/6.3 is nearest a fifth
    assert lines[i + 1] == "About a fifth the size of England."


def test_an_area_is_never_compared_with_itself(s):
    _add(s, HAMPSHIRE)
    assert _details_line(s, HAMPSHIRE) is None   # its only reference is itself
    _add(s, UK)
    # England: Hampshire is 6.3 times smaller, the United Kingdom 10.6 times larger; never England itself
    _add(s, ENGLAND)
    assert _details_line(s, ENGLAND) == "About 6 times the size of Hampshire."


def test_the_name_is_said_as_after_of(s):
    _add(s, UK)
    assert _details_line(s, ENGLAND) == "About an eleventh the size of the United Kingdom."   # 23,400 of 249,000


def test_a_reference_area_is_compared_when_its_pack_is_not_open(s):
    s.settings.reference_areas = [{"id": "osm:r154350", "name": "Isle of Wight", "km2": 380.0}]
    assert _details_line(s, HAMPSHIRE) == "About 10 times the size of the Isle of Wight."


@pytest.mark.parametrize("ratio, said", [
    # P6-T13f: every fraction ends "the size of", as the whole numbers do (the PO, batch 1 results 8.3)
    (1 / 50, "a fiftieth the size of"), (1 / 18, "an eighteenth the size of"), (1 / 12, "a twelfth the size of"),
    (0.1, "a tenth the size of"), (0.2, "a fifth the size of"), (0.25, "a quarter the size of"),
    (1 / 3, "a third the size of"), (0.5, "half the size of"),
    (2 / 3, "two thirds the size of"), (0.75, "three quarters the size of"), (1.0, "the same size as"),
    (1.5, "one and a half times the size of"), (2.0, "twice the size of"), (3.0, "3 times the size of"),
    (10.0, "10 times the size of"), (14.0, "14 times the size of"), (40.0, "40 times the size of"),
    (1 / 200, "a two hundredth the size of"), (1 / 80, "an eightieth the size of"),
    (1 / 1000, "a thousandth the size of"),
    (1 / 5000, "less than a thousandth the size of"), (1234.0, "1,200 times the size of"),
])
def test_each_wording_from_a_fiftieth_to_40_times(ratio, said):
    assert words.size_ratio_text(ratio) == said


def test_each_is_the_nearest_of_the_list(s):
    assert words.size_ratio_text(0.3) == "a third the size of"   # nearer a third (1.11 times) than a quarter (1.2 times)
    assert words.size_ratio_text(0.9) == "the same size as"
    assert words.size_ratio_text(1.3) == "one and a half times the size of"
    assert words.size_ratio_text(2.6) == "3 times the size of"


# Kept between sessions ---------------------------------------------------------------------------------------------

def test_the_list_is_kept_with_the_settings(s, test_pack):
    _add(s, ENGLAND)
    _add(s, HAMPSHIRE)
    saved = s.save()["settings"]
    again = MapSession(packs=[test_pack], settings=saved, saved_state=dict(WINCHESTER))
    again.start()
    try:
        assert [r["name"] for r in again.settings.reference_areas] == ["Hampshire", "England"]
        assert _details_line(again, HAMPSHIRE) == "About a fifth the size of England."
    finally:
        again.store.close()


def test_a_damaged_list_keeps_what_it_can():
    from mapcore.settings import Settings

    kept = Settings.from_dict({"reference_areas": [{"id": "a", "name": "A", "km2": 5}, {"id": "a", "name": "A", "km2": 5},
                                                   {"id": "b", "name": "B"}, "nonsense", {"id": "c", "name": "C", "km2": 0}]})
    assert kept.reference_areas == [{"id": "a", "name": "A", "km2": 5.0}]


def test_reset_all_settings_keeps_them_as_it_keeps_bookmarks(s):
    _add(s, HAMPSHIRE)
    s.run("settings.reset_confirm")
    assert [r["name"] for r in s.settings.reference_areas] == ["Hampshire"]


# The dialog --------------------------------------------------------------------------------------------------------

def test_the_dialog_lists_them_smallest_first(s):
    for identifier in (UK, HAMPSHIRE, ENGLAND):
        _add(s, identifier)
    d = s.run("reference.dialog_open").dialog
    assert d["kind"] == "reference_areas" and d["title"] == "Reference areas"
    assert d["words"] == {"list": "Reference areas", "remove": "Remove", "ok": "OK", "cancel": "Cancel"}
    assert [i["label"] for i in d["listing"]["items"]] == [
        "Hampshire, 3,700 square kilometres", "England, 23,400 square kilometres",
        "United Kingdom, 249,000 square kilometres"]
    assert d["listing"]["current"] == 0 and all(i["removable"] for i in d["listing"]["items"])


def test_an_empty_list_has_one_line_that_cannot_be_removed(s):
    d = s.run("reference.dialog_open").dialog
    (item,) = d["listing"]["items"]
    assert not item["removable"] and item["label"].startswith("No reference areas.")
    assert s.run(d["remove"], index=0).reference_areas is None


def test_remove_is_held_until_ok(s):
    for identifier in (HAMPSHIRE, ENGLAND, UK):
        _add(s, identifier)
    d = s.run("reference.dialog_open").dialog
    r = s.run(d["remove"], index=1)
    assert spoken(r) == ["England removed. OK keeps the change."]
    assert [i["label"].split(",")[0] for i in r.reference_areas["items"]] == ["Hampshire", "United Kingdom"]
    assert r.reference_areas["current"] == 1   # on the next one
    assert len(s.settings.reference_areas) == 3 and not r.settings_changed   # not yet
    ok = s.run(d["apply"])
    assert ok.settings_changed and [x["name"] for x in s.settings.reference_areas] == ["Hampshire", "United Kingdom"]


def test_cancel_keeps_the_list_as_it_was(s):
    for identifier in (HAMPSHIRE, ENGLAND):
        _add(s, identifier)
    d = s.run("reference.dialog_open").dialog
    s.run(d["remove"], index=0)
    # Cancel runs nothing; the next time the dialog opens, from the list as it is.
    d = s.run("reference.dialog_open").dialog
    assert len(d["listing"]["items"]) == 2 and len(s.settings.reference_areas) == 2


def test_ok_with_no_change_saves_nothing(s):
    _add(s, HAMPSHIRE)
    d = s.run("reference.dialog_open").dialog
    assert not s.run(d["apply"]).settings_changed


def test_removing_the_last_stands_on_the_one_before(s):
    for identifier in (HAMPSHIRE, ENGLAND):
        _add(s, identifier)
    d = s.run("reference.dialog_open").dialog
    assert s.run(d["remove"], index=1).reference_areas["current"] == 0
    r = s.run(d["remove"], index=0)
    assert not r.reference_areas["items"][0]["removable"]
