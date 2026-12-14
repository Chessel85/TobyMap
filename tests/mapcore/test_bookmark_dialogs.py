"""The bookmark manager and the bookmark list dialog (P4-T8e; USR-3, ACC-7, DP219 point 7).

The manager is for the bookmark lists; the list dialog for one list's bookmarks. Each has OK and Cancel; changes are
held until the manager's OK, each Cancel drops its own dialog's changes, and deleting asks first (P4-T17w)."""
import json

import pytest

from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    b = s.bookmarks
    b.lists[0].name = "Castles"
    b.add(0, "Winchester", 51.06, -1.31, feature="Hampshire")
    b.add(0, "Alpha", 51.06, -1.11)
    b.add(0, "Corfe", 50.6, -2.05)
    b.new_list("Holidays")
    b.add(1, "Rome", 41.9, 12.5)
    b.new_list("Empty")
    yield s
    s.store.close()


def said(r) -> str:
    return " ".join(a["text"] for a in r.announcements)


def names(s, li):
    return [m.name for m in s.bookmarks.lists[li].bookmarks]


def written(r) -> list[str]:
    """The lists in the file text the shell would write."""
    return [l["name"] for l in json.loads(r.bookmarks)["tobymap"]["lists"]]


def ok(s) -> list[str]:
    """The manager's OK: the lists written."""
    r = s.run("bookmark.manager_ok")
    assert r.bookmarks is not None and r.panel_stale and r.redraw
    return written(r)


# The keys and the menu -------------------------------------------------------------------------------

def test_the_manager_is_on_ctrl_shift_b_and_cmd_shift_b_and_in_the_tools_menu():
    assert registry.default_key("bookmark.manager_open") == "Ctrl+Shift+B"
    assert registry.by_name("bookmark.manager_open").menu == "Tools"
    for version in ("desktop", "browser"):
        assert keymaps.resolve(None, version, "mac")["bookmark.manager_open"] == "Shift+Cmd+B"
    assert registry.command_for_key("desktop", "Ctrl+Shift+B", "map").name == "bookmark.manager_open"
    assert registry.command_for_key("desktop", "Ctrl+Shift+B", "panel").name == "bookmark.manager_open"


def test_the_list_dialog_has_no_key_and_is_in_the_tools_menu():
    c = registry.by_name("bookmark.list_open")
    assert c.menu == "Tools" and not registry.default_key("bookmark.list_open")


# The bookmark manager --------------------------------------------------------------------------------

def test_the_manager_opens_on_the_first_list_says_only_its_title_and_each_list_with_its_count(s):
    s.bookmarks.use(1)
    d = s.run("bookmark.manager_open").dialog
    assert d["kind"] == "bookmark_manager" and d["title"] == "Bookmark manager"
    assert "help" not in d   # nothing but the title is said as it opens (P4-T17w)
    assert d["lists"]["current"] == 0
    assert [i["label"] for i in d["lists"]["items"]] == ["Castles, 3 bookmarks", "Holidays, 1 bookmark", "Empty, no bookmarks"]
    assert [i["on"] for i in d["lists"]["items"]] == [True, True, True]


def test_each_button_has_words_and_an_access_letter_and_there_are_ok_and_cancel(s):
    d = s.run("bookmark.manager_open").dialog
    w, a = d["words"], d["access"]
    assert [w[k] for k in ("new", "rename", "open_list", "up", "down", "delete", "zoom", "save_file", "open_file", "ok",
                           "cancel")] == \
        ["New list", "Rename", "Open list", "Move up", "Move down", "Delete list", "Scale range", "Save to a file",
         "Load a file", "OK", "Cancel"]
    assert a == {"open_list": "O", "new": "N", "rename": "R", "up": "U", "down": "D", "delete": "T", "zoom": "C",
                 "save_file": "S", "open_file": "L"}
    assert all(w[k].lower().find(letter.lower()) >= 0 for k, letter in a.items())   # each letter is in its word
    assert (d["commands"]["ok"], d["commands"]["cancel"]) == ("bookmark.manager_ok", "bookmark.manager_cancel")


def test_move_up_and_down_are_unavailable_at_the_ends(s):
    items = s.run("bookmark.manager_open").dialog["lists"]["items"]
    assert [(i["up"], i["down"]) for i in items] == [(False, True), (True, True), (True, False)]


