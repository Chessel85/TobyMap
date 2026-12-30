"""Shape mode in the browser, in Chromium and Firefox (P6-T26c; TCH-5, ACC-7): Ctrl+I enters it, its keys reach
the core in place of the map's, the Information panel shows its groups and hides with H, the scan's sweep reaches
the player (P6-T27c), it fills the screen (P6-T67), and Ctrl+I leaves it."""
import pytest

from tests.web.test_shell_page import open_app, region, said

pytest.importorskip("playwright")

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}


def wait_for(app, text_start, timeout=60_000):
    app.wait_for_function(
        f"window.tobymap.announcements.some(a => a.text.startsWith({text_start!r}))", timeout=timeout)


def wait_for_part(app, text, timeout=60_000):
    app.wait_for_function(
        f"window.tobymap.announcements.some(a => a.text.includes({text!r}))", timeout=timeout)


def test_shape_mode_in_the_browser(page, site_url):
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    shown = "getComputedStyle(document.getElementById('%s')).display !== 'none'"
    assert app.evaluate(shown % "menubar") and app.evaluate(shown % "controls")
    app.keyboard.press("Control+i")
    wait_for(app, "Shape mode: ")
    # No menu bar, status line or buttons, and the browser asked to fill the screen (P6-T67).
    assert not app.evaluate(shown % "menubar") and not app.evaluate(shown % "controls")
    assert app.evaluate("document.title").startswith("Shape mode: ")
    assert app.evaluate("document.fullscreenElement === document.documentElement")
    # The panel shows shape mode's groups once the measures are worked out.
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    # No Details in shape mode (P6-T66): Tab goes between the map and the panel alone.
    assert app.evaluate("getComputedStyle(document.getElementById('details')).display") == "none"
    app.keyboard.press("Tab")
    assert region(app) == "panel"
    assert app.evaluate("document.activeElement.textContent").startswith("Showing ")
    app.keyboard.press("Tab")
    assert region(app) == "map"
    app.keyboard.press("PageDown")   # shape mode's zoom, not the map's
    wait_for_part(app, "Position 2 across and 2 down in grid 3 by 3.")   # after the scale
    app.keyboard.press("h")
    wait_for(app, "Information panel hidden.")
    assert app.evaluate("document.getElementById('side').hidden")
    app.keyboard.press("h")
    wait_for(app, "Information panel shown.")
    assert not app.evaluate("document.getElementById('side').hidden")
    # The scan (P6-T27): Down plays the top row's sweep; another key stops it.
    app.keyboard.press("ArrowDown")
    app.wait_for_function("window.tobymap.sweeps.length && window.tobymap.sweeps.at(-1) >= 32")
    app.keyboard.press("1")
    app.wait_for_function("window.tobymap.sweeps.at(-1) === 0")
    app.keyboard.press("Control+i")
    wait_for(app, "Left shape mode.")
    app.wait_for_function("!document.fullscreenElement && document.title === 'TobyMap'")
    assert app.evaluate(shown % "menubar") and app.evaluate(shown % "controls")
    assert region(app) == "map"
    assert "Left shape mode." in said(app)
    assert app.evaluate("getComputedStyle(document.getElementById('details')).display") != "none"


def test_the_colours_dialog_in_the_browser(page, site_url):
    # P6-T28 (VIS-2): T opens shape mode's colours with OK and Cancel; OK keeps them; V turns the view.
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("t")
    app.wait_for_function("document.getElementById('inputdialog').open")
    assert app.evaluate("document.getElementById('fields-shape_colour').value") == "yellow"
    app.fill("#fields-shape_brightness", "80")
    app.click("#fields-ok")
    app.wait_for_function("!document.getElementById('inputdialog').open")
    app.focus("#map")
    app.keyboard.press("v")
    wait_for(app, "View turned so the long side lies across: ")
    # P6-T76: O opens the edge's thickness, a choice from 0 to 5; the colours are under a heading in the View group.
    app.keyboard.press("o")
    app.wait_for_function("document.getElementById('inputdialog').open")
    app.select_option("#fields-shape_edge_thickness", "4")
    app.click("#fields-ok")
    app.wait_for_function("document.getElementById('map').getAttribute('aria-label') === 'Edge thickness: 4.'",
                          timeout=15_000)   # said as the map's name, as the focus comes back to it
    app.keyboard.press("Shift+4")
    app.wait_for_function("document.activeElement.textContent.startsWith('View')")
    for _ in range(3):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Colours and brightness')")
    app.keyboard.press("ArrowRight")
    app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Foreground colour: yellow')")


