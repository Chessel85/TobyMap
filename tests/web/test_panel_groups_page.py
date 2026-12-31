"""The web Information panel with the seven groups (P3-T4a; INF-10, NFR-1, DP135), in Chromium and Firefox:
a group not yet filled can be opened with Right and is filled then; Shift+3 goes to Bordering, filled;
an item under a heading inside a group has aria-level 3."""
import pytest

from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")

SWITZERLAND = {"lat": 46.8, "lon": 8.2, "zoom_m": 100000, "step_m": 1000}
BORDERING = "[...document.querySelectorAll('#tree > [role=treeitem]')].find(g => g.dataset.id === 'group:bordering')"


def test_a_closed_group_opens_with_right_and_is_filled(page, site_url):
    app = open_app(page, site_url, state=SWITZERLAND)
    assert app.evaluate("document.querySelectorAll('#tree > [role=treeitem]').length") == 8
    assert app.evaluate(f"{BORDERING}.getAttribute('aria-label')") == "Bordering Switzerland"
    assert app.evaluate(f"{BORDERING}.getAttribute('aria-expanded')") == "false"
    app.evaluate(f"{BORDERING}.focus()")
    app.keyboard.press("ArrowRight")
    app.wait_for_function(f"{BORDERING}.getAttribute('aria-label') === 'Bordering Switzerland, 5 items, by distance'")
    assert app.evaluate(f"{BORDERING}.querySelectorAll('[role=treeitem]').length") == 5


def test_shift_3_goes_to_bordering_filled(page, site_url):
    app = open_app(page, site_url, state=SWITZERLAND)
    app.keyboard.press("Shift+Digit3")
    # On the group's heading, opened and filled, so its count is heard first (P3-T19c).
    app.wait_for_function("document.getElementById('tree').contains(document.activeElement)"
                          " && document.activeElement.getAttribute('aria-level') === '1'"
                          " && document.activeElement.getAttribute('aria-expanded') === 'true'"
                          " && document.activeElement.querySelectorAll('[role=\"treeitem\"]').length === 5")
    assert app.evaluate("document.activeElement.getAttribute('aria-label')").startswith("Bordering Switzerland, 5 items, by distance")


def test_an_item_under_a_heading_is_level_3(page, site_url):
    """Contains will list types, then their features (P3-T4b): the tree shows any depth, with its level."""
    app = open_app(page, site_url, state=SWITZERLAND)
    levels = app.evaluate("""async () => {
        const { Tree } = await import('./js/tree.js');
        const el = document.createElement('ul');
        el.setAttribute('role', 'tree');
        document.body.appendChild(el);
        const t = new Tree(el, () => {});
        t.fill([{ id: 'contains', label: 'Contains Switzerland, 1 item', filled: true, items: [
            { id: 'heading:regions', label: 'Regions 2', children: [
                { id: 'osm:r1', label: 'Bern' }, { id: 'osm:r2', label: 'Uri' }] }] }]);
        t.focusItem('osm:r2', 'contains');
        const a = document.activeElement;
        return [a.getAttribute('aria-level'), a.textContent,
                a.parentElement.closest('[role=treeitem]').getAttribute('aria-expanded'),
                a.parentElement.closest('[role=treeitem]').getAttribute('aria-level')];
    }""")
    assert levels == ["3", "Uri", "true", "2"]


def test_a_neighbour_opens_with_right_to_the_ends_of_the_shared_border(page, site_url):
    """P3-T24f, DP201: Germany in Bordering can be opened before it has items; the core then lists the ends."""
    app = open_app(page, site_url, state=SWITZERLAND)
    app.keyboard.press("Shift+Digit3")
    app.wait_for_function(f"{BORDERING}.querySelectorAll('[role=treeitem]').length === 5")
    germany = f"[...{BORDERING}.querySelectorAll('[role=treeitem]')].find(i => i.textContent.startsWith('Germany'))"
    assert app.evaluate(f"{germany}.getAttribute('aria-expanded')") == "false"
    app.evaluate(f"{germany}.focus()")
    app.keyboard.press("ArrowRight")
    app.wait_for_function(f"{germany}.querySelectorAll('[role=treeitem]').length > 0")
    ends = app.evaluate(f"[...{germany}.querySelectorAll('[role=treeitem]')].map(i => i.textContent)")
    assert any(e.startswith("End of the border with Germany, where Austria meets it") for e in ends)
    assert app.evaluate(f"{germany}.querySelector('[role=treeitem]').getAttribute('aria-level')") == "3"


def test_shift_8_goes_to_the_bookmarks_group(page, site_url):
    """P4-T8c: Shift+8 is found by its place on the keyboard, as Shift+1 to Shift+7 are; with no bookmark the group
    is empty and its heading says so. Written, not yet run."""
    app = open_app(page, site_url, state=SWITZERLAND)
    app.keyboard.press("Shift+Digit8")
    app.wait_for_function("document.getElementById('tree').contains(document.activeElement)"
                          " && document.activeElement.getAttribute('aria-level') === '1'"
                          " && document.activeElement.dataset.id === 'group:bookmarks'")
    assert app.evaluate("document.activeElement.getAttribute('aria-label')") == "Bookmarks, no items"