def test_a_zoom_range_is_in_the_line_and_a_list_with_none_has_no_words_for_it(s):
    s.run("bookmark.manager_zoom", index=0, low=1000, high=100000)
    items = s.run("bookmark.manager_open").dialog["lists"]["items"]
    assert items[0]["label"] == "Castles, 3 bookmarks, scale from 1 kilometre to 100 kilometres"
    assert items[1]["label"] == "Holidays, 1 bookmark"


def test_a_new_list_goes_to_the_end_chosen_and_is_kept_by_ok(s):
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_new", text="  Forts ")
    assert [i["name"] for i in r.bookmark_manager["items"]] == ["Castles", "Holidays", "Empty", "Forts"]
    assert r.bookmark_manager["current"] == 3
    assert said(r) == ""   # the focus on the new line says it
    assert r.bookmarks is None and not r.panel_stale   # held until OK
    assert ok(s) == ["Castles", "Holidays", "Empty", "Forts"]


def test_a_new_list_with_no_name_or_a_name_in_use_is_refused_and_changes_nothing(s):
    r = s.run("bookmark.manager_new", text="  ")
    assert r.error == "Type a name for the list." and r.bookmarks is None
    r = s.run("bookmark.manager_new", text="holidays")
    assert r.error == "There is already a bookmark list called holidays. Type another name."
    assert len(s.bookmarks.lists) == 3


def test_rename_says_what_changed_and_keeps_the_bookmarks(s):
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_rename", index=0, text="Forts")
    assert said(r) == "Renamed Castles to Forts." and s.bookmarks.lists[0].name == "Forts"
    assert names(s, 0) == ["Winchester", "Alpha", "Corfe"]
    assert s.run("bookmark.manager_rename", index=0, text="holidays").error is not None   # another list's name
    assert said(s.run("bookmark.manager_rename", index=0, text="forts")) == "Renamed Forts to forts."   # other capitals
    r = s.run("bookmark.manager_rename", index=0, text="forts")
    assert r.bookmarks is None and said(r) == ""   # no change, nothing said
    assert ok(s)[0] == "forts"


def test_move_up_and_down_follow_the_list_and_say_nothing(s):
    s.bookmarks.use(0)
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_move", index=0, by=1)
    assert [i["name"] for i in r.bookmark_manager["items"]] == ["Holidays", "Castles", "Empty"]
    assert r.bookmark_manager["current"] == 1 and said(r) == ""
    assert s.bookmarks.lists[s.bookmarks.last_used].name == "Castles"   # the list used last is the same list
    r = s.run("bookmark.manager_move", index=0, by=-1)   # the first cannot go up: nothing changes
    assert r.bookmarks is None and r.bookmark_manager is None
    assert ok(s) == ["Holidays", "Castles", "Empty"]


def test_on_and_off_is_the_check_box_and_says_nothing(s):
    r = s.run("bookmark.manager_on", index=1, on=False)
    assert not s.bookmarks.lists[1].on and said(r) == "" and r.bookmark_manager["items"][1]["on"] is False
    s.run("bookmark.manager_on", index=1, on=True)
    assert s.bookmarks.lists[1].on


def test_the_zoom_range_is_set_and_said_and_a_minimum_over_the_maximum_is_refused(s):
    r = s.run("bookmark.manager_zoom", index=1, low=0, high=50000)
    assert said(r) == "Scale range of Holidays: up to 50 kilometres." and s.bookmarks.lists[1].max_zoom_m == 50000
    assert r.bookmark_manager["items"][1]["max_zoom_m"] == 50000
    r = s.run("bookmark.manager_zoom", index=1, low=5000, high=1000)
    assert r.error == s.run("layers.check", low=5000, high=1000).error   # the layers' words
    assert s.bookmarks.lists[1].max_zoom_m == 50000 and r.bookmarks is None
    r = s.run("bookmark.manager_zoom", index=1, low=0, high=None)
    assert said(r) == "Scale range of Holidays: every scale."


def test_the_zoom_dialog_offers_the_zooms_the_layers_dialog_does(s):
    d = s.run("bookmark.manager_open").dialog
    assert d["zooms"] == s.run("layers.open").dialog["zooms"]
    assert d["every_zoom"] == "No limit" and d["words"]["min_zoom"] and d["words"]["max_zoom"]


