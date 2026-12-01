"""The desktop's problem log (P4-T17b): errors anywhere, and the window's thread busy too long."""
import threading
import time
from types import SimpleNamespace

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from desktop import problem_watch, storage
from mapcore import crashlog


def _session():
    world = SimpleNamespace(lat=51.06, lon=-1.31, zoom_m=5000, step_m=1000)
    return SimpleNamespace(running="move.north", trace=[{"command": "where.am_i", "at": time.time(), "ms": 1}],
                           world=world, platform="desktop")


def _watch(tmp_path, busy_s=5.0, check_s=1.0):
    log = crashlog.ProblemLog(storage.problems_file(tmp_path))
    watch = problem_watch.ProblemWatch(log, _session, busy_s=busy_s, check_s=check_s)
    watch.install_hooks(pass_on=False)   # pytest-qt's own hook would fail the test
    return watch


def _entries(tmp_path) -> list[str]:
    path = tmp_path / "problems.log"
    return path.read_text(encoding="utf-8").split("=== ")[1:] if path.exists() else []


def test_the_log_is_in_the_settings_folder(tmp_path):
    assert storage.problems_file(tmp_path) == tmp_path / "problems.log"


def test_an_error_in_a_qt_slot_is_written(tmp_path):
    QApplication.instance() or QApplication([])
    watch = _watch(tmp_path)

    def slot_that_fails():
        raise RuntimeError("a slot failed")

    try:
        QTimer.singleShot(0, slot_that_fails)
        deadline = time.monotonic() + 5
        while not _entries(tmp_path) and time.monotonic() < deadline:
            QApplication.processEvents()
    finally:
        watch.stop()
    [entry] = _entries(tmp_path)
    assert "RuntimeError: a slot failed" in entry and "slot_that_fails" in entry
    assert "Command being carried out: move.north" in entry and "where.am_i" in entry
    assert "Location 51.06000, -1.31000" in entry


def test_an_error_in_another_thread_is_written(tmp_path):
    watch = _watch(tmp_path)

    def search():
        raise KeyError("a damaged tile")

    try:
        t = threading.Thread(target=search, name="crossed and passed")
        t.start()
        t.join()
    finally:
        watch.stop()
    [entry] = _entries(tmp_path)
    assert "in thread crossed and passed" in entry and "KeyError: 'a damaged tile'" in entry
    assert "Command being carried out: move.north" in entry


def test_an_error_caught_on_purpose_is_written(tmp_path):
    watch = _watch(tmp_path)
    try:
        try:
            raise OSError("a pack could not be read")
        except OSError:
            problem_watch.report_caught()
    finally:
        watch.stop()
    [entry] = _entries(tmp_path)
    assert "carried on" in entry.splitlines()[0] and "OSError: a pack could not be read" in entry
    problem_watch.report_caught()   # with no watch, nothing happens
    assert len(_entries(tmp_path)) == 1


def test_the_hooks_are_put_back(tmp_path):
    import sys

    before = (sys.excepthook, threading.excepthook)
    _watch(tmp_path).stop()
    assert (sys.excepthook, threading.excepthook) == before


def _busy_main_thread(seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        pass


def test_a_busy_window_thread_is_written_once_with_where_it_is_busy(tmp_path):
    watch = _watch(tmp_path, busy_s=0.2, check_s=0.02)
    watch.start_watch(timer=False)   # this test is the window's thread, and ticks itself
    try:
        _busy_main_thread(0.8)       # one wait, four times the limit: one entry
        watch.tick()
        time.sleep(0.1)
    finally:
        watch.stop()
    [entry] = _entries(tmp_path)
    assert "busy for more than 0.2 seconds" in entry.splitlines()[0]
    assert "_busy_main_thread" in entry and "Command being carried out: move.north" in entry


def test_nothing_is_written_when_all_is_well(tmp_path):
    watch = _watch(tmp_path, busy_s=0.2, check_s=0.02)
    watch.start_watch(timer=False)
    try:
        for _ in range(10):
            watch.tick()
            time.sleep(0.05)
    finally:
        watch.stop()
    assert not (tmp_path / "problems.log").exists()


def test_the_qt_timer_ticks_while_the_window_thread_is_free(tmp_path):
    QApplication.instance() or QApplication([])
    watch = _watch(tmp_path, busy_s=0.5, check_s=0.05)
    problem_watch.TICK_MS, old = 50, problem_watch.TICK_MS
    try:
        watch.start_watch()
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)
    finally:
        problem_watch.TICK_MS = old
        watch.stop()
    assert not (tmp_path / "problems.log").exists()
