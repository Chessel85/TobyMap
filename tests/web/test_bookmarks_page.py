"""The bookmarks file in the web version (P4-T8a; USR-1, USR-5, DP209, DP219, architecture 6.11): in the
browser's private storage under a key of its own, read at start, set aside when damaged, and left alone
by Reset all settings."""
import json

import pytest

pytest.importorskip("playwright")

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}
SETTINGS = json.dumps({"settings": {"values": {}, "keys": {}}, "state": KENT})
DAMAGED = '{"type": "FeatureCollection", "feat'


def bookmarks_text():
    from mapcore import bookmarks as bm

    b = bm.Bookmarks()
    b.add(0, "Rome", 41.9, 12.5, feature="Rome", note="Visited 2019")
    b.add(b.new_list("Castles"), "Bodiam", 51.0023, 0.5436, feature="Bodiam Castle")
    return b.to_text()


def open_with(page, site_url, bookmarks):
    script = f"localStorage.setItem('tobymap', {json.dumps(SETTINGS)});"
    if bookmarks is not None:
        script += f"localStorage.setItem('tobymap-bookmarks', {json.dumps(bookmarks)});"
    page.add_init_script(f"if (!sessionStorage.getItem('seeded')) {{ {script} sessionStorage.setItem('seeded', '1'); }}")
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{site_url}/index.html")
    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)", timeout=120_000)
    assert page.evaluate("window.tobymap.error") is None
    return page


def stored(page, key):
    return page.evaluate(f"localStorage.getItem({json.dumps(key)})")


def test_the_bookmarks_are_read_at_start_and_not_written_again(page, site_url):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    assert stored(app, "tobymap-bookmarks") == text
    assert stored(app, "tobymap-bookmarks-damaged") is None
    assert "could not be read" not in app.get_attribute("#map", "aria-label")


def test_with_no_bookmarks_nothing_is_written(page, site_url):
    app = open_with(page, site_url, None)
    assert stored(app, "tobymap-bookmarks") is None


def test_a_damaged_bookmarks_file_is_kept_aside_and_said(page, site_url):
    from mapcore.describe import say

    app = open_with(page, site_url, DAMAGED)
    assert stored(app, "tobymap-bookmarks-damaged") == DAMAGED
    assert stored(app, "tobymap-bookmarks") is None
    assert app.get_attribute("#map", "aria-label").endswith(say("bookmarks.damaged"))


def test_reset_all_settings_leaves_the_bookmarks(page, site_url):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    app.keyboard.press("Shift+A")   # a setting changed, so the reset has something to put back
    app.keyboard.press("Control+,")   # Reset all settings is a button in Settings, after Cancel (the PO, 30 November 2026)
    app.wait_for_function("document.getElementById('settings').open")
    app.click("#settings-reset")
    app.wait_for_function("document.getElementById('messagebox').open")
    app.focus("#messagebox-ok")
    app.keyboard.press("Enter")
    app.wait_for_function("!document.getElementById('messagebox').open")
    app.wait_for_function("document.activeElement.id === 'map'")
    app.keyboard.press("A")   # reset, so from Normal, the first preset, A goes to Detailed (P4-T17af: no "All settings are reset")
    app.wait_for_function("window.tobymap.announcements.some(a => a.text.startsWith('Detailed.'))")
    assert stored(app, "tobymap-bookmarks") == text


# The bookmark dialog (P4-T8b; USR-1, DP219, ACC-7). Written, not yet run: a world build was using the memory.

def open_dialog(app):
    app.focus("#map")
    app.keyboard.press("Control+Enter")
    app.wait_for_function("document.getElementById('bookmarkdialog').open "
                          "&& document.activeElement.id === 'bookmark-name'")