def test_an_island_group_is_an_item_though_its_id_starts_as_a_headings_does(page, site_url):
    """Enter on British Isles in Within did nothing: its id, "group:record:british-isles", starts as a heading's does,
    so it was taken for one (P5-T8e, DP251). A heading is known by its level."""
    app = open_app(page, site_url, state=SWITZERLAND)
    chosen = app.evaluate("""async () => {
        const { Tree } = await import('./js/tree.js');
        const el = document.createElement('ul');
        el.setAttribute('role', 'tree');
        document.body.appendChild(el);
        const out = [];
        const t = new Tree(el, (item, group) => out.push([item, group]));
        t.fill([{ id: 'within', label: 'Within, 2 items', filled: true, items: [
            { id: 'osm:r1', label: 'Jersey' }, { id: 'group:record:british-isles', label: 'British Isles' }] }]);
        t.focusItem('group:record:british-isles', 'within');
        t.focusItem(null, 'within', true);
        return out;
    }""")
    assert chosen[0] == ["group:record:british-isles", "within"]   # an item, not a heading
    assert chosen[-1] == [None, "within"]   # the heading is still a heading


def test_clicks_enter_and_the_active_item(page, site_url):
    """P6-T83: a click highlights, a click on the arrow opens and closes, Enter never does; a double click activates, or
    opens an item that only opens; bold is
    the active item alone, and the highlight stays when the focus leaves the panel."""
    app = open_app(page, site_url, state=SWITZERLAND)
    app.keyboard.press("Shift+Digit3")
    app.wait_for_function(f"{BORDERING}.querySelectorAll('[role=treeitem]').length === 5")
    app.evaluate(f"{BORDERING}.focus()")
    app.keyboard.press("Enter")
    app.evaluate(f"{BORDERING}.id = 'bordering-group'")
    for state in ("false", "true"):   # had Enter closed it, the first double click would open it
        app.locator("#bordering-group").dblclick(position={"x": 60, "y": 10})
        app.wait_for_function(f"{BORDERING}.getAttribute('aria-expanded') === '{state}'")
    germany = f"[...{BORDERING}.querySelectorAll('[role=treeitem]')].find(i => i.dataset.id && i.textContent.startsWith('Germany'))"
    app.evaluate(f"{germany}.id = 'germany'")
    row = app.locator("#germany")
    row.click(position={"x": 60, "y": 10})
    assert row.get_attribute("aria-selected") == "true" and row.get_attribute("aria-expanded") == "false"
    assert app.evaluate("getComputedStyle(document.getElementById('germany')).fontWeight") == "400"
    row.click(position={"x": 10, "y": 10})   # its arrow
    assert row.get_attribute("aria-expanded") == "true"
    app.wait_for_function("document.querySelectorAll('#germany [role=treeitem]').length > 1")
    app.keyboard.press("F2")
    app.wait_for_function("document.activeElement.id === 'map'")
    assert app.evaluate("getComputedStyle(document.getElementById('germany')).backgroundColor") == "rgb(184, 205, 240)"
    row.dblclick(position={"x": 60, "y": 10})   # it opens, but is also a place to go
    app.wait_for_function("[...document.querySelectorAll('#tree .bold')].some(i => i.textContent.startsWith('Active, Germany'))")


def test_the_tree_follows_the_core_as_it_opens_and_closes_a_subgroup(page, site_url):
    """P6-T104: a long subgroup lists nothing while closed, tells the core when opened, and closes when told to."""
    app = open_app(page, site_url, state=SWITZERLAND)
    got = app.evaluate("""async () => {
        const { Tree } = await import('./js/tree.js');
        const el = document.createElement('ul');
        el.setAttribute('role', 'tree');
        document.body.appendChild(el);
        const told = [];
        const t = new Tree(el, () => {}, null, null, (id, open, group) => told.push([id, open, group]));
        const fill = (open) => t.fill([{ id: 'contains', label: 'Contained by', filled: true, items: [
            { id: 'heading:regions', label: 'Regions 40', expandable: true, open,
              children: open ? [{ id: 'osm:r1', label: 'Bern' }] : [] }] }]);
        const heading = () => el.querySelector('[data-id="heading:regions"]');
        const state = () => [heading().getAttribute('aria-expanded'), heading().querySelectorAll('[role=treeitem]').length];
        const out = [];
        fill(false); out.push(state());
        t.toggleItem({ group: 'contains', item: 'heading:regions' });
        fill(true); out.push(state());
        fill(false); out.push(state());
        return [out, told];
    }""")
    assert got == [[["false", 0], ["true", 1], ["false", 0]], [["heading:regions", True, "contains"]]]


def test_a_long_subgroup_opens_through_the_core(page, site_url):
    """The page tells the core, which lists it: Contained by's first subgroup, opened with Right."""
    app = open_app(page, site_url, state={"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000})
    app.keyboard.press("Shift+Digit4")
    first = "document.querySelector('#tree [data-id=\"group:contains\"] [role=treeitem]')"
    app.wait_for_function(f"{first} && {first}.hasAttribute('aria-expanded')")
    app.evaluate(f"{first}.focus()")
    app.keyboard.press("ArrowRight")
    app.wait_for_function(f"{first}.getAttribute('aria-expanded') === 'true'")
    app.keyboard.press("Control+KeyS")   # the answer comes from the core, which has it open still
    app.wait_for_function(f"{first}.getAttribute('aria-label').includes('clockwise')")
    assert app.evaluate(f"{first}.getAttribute('aria-expanded')") == "true"
