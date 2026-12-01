"""The desktop's problem log (P4-T17b): errors nobody handled, and the window's thread busy too long.

Errors: sys.excepthook (which PySide6 also calls for an error in a slot or an event handler) and
threading.excepthook write an entry, then hand the error on as before. Busy: a timer on the window's
thread ticks once a second; a watch thread, which never touches the window's thread, notices when
the ticks stop for more than BUSY_S seconds and writes where that thread is busy, once per wait.
The entries themselves are made by the core (mapcore.crashlog), so the web writes the same.
"""
from __future__ import annotations

import sys
import threading
import time

from mapcore import crashlog

BUSY_S = 5.0     # the window's thread busy for longer than this is written down
TICK_MS = 1000   # how often the window's thread says it is free
CHECK_S = 1.0    # how often the watch looks

_current: "ProblemWatch | None" = None


def report_caught(what: str = "Error caught, the program carried on") -> None:
    """For an error a shell catches on purpose so the program carries on: it is still written down."""
    watch = _current
    if watch is not None:
        watch.write(what, crashlog.error_text(*sys.exc_info()), threading.current_thread().name)


class ProblemWatch:
    """session() gives the session in use (it can change), log is a crashlog.ProblemLog."""

    def __init__(self, log, session, busy_s: float = BUSY_S, check_s: float = CHECK_S,
                 main_thread: threading.Thread | None = None):
        self.log = log
        self.session = session
        self.busy_s = busy_s
        self.check_s = check_s
        self.main = main_thread or threading.main_thread()
        self._tick = time.monotonic()
        self._told_for: float | None = None   # the tick a wait was written for, so each wait is written once
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._timer = None
        self._before = None
        self._pass_on = True

    def write(self, kind: str, detail: str, thread: str | None = None) -> None:
        try:
            session = self.session()
        except Exception:
            session = None
        self.log.add(crashlog.entry(kind, detail, session, thread))

    # Errors ---------------------------------------------------------------------------------------

    def install_hooks(self, pass_on: bool = True) -> None:
        """pass_on: the error is then handed to the hooks there before, which print it. The tests say no."""
        global _current
        self._before = (sys.excepthook, threading.excepthook)
        self._pass_on = pass_on
        sys.excepthook = self._error
        threading.excepthook = self._thread_error
        _current = self

    def _error(self, exc_type, exc, tb) -> None:
        if not issubclass(exc_type, KeyboardInterrupt):
            self.write("Error", crashlog.error_text(exc_type, exc, tb), threading.current_thread().name)
        if self._pass_on:
            self._before[0](exc_type, exc, tb)

    def _thread_error(self, args) -> None:
        if args.exc_type is not SystemExit:
            name = args.thread.name if args.thread is not None else None
            self.write("Error", crashlog.error_text(args.exc_type, args.exc_value, args.exc_traceback), name)
        if self._pass_on:
            self._before[1](args)

    # The window's thread busy -----------------------------------------------------------------------

    def tick(self) -> None:
        """Called on the window's thread: it is free."""
        self._tick = time.monotonic()

    def start_watch(self, timer: bool = True) -> None:
        """Start the watch. timer=True makes the Qt timer that ticks; the tests call tick() themselves."""
        self.tick()
        if timer:
            from PySide6.QtCore import QTimer

            self._timer = QTimer()
            self._timer.timeout.connect(self.tick)
            self._timer.start(TICK_MS)
        self._thread = threading.Thread(target=self._watch, name="problem watch", daemon=True)
        self._thread.start()

    def _watch(self) -> None:
        looked = time.monotonic()
        while not self._stop.wait(self.check_s):
            now = time.monotonic()
            if now - looked > self.check_s + self.busy_s:   # the watch itself was held up, as when the computer
                self.tick()                                 # sleeps: that is not the window's thread busy
            looked = now
            tick = self._tick
            if now - tick > self.busy_s and self._told_for != tick:
                self._told_for = tick
                frame = sys._current_frames().get(self.main.ident)
                where = crashlog.stack_text(frame) if frame is not None else "(the window's thread was not found)"
                self.write(f"The window's thread busy for more than {self.busy_s:g} seconds", where, self.main.name)

    def stop(self) -> None:
        global _current
        self._stop.set()
        if self._timer is not None:
            self._timer.stop()
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self._before is not None:
            sys.excepthook, threading.excepthook = self._before
            self._before = None
        if _current is self:
            _current = None


def start(session, folder=None) -> ProblemWatch:
    """The desktop's error hooks, writing into problems.log in the settings folder. The busy watch is started
    by start_watch() once the window is made, as opening the packs can itself take more than BUSY_S."""
    from desktop import storage

    watch = ProblemWatch(crashlog.ProblemLog(storage.problems_file(folder)), session)
    watch.install_hooks()
    return watch