def test_a_drive_in_the_browser(page, site_url):
    # P6-T37: driving chosen in the Listen group; Space starts the drive, its beacons play, and Space stops it (P6-T53).
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(4):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Driving')")
    app.keyboard.press("Enter")
    wait_for(app, "Driving. Space starts and stops, and Ctrl+Space pauses.")
    app.focus("#map")
    app.keyboard.press("Space")
    app.wait_for_function("window.tobymap.tones.starts === 1 && window.tobymap.tones.playing[0] === 'beacon_north'")
    pitch = app.evaluate("window.tobymap.tones.pitch.beacon_north")
    app.wait_for_function(f"window.tobymap.tones.pitch.beacon_north !== {pitch}")   # it glides as the edge bends
    app.keyboard.press("Space")
    wait_for(app, "Stopped.")
    app.wait_for_function("window.tobymap.tones.playing.length === 0")
    assert app.evaluate("window.tobymap.tones.starts") == 1   # one loop, never started again


def test_tracing_the_edge_in_the_browser(page, site_url):
    # P6-T51: one tone goes on round the edge, gliding, and ends by itself; Ctrl+Space pauses it, and Space stops it (P6-T52).
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(3):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Tracing the edge')")
    app.keyboard.press("Enter")
    wait_for(app, "Tracing the edge. Space starts and stops")
    app.focus("#map")
    app.keyboard.press("Space")
    app.wait_for_function("window.tobymap.tones.starts === 1 && window.tobymap.tones.playing[0] === 'trace_edge'")
    pitch = app.evaluate("window.tobymap.tones.pitch.trace_edge")
    app.wait_for_function(f"Math.abs(window.tobymap.tones.pitch.trace_edge - {pitch}) > 0.1")
    app.wait_for_function("window.tobymap.tones.playing.length === 0", timeout=20_000)   # back at the start
    app.keyboard.press("Space")
    app.wait_for_function("window.tobymap.tones.playing.length === 1")
    app.keyboard.press("Control+Space")
    wait_for(app, "Paused.")
    app.keyboard.press("Space")
    app.wait_for_function("window.tobymap.tones.playing.length === 1")
    app.keyboard.press("Space")
    wait_for(app, "Stopped.")
    app.wait_for_function("window.tobymap.tones.playing.length === 0")


def test_steering_after_a_beacon_in_the_browser(page, site_url):
    # P6-T40: Right held steers and its release reaches the core, though Right is another command on the map.
    page.add_init_script("""window.sentToWorker = [];
        const post = Worker.prototype.postMessage;
        Worker.prototype.postMessage = function (m, ...rest) {
            window.sentToWorker.push(m.type === "run" ? m.commands[0][0] : m.type); return post.call(this, m, ...rest); };""")
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(5):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Following a beacon')")
    app.keyboard.press("Enter")
    wait_for(app, "Following a beacon. Space starts and stops, and Ctrl+Space pauses.")
    app.keyboard.press("Space")   # from the Listen group, it goes to the map
    app.wait_for_function("document.activeElement.id === 'map'")
    app.wait_for_function("window.tobymap.tones.playing[0] === 'beacon_follow'")
    app.keyboard.down("ArrowRight")
    app.wait_for_function("window.tobymap.tones.pitch.beacon_follow < 0.75")   # turned away from the beacon
    app.evaluate("window.sentToWorker.length = 0")
    app.keyboard.up("ArrowRight")
    app.wait_for_function("window.sentToWorker.includes('release')")
    app.keyboard.press("Space")
    wait_for(app, "Stopped.")