def test_ctrl_enter_on_the_map_opens_the_bookmark_dialog_in_tab_order(page, site_url):
    app = open_with(page, site_url, None)
    open_dialog(app)
    assert app.input_value("#bookmark-name")
    assert app.get_attribute("#bookmark-feature", "readonly") is not None
    assert app.get_attribute("#bookmark-coordinates", "readonly") is not None
    order = []
    for _ in range(7):
        order.append(app.evaluate("document.activeElement.id"))
        app.keyboard.press("Tab")
    assert order == ["bookmark-name", "bookmark-feature", "bookmark-coordinates", "bookmark-list",
                     "bookmark-new-list", "bookmark-ok", "bookmark-cancel"]
    app.click("#bookmark-cancel")
    assert stored(app, "tobymap-bookmarks") is None


def test_ok_keeps_a_bookmark_and_a_second_is_numbered(page, site_url):
    app = open_with(page, site_url, None)
    open_dialog(app)
    name = app.input_value("#bookmark-name")
    app.click("#bookmark-ok")
    app.wait_for_function("!document.getElementById('bookmarkdialog').open")
    first = json.loads(stored(app, "tobymap-bookmarks"))
    assert [f["properties"]["name"] for f in first["features"]] == [name]
    open_dialog(app)
    assert app.input_value("#bookmark-name") == f"{name}_1"
    app.click("#bookmark-cancel")


def test_new_list_is_chosen_and_ok_bookmarks_into_it(page, site_url):
    app = open_with(page, site_url, None)
    open_dialog(app)
    app.click("#bookmark-new-list")
    app.fill("#bookmark-new-name", "Castles")
    app.click("#bookmark-new-ok")
    app.wait_for_function("document.activeElement.id === 'bookmark-list'")
    assert app.evaluate("document.getElementById('bookmark-list').selectedIndex") == 1
    app.click("#bookmark-ok")
    app.wait_for_function("!document.getElementById('bookmarkdialog').open")
    file = json.loads(stored(app, "tobymap-bookmarks"))
    assert [l["name"] for l in file["tobymap"]["lists"]] == ["Bookmarks", "Castles"]
    assert file["features"][0]["properties"]["list"] == "Castles"


# A bookmark as the current feature (P4-T8d; USR-1, DP219 point 6, ACC-7). Written, not yet run: a world build was
# using the memory. Delete asks in the message box, and Cancel keeps it; a text box and Details keep Ctrl+C and Delete.

def castles_text():
    from mapcore import bookmarks as bm

    b = bm.Bookmarks()
    b.lists[0].name = "Castles"
    b.add(0, "Alpha", 51.2, 1.3, feature="Kent")
    return b.to_text()


def make_current(app):
    """Shift+8, open the Castles list, down to Alpha, and Enter: Alpha is the current feature."""
    app.keyboard.press("Shift+Digit8")
    app.wait_for_function("document.activeElement.dataset.id === 'group:bookmarks'"
                          " && document.activeElement.getAttribute('aria-expanded') === 'true'")
    app.evaluate("document.querySelector('[data-id=\"heading:bookmarks:0\"]').focus()")
    app.keyboard.press("ArrowRight")
    app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.dataset.id === 'bookmark:0:0'")
    app.keyboard.press("Enter")   # the focus goes back to the list's heading (P4-T17u)
    app.wait_for_function("document.activeElement.dataset.id === 'heading:bookmarks:0'")


def watch_keys(app):
    """A listener after the page's own: whether the page took the last key from the browser, and where it went."""
    app.evaluate("document.addEventListener('keydown', (e) => { window.lastKeyTaken = e.defaultPrevented;"
                 " window.lastKeyAt = e.target.id || e.target.dataset.id || e.target.tagName; })")


def key_taken(app):
    """Whether the page took the last key, and the element it reached, so a failure says where it went (P4-T17bm)."""
    return app.evaluate("[window.lastKeyTaken, window.lastKeyAt]")


