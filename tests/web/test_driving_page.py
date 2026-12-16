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


def test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting(page, site_url):
    """Every drawing takes 200 ms longer, so the worker cannot keep up with 20 moves a second. The moves come as the
    worker is free, each asked for once and made once, and Up is answered within a move and a drawing, not behind a
    queue of them."""
    app = open_app(page, site_url, values={"drive_speed": 20}, query="?slowdraw=200")
    n = len(said(app))
    app.keyboard.press("Control+ArrowUp")
    wait_said(app, n + 1)
    app.wait_for_timeout(2000)
    asked, ticks = app.evaluate("window.tobymap.drives"), _ticks(app)
    assert asked < 40, asked                           # fewer than the 40 due: none were queued
    assert ticks >= asked - 1, (asked, ticks)          # each move asked for was made, but the one still out
    assert _stop(app) < 1000
    assert app.evaluate("window.tobymap.error") is None