def _wait_or_tell(app, condition):
    """Wait for a condition; if it does not come, fail with what the page was doing (P6-T62)."""
    from playwright.sync_api import TimeoutError as TooLong

    try:
        app.wait_for_function(condition, timeout=5000)
    except TooLong:
        pytest.fail(f"{condition} did not come. " + str(app.evaluate("""() => ({
            placed: window.tobymap.placed.map(p => p.sound).join(" "), sweeps: window.tobymap.sweeps.length,
            focus: document.activeElement.id || document.activeElement.textContent, error: window.tobymap.error,
            said: window.tobymap.announcements.slice(-5).map(a => a.text),
            bump: performance.getEntriesByType("resource").filter(e => e.name.endsWith("bump.wav"))
                .map(e => [e.startTime, e.duration, e.transferSize]), now: performance.now() })""")))


def test_roaming_in_the_browser(page, site_url):
    # P6-T45: roaming chosen in the Listen group; an arrow and the number pad's 9 each play one sound.
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(2):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Roaming')")
    app.keyboard.press("Enter")
    wait_for(app, "Roaming. The arrow keys")
    app.focus("#map")
    before = app.evaluate("window.tobymap.sweeps.length")
    app.keyboard.press("ArrowRight")
    app.wait_for_function(f"window.tobymap.sweeps.length === {before + 1}")
    # Playwright's number pad has Num Lock off, so the digit is sent as a browser sends it with Num Lock on.
    app.evaluate("""document.activeElement.dispatchEvent(new KeyboardEvent("keydown",
        {key: "9", code: "Numpad9", bubbles: true, cancelable: true}))""")
    app.wait_for_function(f"window.tobymap.sweeps.length === {before + 2}")
    assert app.evaluate("window.tobymap.sweeps.slice(-2)") == [1, 1]
    # P6-T47: held, the page's own beat goes on moving, with no repeat from the system, until it is let go.
    app.keyboard.down("ArrowRight")
    app.wait_for_function(f"window.tobymap.sweeps.length >= {before + 6}", timeout=5000)
    app.keyboard.up("ArrowRight")
    app.wait_for_timeout(500)
    stopped = app.evaluate("window.tobymap.sweeps.length")
    app.wait_for_timeout(500)
    assert app.evaluate("window.tobymap.sweeps.length") == stopped
    # P6-T46: P says the grid position; and the pulsing sound, chosen in the group, goes on by itself until Space.
    app.keyboard.press("p")
    wait_for(app, "1 across, 1 down in grid 1 by 1.")
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(7):
        app.keyboard.press("ArrowDown")
    app.wait_for_function("document.activeElement.textContent.startsWith('Sound: a beep for each move')")
    app.keyboard.press("Enter")
    app.wait_for_selector("dialog[open] select")
    app.select_option("dialog[open] select", "pulse")
    app.keyboard.press("Enter")
    wait_for(app, "Sound: pulses, faster near an edge.")
    # The focus comes back to the item just after the words: without this wait, a slow browser took it from the map again.
    app.wait_for_function("document.activeElement.textContent.startsWith('Sound: pulses')")
    app.focus("#map")
    app.keyboard.press("ArrowRight")
    count = "window.tobymap.placed.filter((p) => p.sound.startsWith('scan_')).length"
    was = app.evaluate(count)
    app.wait_for_function(f"{count} >= {was} + 4", timeout=5000)
    blocked = "window.tobymap.placed.filter((p) => p.sound === 'blocked').length"
    app.keyboard.press("Control+Home")
    app.keyboard.press("ArrowUp")   # the top: the blocked sound once, and the pulses go on (P6-T49)
    _wait_or_tell(app, f"{blocked} === 1")
    was = app.evaluate(count)
    app.wait_for_function(f"{count} >= {was} + 3", timeout=5000)
    assert app.evaluate(blocked) == 1
    app.keyboard.press("Space")
    wait_for(app, "Stopped.")
    was = app.evaluate(count)
    app.wait_for_timeout(1200)
    assert app.evaluate(count) == was