def test_delete_asks_and_cancel_keeps_it(page, site_url):
    text = castles_text()
    app = open_with(page, site_url, text)
    make_current(app)
    app.keyboard.press("Delete")
    app.wait_for_function("document.getElementById('messagebox').open")
    assert app.text_content("#messagebox-text") == "Delete the bookmark Alpha from Castles?"
    assert app.text_content("#messagebox-ok") == "Delete"
    assert app.evaluate("document.activeElement.id") == "messagebox-cancel"   # Cancel first
    app.click("#messagebox-cancel")
    app.wait_for_function("!document.getElementById('messagebox').open")
    assert stored(app, "tobymap-bookmarks") == text


def test_delete_after_asking_writes_the_file(page, site_url):
    app = open_with(page, site_url, castles_text())
    make_current(app)
    app.keyboard.press("Delete")
    app.wait_for_function("document.getElementById('messagebox').open")
    app.click("#messagebox-ok")
    app.wait_for_function("!document.getElementById('messagebox').open")
    app.wait_for_function("!localStorage.getItem('tobymap-bookmarks').includes('Alpha')")


def test_ctrl_c_in_the_search_box_and_in_details_is_left_to_the_browser(page, site_url):
    app = open_with(page, site_url, castles_text())
    make_current(app)
    watch_keys(app)
    app.keyboard.press("Control+f")
    app.wait_for_function("document.activeElement.id === 'search-field'")
    app.keyboard.type("Kent")
    app.keyboard.press("Control+a")
    app.keyboard.press("Control+c")
    assert app.evaluate("window.lastKeyTaken") is False
    app.keyboard.press("Delete")   # Delete edits the text, and asks nothing
    assert app.evaluate("window.lastKeyTaken") is False
    assert app.input_value("#search-field") == ""
    assert not app.evaluate("document.getElementById('messagebox').open")
    # The dialog's close event hands the focus back a moment after it closes, and could take it from Details after
    # the test had put it there, so Ctrl+C went elsewhere (P4-T17bm: CI on 6 December 2026). This listener is added
    # after the page's own, so once it has run the focus has been handed back.
    app.evaluate("window.searchClosed = false; document.getElementById('searchdialog')"
                 ".addEventListener('close', () => { window.searchClosed = true; }, { once: true })")
    app.click("#search-cancel")
    app.wait_for_function("window.searchClosed")
    app.focus("#details")
    app.wait_for_function("document.activeElement.id === 'details'")
    app.keyboard.press("Control+c")
    assert key_taken(app) == [False, "details"]
    app.focus("#map")
    app.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    app.keyboard.press("Control+c")
    assert app.evaluate("window.lastKeyTaken") is True   # on the map, Ctrl+C copies the bookmark


# The bookmark manager and the bookmark list dialog (P4-T8e; USR-3, ACC-7, DP219 point 7). Written, not yet run: a
# world build was using the memory.

def open_manager(app, text=None):
    app.focus("#map")
    app.keyboard.press("Control+Shift+B")
    app.wait_for_function("document.getElementById('bookmarkmanagerdialog').open "
                          "&& document.activeElement.closest('#bm-list')")


def test_ctrl_shift_b_opens_the_manager_with_its_buttons_in_tab_order(page, site_url):
    app = open_with(page, site_url, bookmarks_text())
    open_manager(app)
    order = []
    for _ in range(13):
        order.append(app.evaluate("document.activeElement.closest('#bm-list') ? 'bm-list' : document.activeElement.id"))
        app.keyboard.press("Tab")
    assert order == ["bm-list", "bm-route", "bm-open", "bm-new", "bm-rename", "bm-up", "bm-down", "bm-delete", "bm-zoom", "bm-save",
                     "bm-open-file", "bm-ok", "bm-cancel"]
    # The manager opens on the first list (P4-T17w), so it can go down but not up; Tab still reaches the unavailable
    # button. Each button but OK and Cancel has an Alt key.
    assert app.get_attribute("#bm-up", "aria-disabled") == "true"
    assert app.get_attribute("#bm-down", "aria-disabled") == "false"
    assert app.get_attribute("#bm-open-file", "aria-keyshortcuts") == "Alt+L"
    assert app.inner_text("#bm-open-file") == "Load a file"
    assert app.evaluate("document.getElementById('bm-help')") is None   # it opens saying only its title
    app.click("#bm-cancel")
    app.wait_for_function("!document.getElementById('bookmarkmanagerdialog').open")


