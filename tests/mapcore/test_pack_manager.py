"""The pack manager and the world pack's offer at the first start (P4-T6d; PCK-2, PCK-4, PCK-5, ACC-7).
The catalogue's text is handed in, as a shell does: the core never touches the network."""
import json

import pytest

from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}
SHA = "a" * 64


def entry(name, version="2026.11.1", size=552_000_000, **change):
    raw = {"name": name, "version": version, "date": "2026-11-20", "size": size, "sha256": SHA,
           "url_desktop": f"https://example.org/{name}.pack", "url_web": f"https://example.org/w/{name}.pack",
           "app_versions": {"from": "0.1.0"}}
    raw.update(change)
    return raw


def text(*entries):
    return json.dumps({"format": 1, "packs": list(entries)})


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    yield s
    s.store.close()


@pytest.fixture
def bare():
    s = MapSession(packs=[], saved_state=dict(HAMPSHIRE))
    s.start()
    return s


def said(r) -> str:
    return " ".join(a["text"] for a in r.announcements)


def test_ctrl_shift_p_opens_the_pack_manager_from_the_tools_menu():
    # P was the pack manager until P6-T10b (DP314): P is now where you are within an area.
    assert registry.default_key("packs.manager_open") == "Ctrl+Shift+P"
    assert registry.by_name("packs.manager_open").menu == "Tools"
    assert keymaps.resolve(None, "desktop", "windows")["packs.manager_open"] == "Ctrl+Shift+P"
    assert keymaps.resolve(None, "desktop", "mac")["packs.manager_open"] == "Shift+Cmd+P"


def test_the_dialog_lists_installed_packs_until_the_catalogue_comes(s):
    d = s.run("packs.manager_open").dialog
    assert d["kind"] == "pack_manager" and d["title"] == "Pack manager"
    assert d["words"]["close"] == "Close"
    assert [w for w in ("install", "update", "remove") if w not in d["words"]] == []
    assert d["catalogue_urls"]["desktop"].startswith("https://github.com/Chessel85/TobyMap/releases/download/")
    # Browsers cannot read GitHub Releases, so the web version reads a copy on Hugging Face (PCK-4, P6-T111).
    assert d["catalogue_urls"]["web"] == "https://huggingface.co/datasets/Chessel85/TobyMap/resolve/main/catalogue.json"
    (item,) = d["lines"]["items"]
    assert item["remove"] and not item["install"] and not item["update"]


def test_each_line_has_name_size_date_and_state_and_the_buttons_follow_the_state(s):
    version = s.store.packs[0].manifest["version"]
    name = s.store.packs[0].manifest["name"]
    s.run("packs.manager_open")
    r = s.run("packs.manager_listing", text=text(
        entry("world", title="World"), entry(name, version="9999.1.1", size=1_500_001, title="Local"),
        entry("extra", version="2026.11.1", size=2_000_000)))
    items = r.pack_manager["items"]
    by = {i["name"]: i for i in items}
    assert by["world"]["label"] == "World, 552 megabytes, 2026-11-20, not installed"
    assert by["world"]["install"] and not by["world"]["update"] and not by["world"]["remove"]
    assert by[name]["label"] == "Local, 2 megabytes, 2026-11-20, update available"
    assert by[name]["update"] and by[name]["remove"] and not by[name]["install"]
    assert version != "9999.1.1"


def test_an_installed_pack_that_is_current_can_only_be_removed(s):
    p = s.store.packs[0]
    s.run("packs.manager_open")
    r = s.run("packs.manager_listing", text=text(entry(p.manifest["name"], version=p.manifest["version"])))
    (item,) = r.pack_manager["items"]
    assert item["state"] == "installed" and item["label"].endswith("installed")
    assert item["remove"] and not item["install"] and not item["update"]


def test_a_pack_in_use_that_the_catalogue_does_not_list_is_still_shown_and_removable(s):
    s.run("packs.manager_open")
    r = s.run("packs.manager_listing", text=text(entry("world")))
    names = [i["name"] for i in r.pack_manager["items"]]
    assert names == ["world", s.store.packs[0].manifest["name"]]
    assert r.pack_manager["items"][1]["remove"]


def test_an_unreadable_catalogue_is_said_and_installed_packs_are_shown(s):
    s.run("packs.manager_open")
    r = s.run("packs.manager_listing", failed=True)
    assert "could not be read" in said(r) and "Only the packs you have installed" in said(r)
    assert len(r.pack_manager["items"]) == 1
    r = s.run("packs.manager_listing", text="not json")
    assert "could not be read" in said(r) and len(r.pack_manager["items"]) == 1
    r = s.run("packs.manager_listing", unset=True)
    assert "no list of packs for this version yet" in said(r)