# The browser's "close" event of a box, given to the page 300 ms late, as on a busy page.
LATE_CLOSE = """const add = HTMLDialogElement.prototype.addEventListener;
    HTMLDialogElement.prototype.addEventListener = function (type, run, ...rest) {
      const late = (e) => { const target = e.target; setTimeout(() => { run({ target }); window.lateCloses = (window.lateCloses || 0) + 1; }, 300); };
      return add.call(this, type, type === "close" ? late : run, ...rest); };"""


def test_going_to_the_map_as_a_box_closes_is_not_undone(page, site_url):
    # P6-T62: the page puts the focus back when the box's close event comes. Late, it took the focus from the map again,
    # so the next keys went to the Information panel.
    page.add_init_script(LATE_CLOSE)
    app = open_app(page, site_url, state=KENT)
    app.focus("#map")
    app.keyboard.press("Control+i")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of '))", timeout=60_000)
    app.keyboard.press("Shift+2")
    app.wait_for_function("document.activeElement.textContent.startsWith('Listen')")
    for _ in range(2):
        app.keyboard.press("ArrowDown")
    app.keyboard.press("Enter")
    wait_for(app, "Roaming. The arrow keys")
    for _ in range(4):
        app.keyboard.press("ArrowDown")
    for closes, moved in ((1, True), (2, False)):
        app.wait_for_function("document.activeElement.textContent.startsWith('What you hear')")
        app.keyboard.press("Enter")
        app.wait_for_selector("dialog[open] select")
        app.click("#fields-cancel")
        app.wait_for_function("!document.querySelector('dialog[open]')")
        if moved:
            app.focus("#map")
        app.wait_for_function(f"window.lateCloses === {closes}")
        assert region(app) == ("map" if moved else "panel")
        if moved:
            app.keyboard.press("Tab")   # back to the item: F3 is not a key of shape mode (P6-T67)


def test_a_road_in_shape_mode_in_the_browser(page, network_site_url):
    # P6-T96: a road chosen in Nearby is the current feature, so shape mode shows its shape; its main route is worked
    # out in Pyodide, a row is scanned with nothing but the high and the low tone, and it is traced to its end.
    from tests.web.test_network_page import NEARBY, ROAD, TOWN, _press

    app = open_app(page, network_site_url, state=TOWN)
    app.keyboard.press("Shift+Digit2")
    app.wait_for_function(f"document.activeElement === {NEARBY} && {NEARBY}.getAttribute('aria-expanded') === 'true'"
                          f" && {ROAD} !== undefined", timeout=30_000)
    app.evaluate(f"{ROAD}.focus()")
    app.wait_for_function(f"document.activeElement === {ROAD}")
    assert _press(app, "Enter").startswith("North Avenue. ")
    app.keyboard.press("F2")
    app.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    app.keyboard.press("Control+i")
    wait_for(app, "Shape mode: North Avenue. ")
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Measures of North Avenue'))", timeout=60_000)
    app.wait_for_function("[...document.querySelectorAll('#tree [role=treeitem]')]"
                          ".some(e => e.textContent.startsWith('Along the main route, '))", timeout=60_000)   # P6-T97
    app.keyboard.press("2")
    wait_for_part(app, " along the main route, running ")
    app.keyboard.press("ArrowDown")
    app.wait_for_function("window.tobymap.sweeps.length && window.tobymap.sweeps.at(-1) === 33")   # 33 tones, no clicks
    app.keyboard.press("Control+i")
    wait_for(app, "Left shape mode.")