def test_a_lists_view_range_has_the_layers_lists_and_is_set(page, site_url):
    """P6-T110: Minimum view goes up from the smallest, Maximum view down from the largest."""
    app = open_with(page, site_url, bookmarks_text())
    open_manager(app)
    app.click("#bm-zoom")
    lowest, highest = (app.locator(f"#{n} option").all_text_contents() for n in ("bm-zoom-min", "bm-zoom-max"))
    assert lowest[:2] == ["No limit", "200 metres"] and highest[:2] == ["No limit", "20,000 kilometres"]
    assert app.get_attribute("#bm-zoom-min", "aria-label") == "Minimum view"
    assert app.get_attribute("#bm-zoom-max", "aria-label") == "Maximum view"
    app.select_option("#bm-zoom-max", label="100 kilometres")
    app.click("#bm-zoom-ok")
    app.wait_for_function("document.querySelector('#bm-list [aria-selected=true]')?.textContent.includes('view up to 100 kilometres')")


def test_the_route_check_box_marks_the_chosen_list_and_ok_writes_it(page, site_url):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    open_manager(app)
    assert app.inner_text("label:has(#bm-route)").strip() == "Route: the order of its bookmarks matters"
    app.click("#bm-route")
    app.wait_for_function("document.getElementById('bm-route').checked "
                          "&& document.querySelector('#bm-list [aria-selected=true]').textContent.includes('route')")
    assert stored(app, "tobymap-bookmarks") == text   # held until OK
    app.click("#bm-ok")
    app.wait_for_function("localStorage.getItem('tobymap-bookmarks') !== " + json.dumps(text))
    assert json.loads(stored(app, "tobymap-bookmarks"))["tobymap"]["lists"][0]["route"] is True


def test_space_switches_a_list_off_and_the_file_is_written_by_ok(page, site_url):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    open_manager(app)
    app.keyboard.press("ArrowDown")
    app.keyboard.press("Space")
    app.wait_for_function("document.querySelectorAll('#bm-list [aria-checked=false]').length === 1")
    assert stored(app, "tobymap-bookmarks") == text   # held until OK (P4-T17w)
    app.click("#bm-ok")
    app.wait_for_function("localStorage.getItem('tobymap-bookmarks') !== " + json.dumps(text))
    assert json.loads(stored(app, "tobymap-bookmarks"))["tobymap"]["lists"][1]["on"] is False


def test_escape_in_the_manager_drops_the_changes(page, site_url):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    open_manager(app)
    app.keyboard.press("Space")
    app.wait_for_function("document.querySelectorAll('#bm-list [aria-checked=false]').length === 1")
    app.keyboard.press("Escape")
    app.wait_for_function("!document.getElementById('bookmarkmanagerdialog').open")
    open_manager(app)
    assert app.evaluate("document.querySelectorAll('#bm-list [aria-checked=false]').length") == 0
    assert stored(app, "tobymap-bookmarks") == text
    app.click("#bm-cancel")


def test_new_list_and_delete_asks_first(page, site_url):
    app = open_with(page, site_url, bookmarks_text())
    open_manager(app)
    app.click("#bm-new")
    app.fill("#bm-name", "Forts")
    app.click("#bm-name-ok")
    app.wait_for_function("document.activeElement.closest('#bm-list')")
    assert app.evaluate("document.querySelectorAll('#bm-list [role=option]').length") == 3
    app.click("#bm-delete")
    app.wait_for_function("document.getElementById('messagebox').open")
    assert "Delete the list Forts?" in app.inner_text("#messagebox-text")
    assert app.evaluate("document.activeElement.id") == "messagebox-cancel"
    app.click("#messagebox-cancel")
    assert app.evaluate("document.querySelectorAll('#bm-list [role=option]').length") == 3
    app.click("#bm-delete")
    app.click("#messagebox-ok")
    app.wait_for_function("!document.getElementById('messagebox').open")
    app.wait_for_function("document.querySelectorAll('#bm-list [role=option]').length === 2")
    app.click("#bm-ok")
    app.wait_for_function("JSON.parse(localStorage.getItem('tobymap-bookmarks')).tobymap.lists.length === 2")