def test_install_hands_the_entry_to_the_shell(bare):
    bare.run("packs.manager_open")
    r = bare.run("packs.manager_listing", text=text(entry("world", title="World")))
    r = bare.run("packs.manager_install", index=0)
    assert r.install["update"] is False and r.install["entry"]["name"] == "world"
    assert not r.announcements


def test_an_incompatible_pack_is_refused_with_a_clear_message(bare):
    bare.run("packs.manager_open")
    bare.run("packs.manager_listing", text=text(entry("old", title="Old map", app_versions={"from": "99999.0.0"})))
    r = bare.run("packs.manager_install", index=0)
    assert r.install is None
    assert said(r).startswith("Old map needs TobyMap 99999.0.0 or later") and "was not downloaded" in said(r)
    bare.run("packs.manager_listing", text=text(entry("gone", title="Gone", app_versions={"from": "0.1.0", "before": "0.1.1"})))
    r = bare.run("packs.manager_install", index=0)
    assert r.install is None and "was made for versions of TobyMap before 0.1.1" in said(r)


def test_buttons_that_cannot_act_say_why(s):
    p = s.store.packs[0]
    s.run("packs.manager_open")
    s.run("packs.manager_listing", text=text(entry(p.manifest["name"], version=p.manifest["version"]), entry("world")))
    assert "already installed" in said(s.run("packs.manager_install", index=0))
    assert "has no update" in said(s.run("packs.manager_update", index=0))
    assert "nothing to remove" in said(s.run("packs.manager_remove", index=1))
    assert "Choose a pack" in said(s.run("packs.manager_install", index=9))


def test_update_hands_the_entry_with_update_set(s):
    name = s.store.packs[0].manifest["name"]
    s.run("packs.manager_open")
    s.run("packs.manager_listing", text=text(entry(name, version="9999.1.1")))
    r = s.run("packs.manager_update", index=0)
    assert r.install == {"entry": r.install["entry"], "update": True}


def test_remove_asks_then_takes_the_pack_out_of_use_and_names_its_file(s):
    file = s.store.packs[0].name
    s.run("packs.manager_open")
    d = s.run("packs.manager_remove", index=0).dialog
    assert d["kind"] == "confirm" and d["cancel"] == "Cancel" and d["submit"] == "packs.manager_remove_confirm"
    assert s.store.packs   # nothing changes until it is answered
    r = s.run(d["submit"])
    assert r.remove_files == [file]
    assert not s.store.packs
    assert r.pack_manager["items"] == [] and r.pack_manager["none"].startswith("No packs are installed")
    assert said(r).endswith("is removed.")