def test_delete_list_asks_with_the_count_and_cancel_runs_nothing(s):
    r = s.run("bookmark.manager_delete", index=0)
    q = r.dialog
    assert q["kind"] == "confirm" and q["text"] == "Delete the list Castles and its 3 bookmarks?"
    assert (q["ok"], q["cancel"]) == ("Delete", "Cancel") and q["submit"] == "bookmark.manager_delete_confirm"
    assert len(s.bookmarks.lists) == 3 and r.bookmarks is None
    assert s.run("bookmark.manager_delete", index=1).dialog["text"] == "Delete the list Holidays and its 1 bookmark?"
    assert s.run("bookmark.manager_delete", index=2).dialog["text"] == "Delete the list Empty?"


def test_delete_list_goes_after_yes_and_says_so_and_is_written_by_ok(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.manager_delete", index=1)
    r = s.run("bookmark.manager_delete_confirm")
    assert said(r) == "Deleted Holidays." and r.bookmarks is None
    assert r.bookmark_manager["current"] == 1 and [i["name"] for i in r.bookmark_manager["items"]] == ["Castles", "Empty"]
    assert s.run("bookmark.manager_delete_confirm").earcons == ["blocked"]   # asked once, answered once
    assert ok(s) == ["Castles", "Empty"]


def test_deleting_the_only_list_says_a_new_empty_bookmarks_list_follows(s):
    s.run("bookmark.manager_open")
    for _ in range(2):
        s.run("bookmark.manager_delete", index=0)
        s.run("bookmark.manager_delete_confirm")
    q = s.run("bookmark.manager_delete", index=0).dialog["text"]
    assert q == "Delete the list Empty? It is the only list, so you will then have a new empty list, Bookmarks."
    s.run("bookmark.manager_open")
    r = s.run("bookmark.manager_delete_confirm")
    assert r.bookmark_manager["items"][0]["label"] == "Bookmarks, no bookmarks"


def test_save_and_open_file_ask_the_shell_and_change_nothing_themselves(s):
    """What they offer and say is in test_bookmark_files.py (P4-T9b, P4-T9c)."""
    r = s.run("bookmark.manager_save_file", index=0)
    assert r.dialog["kind"] == "choose" and r.bookmarks is None
    r = s.run("bookmark.manager_open_file")
    assert r.open_file["submit"] == "bookmark.manager_file_opened" and r.bookmarks is None and not said(r)


def test_the_manager_listing_is_asked_for_again_after_the_list_dialog(s):
    s.run("bookmark.list_delete", list=0, index=0)
    s.run("bookmark.list_delete_confirm")
    r = s.run("bookmark.manager_listing", index=1)
    assert r.bookmark_manager["current"] == 1
    assert r.bookmark_manager["items"][0]["label"] == "Castles, 2 bookmarks"


# The bookmark list dialog ----------------------------------------------------------------------------

def test_the_list_dialog_opens_from_the_manager_for_the_chosen_list(s):
    d = s.run("bookmark.list_open", index=1).dialog
    assert d["kind"] == "bookmark_list" and d["title"] == "Bookmarks in Holidays" and d["list"] == 1
    assert [i["label"] for i in d["lists"]["items"]] == ["Rome"]
    assert [t["name"] for t in d["lists"]["targets"]] == ["Castles", "Empty"]
    assert [d["words"][k] for k in ("up", "down", "copy", "move", "delete", "ok", "cancel")] == \
        ["Move up", "Move down", "Copy to list", "Move to list", "Delete", "OK", "Cancel"]
    assert d["access"] == {"target_label": "O", "copy": "C", "move": "M", "delete": "T"}
    assert (d["commands"]["ok"], d["commands"]["cancel"]) == ("bookmark.list_ok", "bookmark.list_cancel")


def test_the_list_dialog_from_the_map_menu_is_the_list_used_last(s):
    s.bookmarks.use(1)
    assert s.run("bookmark.list_open").dialog["list"] == 1


def test_an_empty_list_says_so_and_the_only_list_has_no_other_list_to_go_to(s):
    d = s.run("bookmark.list_open", index=2).dialog
    assert d["lists"]["items"] == [] and d["lists"]["empty"] == "This list has no bookmarks."
    for index in (2, 1):
        s.run("bookmark.manager_delete", index=index)
        s.run("bookmark.manager_delete_confirm")
    assert s.run("bookmark.list_open", index=0).dialog["lists"]["targets"] == []


def test_move_up_and_down_in_the_list_say_nothing_and_are_unavailable_at_the_ends(s):
    items = s.run("bookmark.list_open", index=0).dialog["lists"]["items"]
    assert [(i["up"], i["down"]) for i in items] == [(False, True), (True, True), (True, False)]
    r = s.run("bookmark.list_move", list=0, index=0, by=1)
    assert names(s, 0) == ["Alpha", "Winchester", "Corfe"] and r.bookmark_list["current"] == 1 and said(r) == ""
    assert r.bookmarks is None   # held until OK
    assert s.run("bookmark.list_move", list=0, index=2, by=1).bookmarks is None   # the last cannot go down


def test_copy_to_another_list_keeps_the_original_numbers_a_used_name_and_says_what_it_did(s):   # P5-T8i, DP256
    r = s.run("bookmark.list_copy", list=0, index=1, target=1)
    assert said(r) == "Copied Alpha to Holidays"
    assert names(s, 0) == ["Winchester", "Alpha", "Corfe"] and names(s, 1) == ["Rome", "Alpha_1"]
    r = s.run("bookmark.list_copy", list=1, index=0, target=2)
    assert said(r).startswith("Copied Rome to ") and names(s, 2) == ["Rome_1"]
    assert r.bookmark_list["current"] == 0


def test_move_to_another_list_takes_it_out_and_the_focus_goes_to_the_next(s):
    r = s.run("bookmark.list_move_to", list=0, index=1, target=2)
    assert names(s, 0) == ["Winchester", "Corfe"] and names(s, 2) == ["Alpha"]
    assert said(r) == "Moved Alpha to Empty" and r.bookmark_list["current"] == 1
    assert [i["label"] for i in r.bookmark_list["items"]] == ["Winchester", "Corfe"]


def test_copy_or_move_to_the_same_or_no_list_does_nothing(s):
    assert s.run("bookmark.list_copy", list=0, index=0, target=0).earcons == ["blocked"]
    assert s.run("bookmark.list_move_to", list=0, index=0, target=9).earcons == ["blocked"]
    assert s.run("bookmark.list_copy", list=0, index=7, target=1).earcons == ["blocked"]
    assert names(s, 0) == ["Winchester", "Alpha", "Corfe"]


def test_delete_a_bookmark_asks_then_says_nothing_and_the_focus_goes_to_the_next(s):
    q = s.run("bookmark.list_delete", list=0, index=1).dialog
    assert q["text"] == "Delete the bookmark Alpha from Castles?" and q["cancel"] == "Cancel"
    assert q["submit"] == "bookmark.list_delete_confirm" and names(s, 0) == ["Winchester", "Alpha", "Corfe"]
    r = s.run("bookmark.list_delete_confirm")
    assert said(r) == "" and names(s, 0) == ["Winchester", "Corfe"]
    assert r.bookmark_list["current"] == 1


def test_deleting_the_last_bookmark_leaves_an_empty_list_dialog(s):
    s.run("bookmark.list_delete", list=1, index=0)
    r = s.run("bookmark.list_delete_confirm")
    assert r.bookmark_list["items"] == [] and r.bookmark_list["empty"] == "This list has no bookmarks."


def test_a_current_bookmark_that_is_deleted_here_is_no_longer_current(s):
    s.panel(open={"bookmarks"})
    s.run("panel.go", item="bookmark:0:1", group="bookmarks")
    assert s.current_bookmark is not None
    s.run("bookmark.list_delete", list=0, index=1)
    s.run("bookmark.list_delete_confirm")
    assert s.current_bookmark is None


# Moving keeps the name (P4-T17w, carried from P4-T17v) ---------------------------------------------------------

def test_a_bookmark_moved_to_another_list_and_back_keeps_its_name(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.list_open", index=0)
    s.run("bookmark.list_move_to", list=0, index=0, target=1)   # Winchester to Holidays
    assert names(s, 1) == ["Rome", "Winchester"]
    s.run("bookmark.list_ok")
    s.run("bookmark.list_open", index=1)
    s.run("bookmark.list_move_to", list=1, index=1, target=0)   # and back
    s.run("bookmark.list_ok")
    ok(s)
    assert names(s, 0) == ["Alpha", "Corfe", "Winchester"]


def test_a_bookmark_moved_where_another_has_its_name_is_numbered(s):
    s.bookmarks.add(1, "Alpha", 41.0, 12.0)
    s.run("bookmark.list_move_to", list=0, index=1, target=1)
    assert names(s, 1) == ["Rome", "Alpha", "Alpha_1"]


# OK and Cancel (P4-T17w) ---------------------------------------------------------------------------------------

def test_the_managers_cancel_leaves_the_bookmarks_as_they_were_when_it_opened(s):
    before = s.bookmarks.to_text()
    winchester = s.bookmarks.lists[0].bookmarks[0]
    s.run("bookmark.manager_open")
    s.run("bookmark.manager_rename", index=0, text="Forts")
    s.run("bookmark.manager_new", text="Forts 2")
    s.run("bookmark.manager_on", index=1, on=False)
    s.run("bookmark.manager_zoom", index=1, low=0, high=50000)
    s.run("bookmark.manager_move", index=0, by=1)
    s.run("bookmark.list_open", index=1)
    s.run("bookmark.list_delete", list=1, index=0)
    s.run("bookmark.list_delete_confirm")
    s.run("bookmark.list_copy", list=1, index=0, target=0)
    s.run("bookmark.list_ok")
    s.run("bookmark.manager_delete", index=0)
    s.run("bookmark.manager_delete_confirm")
    r = s.run("bookmark.manager_cancel")
    assert r.bookmarks is None and not r.panel_stale   # nothing written, nothing told
    assert s.bookmarks.to_text() == before
    assert s.bookmarks.lists[0].bookmarks[0] is winchester   # the same bookmark, so the current one still is


def test_the_managers_ok_keeps_every_change_and_writes_them_once(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.manager_rename", index=0, text="Forts")
    s.run("bookmark.list_open", index=0)
    s.run("bookmark.list_move_to", list=0, index=0, target=2)
    s.run("bookmark.list_ok")
    assert ok(s) == ["Forts", "Holidays", "Empty"]
    assert names(s, 2) == ["Winchester"]


def test_ok_with_no_change_writes_nothing(s):
    s.run("bookmark.manager_open")
    assert s.run("bookmark.manager_ok").bookmarks is None


def test_the_list_dialogs_cancel_drops_only_its_own_changes(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.manager_rename", index=1, text="Trips")
    s.run("bookmark.list_open", index=0)
    s.run("bookmark.list_move", list=0, index=0, by=1)
    s.run("bookmark.list_copy", list=0, index=0, target=1)
    s.run("bookmark.list_delete", list=0, index=2)
    s.run("bookmark.list_delete_confirm")
    r = s.run("bookmark.list_cancel")
    assert r.bookmarks is None
    assert names(s, 0) == ["Winchester", "Alpha", "Corfe"] and names(s, 1) == ["Rome"]
    assert s.bookmarks.lists[1].name == "Trips"   # the manager's change stays, for its own OK or Cancel
    assert ok(s) == ["Castles", "Trips", "Empty"]


def test_the_list_dialogs_ok_keeps_its_changes_for_the_manager(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.list_open", index=0)
    s.run("bookmark.list_move", list=0, index=0, by=1)
    r = s.run("bookmark.list_ok")
    assert r.bookmarks is None   # not written yet: the manager's OK does that
    assert names(s, 0) == ["Alpha", "Winchester", "Corfe"]
    s.run("bookmark.manager_cancel")   # and the manager's Cancel drops them too
    assert names(s, 0) == ["Winchester", "Alpha", "Corfe"]


def test_the_list_dialog_from_the_tools_menu_saves_on_its_own_ok(s):
    s.run("bookmark.list_open")
    s.run("bookmark.list_move", list=0, index=0, by=1)
    r = s.run("bookmark.list_ok")
    assert r.bookmarks is not None and names(s, 0) == ["Alpha", "Winchester", "Corfe"]
    s.run("bookmark.list_open")
    s.run("bookmark.list_move", list=0, index=0, by=1)
    assert s.run("bookmark.list_cancel").bookmarks is None
    assert names(s, 0) == ["Alpha", "Winchester", "Corfe"]


def test_save_to_a_file_writes_at_once_while_changes_are_held(s):
    s.run("bookmark.manager_open")
    s.run("bookmark.manager_rename", index=0, text="Forts")
    s.run("bookmark.manager_save_file", index=0)
    r = s.run("bookmark.manager_save_chosen", index=0)
    assert r.save_file["name"].startswith("Forts") and r.bookmarks is None   # the file, not your bookmarks
