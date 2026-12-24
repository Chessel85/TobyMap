"""Driving in the web version (P5-T6d; NAV-14, ANN-3, architecture 7.7), in Chromium and Firefox.

Every answer from the worker says when the next move of a drive is due. The page asks for each move then, when the
worker is free and only one at a time, so a slow move never piles up behind another and a key is never kept waiting
behind a queue of moves.
"""
import pytest

from tests.web.test_shell_page import open_app, said, wait_said

pytest.importorskip("playwright")


def _ticks(app):
    return app.evaluate("window.tobymap.earcons.filter(e => e === 'tick').length")


def _start(app):
    n = len(said(app))
    app.keyboard.press("Control+ArrowUp")
    wait_said(app, n + 1)
    assert said(app)[n] == "Driving north, 10 steps a second."


def _stop(app):
    """Up stops the drive. Returns how long the stop took to be said, in milliseconds."""
    app.evaluate("""() => { window.stopAt = performance.now(); const a = window.tobymap.announcements, push = a.push.bind(a);
        a.push = (x) => { if (x.text.startsWith('Stopped') && window.stoppedAt === undefined) window.stoppedAt = performance.now();
                          return push(x); }; }""")
    app.keyboard.press("ArrowUp")
    app.wait_for_function("window.stoppedAt !== undefined", timeout=10_000)
    return app.evaluate("window.stoppedAt - window.stopAt")


def test_ctrl_up_drives_until_up_stops_it(page, site_url):
    app = open_app(page, site_url, values={"drive_speed": 10})
    _start(app)
    began = app.evaluate("performance.now()")
    app.wait_for_function("window.tobymap.earcons.filter(e => e === 'tick').length >= 5", timeout=10_000)
    took = app.evaluate("performance.now()") - began
    assert 400 < took < 2000, took                     # five moves at 10 a second: about half a second
    _stop(app)
    moves = app.evaluate("window.tobymap.drives")
    app.wait_for_timeout(500)                          # no move is asked for after the stop
    assert app.evaluate("window.tobymap.drives") == moves
    assert app.evaluate("window.tobymap.error") is None


def test_alt_page_up_and_down_change_the_speed_while_driving(page, site_url):
    """The browsers keep Ctrl+Page Up and Ctrl+Page Down for their tabs (docs/plan/p5-t0e-keys.md)."""
    app = open_app(page, site_url, values={"drive_speed": 10})
    _start(app)
    n = len(said(app))
    app.keyboard.press("Alt+PageUp")
    app.wait_for_function(f"window.tobymap.announcements.some((a, i) => i >= {n} && a.text === '15 steps a second.')",
                          timeout=10_000)
    app.keyboard.press("Alt+PageDown")
    app.wait_for_function(f"window.tobymap.announcements.some((a, i) => i >= {n} && a.text === '10 steps a second.')",
                          timeout=10_000)
    _stop(app)


def test_the_hum_plays_while_driving_rises_with_the_speed_and_stops(page, site_url):
    """P5-T6f, NAV-14: the core's hum is looped while driving, at a higher pitch at once after Alt+Page Up."""
    app = open_app(page, site_url, values={"drive_speed": 10})
    assert not app.evaluate("window.tobymap.hum.playing")
    _start(app)
    app.wait_for_function("window.tobymap.hum.playing", timeout=10_000)
    pitch = app.evaluate("window.tobymap.hum.pitch")
    app.keyboard.press("Alt+PageUp")
    app.wait_for_function(f"window.tobymap.hum.pitch > {pitch}", timeout=10_000)
    _stop(app)
    app.wait_for_function("!window.tobymap.hum.playing", timeout=10_000)
    assert app.evaluate("window.tobymap.hum.starts") <= 1   # one loop, its pitch changed, never started again
    # Stopping falls in pitch as it fades over half a second (P5-T13z), from the pitch it had at 15 steps a second.
    stop = app.evaluate("window.tobymap.hum.stops.at(-1)")
    assert stop["seconds"] == 0.5 and 0 < stop["pitch"] < pitch
    # Every sound goes out through the limiter, so nothing is cut off flat (P5-T13v).
    assert app.evaluate("window.tobymap.limiter()") == {"threshold": -1, "ratio": 20}
    assert app.evaluate("window.tobymap.error") is None


# Every message the page sends the worker, in order: the kind of each, and "key" when Up is pressed.
MESSAGES = """window.messages = [];
    const Own = window.Worker;
    window.Worker = class extends Own {
      postMessage(message, ...rest) {
        window.messages.push(message.commands ? message.commands.map(([name]) => name).join(" ") : message.type);
        return super.postMessage(message, ...rest);
      }
    };
    document.addEventListener("keydown", (e) => { if (e.key === "ArrowUp" && !e.ctrlKey) window.messages.push("key"); }, true);"""


def test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting(page, site_url):
    """Every drawing takes 200 ms longer, so none is finished before the next of 20 moves a second is due. Each move is
    asked for only when the one before has been made, and goes between the drawing's steps; and Up is the next thing
    sent, not behind a queue of moves. Said in order and not in time, so a busy machine changes nothing (P6-T62): the
    moves go between steps of 20 ms, so a quick machine does make all 20 a second."""
    page.add_init_script(MESSAGES)
    app = open_app(page, site_url, values={"drive_speed": 20}, query="?slowdraw=200")
    # At each move asked for, how many of those before it have not been made: their click has not come.
    app.evaluate("""() => { let asked = window.tobymap.drives; window.notMade = [];
        Object.defineProperty(window.tobymap, "drives", { get: () => asked, set: (n) => {
          window.notMade.push(n - 1 - window.tobymap.earcons.filter(e => e === "tick").length); asked = n; } }); }""")
    n = len(said(app))
    app.keyboard.press("Control+ArrowUp")
    wait_said(app, n + 1)
    paints = app.evaluate("window.messages.length = 0; window.tobymap.paints")
    app.wait_for_function(f"window.tobymap.drives >= 30 && window.tobymap.paints > {paints}", timeout=60_000)
    _stop(app)
    assert max(app.evaluate("window.notMade")) <= 0
    sent = app.evaluate("window.messages")
    # The slow drawing is made in many steps, so a move or a key waits for one step and not for all of it.
    assert sent.count("scene_more") > sent.count("painted") + 5, sent   # made in one, they would be the same
    # Up's own command is sent before any more drawing or driving; one move already asked for may follow, and does nothing.
    after = sent[sent.index("key") + 1:]
    command = next(i for i, name in enumerate(after) if "." in name)
    assert not {"drive_step", "scene_more"} & set(after[:command]) and after.count("drive_step") <= 1, after
    assert app.evaluate("window.tobymap.error") is None