def test_after_removing_one_pack_the_buttons_still_act_on_the_list_shown(test_pack, test_region_pack):
    """P6-T113: removing a pack makes the session afresh, and the next button said "Choose a pack first."."""
    s = MapSession(packs=[test_pack, test_region_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    s.run("packs.manager_open")
    names = [p.manifest["name"] for p in s.store.packs]
    s.run("packs.manager_listing", text=text(*(entry(n, version="2026.1.1") for n in names)))
    d = s.run("packs.manager_remove", index=1).dialog
    r = s.run(d["submit"])
    assert [i["remove"] for i in r.pack_manager["items"]] == [True, False]
    assert s.run("packs.manager_install", index=1).install["entry"]["name"] == names[1]   # the removed one, again
    d = s.run("packs.manager_remove", index=0).dialog                                      # and the other one
    assert d is not None and d["kind"] == "confirm"
    s.run(d["submit"])
    assert not s.store.packs


def test_first_run_offers_the_world_pack_with_its_size(bare):
    assert bare.start().world_offer["catalogue_urls"]["desktop"].startswith("https:")
    r = bare.run("packs.first_run", text=text(entry("world", size=552_000_001)))
    d = r.dialog
    assert d["kind"] == "confirm" and d["ok"] == "Download" and d["cancel"] == "Not now"
    assert "553 megabytes" in d["text"] and "world pack" in d["text"]
    r = bare.run(d["submit"])
    assert r.install["entry"]["name"] == "world" and r.install["update"] is False


def test_first_run_with_the_world_pack_installed_offers_nothing(s, monkeypatch):
    monkeypatch.setattr("mapcore.pack_manager.WORLD", s.store.packs[0].manifest["name"])
    assert s.start().world_offer is None
    r = s.run("packs.first_run", text=text(entry("world")))
    assert r.dialog is None and not r.announcements


def test_a_session_with_a_pack_not_named_world_is_still_offered_the_world(s):
    assert s.start().world_offer


def test_first_run_without_a_readable_catalogue_says_how_to_get_one(bare):
    r = bare.run("packs.first_run", failed=True)
    assert r.dialog is None and "list of packs could not be read" in said(r) and "press Ctrl+Shift+P" in said(r)
    r = bare.run("packs.first_run", unset=True)
    assert "no list of packs for this version yet" in said(r)
    r = bare.run("packs.first_run", text=text(entry("other")))
    assert "does not include it" in said(r)


def test_first_run_does_not_offer_a_world_pack_this_version_cannot_use(bare):
    r = bare.run("packs.first_run", text=text(entry("world", title="World", app_versions={"from": "99999.0.0"})))
    assert r.dialog is None and "needs TobyMap 99999.0.0" in said(r)


# A newer pack, offered once at start (P4-T6e) ------------------------------------------------------------

def test_a_newer_pack_is_offered_at_start_with_its_version_and_size(s):
    name = s.store.packs[0].manifest["name"]
    assert s.start().update_check["catalogue_urls"]["desktop"].startswith("https:")
    r = s.run("packs.update_offer", text=text(entry(name, version="9999.1.1", size=1_500_001, title="Local")))
    d = r.dialog
    assert d["kind"] == "confirm" and d["ok"] == "Update" and d["cancel"] == "Not now"
    assert "version 9999.1.1" in d["text"] and "2 megabytes" in d["text"] and "Local" in d["text"]
    r = s.run(d["submit"])
    assert r.install["update"] is True and r.install["entry"]["name"] == name


def test_the_offer_is_not_repeated_after_not_now_but_is_for_a_newer_version(s):
    name = s.store.packs[0].manifest["name"]
    assert s.run("packs.update_offer", text=text(entry(name, version="9999.1.1"))).dialog
    # Not now runs nothing; the version is kept in the saved state, so a new session does not offer it again.
    saved = s.save()
    assert saved["state"]["packs_declined"] == {name: "9999.1.1"}
    assert s.run("packs.update_offer", text=text(entry(name, version="9999.1.1"))).dialog is None
    assert s.run("packs.update_offer", text=text(entry(name, version="9999.2.1"))).dialog is not None


def test_the_declined_version_survives_a_new_session(test_pack):
    first = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    first.start()
    name = first.store.packs[0].manifest["name"]
    first.run("packs.update_offer", text=text(entry(name, version="9999.1.1")))
    saved = first.save()["state"]
    first.store.close()
    second = MapSession(packs=[test_pack], saved_state=saved)
    second.start()
    assert second.run("packs.update_offer", text=text(entry(name, version="9999.1.1"))).dialog is None
    second.store.close()


def test_nothing_is_offered_for_an_incompatible_or_current_pack_or_an_unreadable_catalogue(s):
    p = s.store.packs[0]
    name = p.manifest["name"]
    r = s.run("packs.update_offer", text=text(entry(name, version="9999.1.1", app_versions={"from": "99999.0.0"})))
    assert r.dialog is None and not r.announcements
    assert s.run("packs.update_offer", text=text(entry(name, version=p.manifest["version"]))).dialog is None
    for bad in ("", "not json"):
        r = s.run("packs.update_offer", text=bad)
        assert r.dialog is None and not r.announcements
    assert s.save()["state"]["packs_declined"] == {}


# Cancel and resume (P4-T6f, PCK-5) ------------------------------------------------------------------------------

def test_a_pack_downloading_can_be_cancelled_and_nothing_else(bare):
    from mapcore.packs import install
    from mapcore.packs.catalogue import Entry

    d = bare.run("packs.manager_open").dialog
    assert d["words"]["cancel"] == "Cancel download" and d["commands"]["cancel"] == "packs.manager_cancel"
    assert registry.by_name("packs.manager_cancel").pointer
    world = entry("world", title="World", size=1000)
    r = bare.run("packs.manager_listing", text=text(world, entry("extra", size=1000)), downloading=["world"])
    first, second = r.pack_manager["items"]
    assert first["label"] == "World, 1 megabytes, 2026-11-20, downloading"
    assert first["cancel"] and not first["install"] and not first["update"] and not first["remove"]
    assert not second["cancel"] and second["install"]
    assert "extra is not downloading, so there is nothing to cancel" in said(bare.run("packs.manager_cancel", index=1))
    r = bare.run("packs.manager_cancel", index=0)
    assert r.cancel_download == "world"
    assert said(r) == install.cancelled(Entry.from_dict(world))
    r = bare.run("packs.manager_listing", downloading=[], parts={
        "world": {"record": install.part_record(Entry.from_dict(world)), "size": 456}})
    first = r.pack_manager["items"][0]
    assert first["label"] == "World, 1 megabytes, 2026-11-20, not installed, 45 percent downloaded"
    assert first["install"] and not first["cancel"] and first["held"] == 456
    r = bare.run("packs.manager_install", index=0)
    assert r.install["entry"]["name"] == "world"


def test_a_part_from_another_version_is_not_shown_as_downloaded(bare):
    from mapcore.packs import install
    from mapcore.packs.catalogue import Entry

    old = Entry.from_dict(entry("world", version="2026.10.1", size=1000))
    bare.run("packs.manager_open")
    r = bare.run("packs.manager_listing", text=text(entry("world", size=1000)),
                 parts={"world": {"record": install.part_record(old), "size": 456}})
    assert r.pack_manager["items"][0]["label"].endswith("not installed") and r.pack_manager["items"][0]["held"] == 0


# The packs folder and its free space (P4-T6g, PCK-4, AD-18) ----------------------------------------

def test_the_desktop_says_the_packs_folder_and_its_free_space(bare):
    bare.run("packs.manager_open")
    r = bare.run("packs.manager_listing", free=12_345_000_000, folder="D:/Maps", unset=True)
    assert r.pack_manager["space"] == "Packs folder: D:/Maps. 12.3 gigabytes free."
    r = bare.run("packs.manager_listing", free=250_999_999)
    assert r.pack_manager["space"] == "Packs folder: D:/Maps. 250 megabytes free."
    r = bare.run("packs.manager_listing", free=None)
    assert r.pack_manager["space"] == "Packs folder: D:/Maps. The free space is not known."


def test_the_browser_says_the_space_left_and_has_no_move():
    s = MapSession(platform="browser", packs=[], saved_state=dict(HAMPSHIRE))
    s.start()
    d = s.run("packs.manager_open").dialog
    assert d["can_move"] is False
    r = s.run("packs.manager_listing", free=3_000_000_000, unset=True)
    assert r.pack_manager["space"] == "Space left in this browser: 3.0 gigabytes."
    said_ = said(s.run("packs.manager_move", folder="x"))
    assert said_ == "The packs are kept in this browser, so there is no folder to move."


def test_the_desktop_can_move_and_the_core_checks_the_folder(bare):
    assert bare.run("packs.manager_open").dialog["can_move"] is True
    assert registry.by_name("packs.manager_move").pointer
    ok = bare.run("packs.manager_move", folder="E:/New", free=5_000_000_000, need=900_000_000)
    assert ok.move_packs == {"folder": "E:/New"} and not ok.announcements
    r = bare.run("packs.manager_move", folder="E:/New", free=400_000_000, need=900_000_000)
    assert r.move_packs is None
    assert said(r) == "E:/New has 400 megabytes free, and the packs need 900 megabytes, so nothing was moved. Choose a folder with more room."
    for code, start in (("same", "is the packs folder already"), ("inside", "is inside the packs folder"),
                        ("unwritable", "cannot write to"), ("clash", "already holds a pack"),
                        ("busy", "A pack is downloading")):
        r = bare.run("packs.manager_move", folder="E:/New", problem=code)
        assert r.move_packs is None and start in said(r)


def test_the_core_says_the_move_is_done_or_undone(bare):
    assert said(bare.run("packs.manager_moved", folder="E:/New", ok=True)) == "The packs are now in E:/New."
    assert bare.run("packs.manager_listing", unset=True).pack_manager["space"].startswith("Packs folder: E:/New.")
    assert "back where they were" in said(bare.run("packs.manager_moved", folder="E:/New", ok=False))


def test_the_browser_says_whether_it_will_keep_the_packs():
    """P6-T118: after the space left; nothing when the browser does not say."""
    s = MapSession(platform="browser", packs=[], saved_state=dict(HAMPSHIRE))
    s.start()
    s.run("packs.manager_open")
    r = s.run("packs.manager_listing", free=3_000_000_000, kept=True, unset=True)
    assert r.pack_manager["space"] == ("Space left in this browser: 3.0 gigabytes. This browser will keep your packs, "
                                       "even if the computer runs short of space.")
    r = s.run("packs.manager_listing", free=3_000_000_000, kept=False, unset=True)
    assert r.pack_manager["space"].endswith(" This browser may delete your packs if the computer runs short of space.")
    r = s.run("packs.manager_listing", free=3_000_000_000, kept=None, unset=True)
    assert r.pack_manager["space"] == "Space left in this browser: 3.0 gigabytes."