def test_open_list_opens_the_list_dialog_and_move_down_is_kept(page, site_url):
    app = open_with(page, site_url, bookmarks_text())
    open_manager(app)
    app.click("#bm-open")
    app.wait_for_function("document.getElementById('bookmarklistdialog').open")
    order = []
    for _ in range(9):
        order.append(app.evaluate("document.activeElement.closest('#bl-list') ? 'bl-list' : document.activeElement.id"))
        app.keyboard.press("Tab")
    assert order == ["bl-list", "bl-up", "bl-down", "bl-target", "bl-copy", "bl-move", "bl-delete", "bl-ok",
                     "bl-cancel"]
    assert [app.get_attribute(f"#{i}", "aria-keyshortcuts") for i in ("bl-target", "bl-copy", "bl-move", "bl-delete")] \
        == ["Alt+O", "Alt+C", "Alt+M", "Alt+T"]
    app.click("#bl-ok")
    app.wait_for_function("!document.getElementById('bookmarklistdialog').open "
                          "&& document.getElementById('bookmarkmanagerdialog').open")
    app.click("#bm-cancel")


def test_after_copy_the_focus_stays_on_its_button_and_after_move_it_goes_to_the_next_bookmark(page, site_url):
    """P5-T13ad, checklist 14.8 and 14.9: after "Copied ..." the screen reader read the bookmark again, as the list
    was made afresh and the focus put back on it. After Copy the focus stays on the button; after Move it goes to
    the bookmark after the one moved."""
    from mapcore import bookmarks as bm

    b = bm.Bookmarks()
    b.add(0, "Rome", 41.9, 12.5)
    b.add(0, "Paris", 48.85, 2.35)
    b.new_list("Castles")
    app = open_with(page, site_url, b.to_text())
    open_manager(app)
    app.click("#bm-open")
    app.wait_for_function("document.getElementById('bookmarklistdialog').open")
    app.focus("#bl-copy")
    app.keyboard.press("Enter")
    app.wait_for_function("window.tobymap.announcements.some(a => a.text.startsWith('Copied Rome'))")
    app.wait_for_timeout(300)
    assert app.evaluate("document.activeElement.id") == "bl-copy"
    app.focus("#bl-move")
    app.keyboard.press("Enter")
    app.wait_for_function("window.tobymap.announcements.some(a => a.text.startsWith('Moved Rome'))")
    app.wait_for_function("document.activeElement.closest('#bl-list') !== null")
    assert app.evaluate("document.activeElement.textContent") == "Paris"
    app.click("#bl-cancel")
    app.wait_for_function("!document.getElementById('bookmarklistdialog').open")
    app.click("#bm-cancel")


# The measure start (P4-T9a; USR-4). Written, not yet run.

def test_ctrl_shift_m_on_the_map_is_taken_and_says_measuring_from_here(page, site_url):
    app = open_with(page, site_url, bookmarks_text())
    app.evaluate("document.addEventListener('keydown', (e) => { window.lastKeyTaken = e.defaultPrevented; })")
    app.focus("#map")
    app.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    app.keyboard.press("Control+Shift+M")
    assert app.evaluate("window.lastKeyTaken") is True
    app.wait_for_function("window.tobymap.announcements.some(a => a.text.startsWith('Measuring from '))")


# Bookmark files (P4-T9d; USR-5, DP217, DP219): the browser's download and file chooser ---------------------

def marks(b, li):
    return [(m.name, m.note, round(m.lat, 6), round(m.lon, 6)) for m in b.lists[li].bookmarks]


def save_chosen(app, row, expect):
    """Save to a file ("Select", with Save), the core's four lines, the line chosen with Enter: the download."""
    app.click("#bm-save")
    app.wait_for_selector("#history-list")
    for _ in range(row):
        app.keyboard.press("ArrowDown")
    with app.expect_download() as download:
        app.keyboard.press("Enter")
    app.wait_for_function("!document.getElementById('dialog').open")
    return download.value


@pytest.mark.parametrize("row, name, kind", [(0, "Castles.geojson", "geojson"), (1, "Castles.gpx", "gpx")])
def test_a_list_downloaded_on_the_web_is_the_cores_text_and_opens_through_the_core_the_same(
        page, site_url, row, name, kind, tmp_path):
    from mapcore import bookmark_files, bookmarks as bm

    text = bookmarks_text()
    app = open_with(page, site_url, text)
    open_manager(app)
    app.keyboard.press("ArrowDown")   # Castles: the manager opens on the first list (P4-T17w)
    download = save_chosen(app, row, kind)
    assert download.suggested_filename == name
    path = tmp_path / name
    download.save_as(str(path))
    saved = path.read_bytes().decode("utf-8")
    b = bm.Bookmarks.from_text(text)
    assert saved == bookmark_files.file_text(b, 1, kind)
    # the focus is back on the list (moved after the dialog closes, so waited for, as Chromium on CI is slower)
    app.wait_for_function("document.activeElement && document.activeElement.closest('#bm-list') !== null",
                          timeout=5000)
    opened = bookmark_files.read(saved, name)
    assert marks(b, 1) == [(m.name, m.note, round(m.lat, 6), round(m.lon, 6)) for m in opened.lists[0].bookmarks]
    app.click("#bm-cancel")


def test_a_file_saved_by_the_desktop_path_opens_on_the_web_with_the_same_names_notes_and_order(
        page, site_url, tmp_path):
    from mapcore import bookmark_files, bookmarks as bm

    text = bookmarks_text()
    b = bm.Bookmarks.from_text(text)
    for kind, name in (("geojson", "Bookmarks.geojson"), ("gpx", "Bookmarks.gpx")):
        path = tmp_path / name
        path.write_bytes(bookmark_files.file_text(b, 0, kind).encode("utf-8"))   # as the desktop writes it
        app = open_with(page, site_url, text)
        open_manager(app)
        with app.expect_file_chooser() as chooser:
            app.click("#bm-open-file")
        chooser.value.set_files(str(path))
        app.wait_for_function("document.querySelectorAll('#bm-list [role=option]').length === 3")
        assert app.evaluate("document.activeElement.closest('#bm-list') !== null")
        app.click("#bm-ok")   # held until OK (P4-T17w)
        app.wait_for_function("!document.getElementById('bookmarkmanagerdialog').open")
        app.wait_for_function("JSON.parse(localStorage.getItem('tobymap-bookmarks')).tobymap.lists.length === 3")
        after = bm.Bookmarks.from_text(stored(app, "tobymap-bookmarks"))
        assert after.lists[-1].name == "Bookmarks 2"
        assert marks(after, len(after.lists) - 1) == marks(b, 0)
        page.evaluate("sessionStorage.clear()")


def test_a_file_that_is_not_a_bookmark_file_changes_nothing(page, site_url, tmp_path):
    text = bookmarks_text()
    app = open_with(page, site_url, text)
    open_manager(app)
    path = tmp_path / "x.gpx"
    path.write_text("not a bookmark file", encoding="utf-8")
    with app.expect_file_chooser() as chooser:
        app.click("#bm-open-file")
    chooser.value.set_files(str(path))
    app.wait_for_function("document.activeElement.closest('#bm-list') !== null")
    assert stored(app, "tobymap-bookmarks") == text
    assert app.evaluate("document.querySelectorAll('#bm-list [role=option]').length") == 2
