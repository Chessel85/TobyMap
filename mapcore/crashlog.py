"""The problem log: errors and long waits, with what was being done (P4-T17b, architecture 10.3).

The shells catch the problem (an error nobody handled, or the window's thread busy for longer
than a few seconds) and the core writes the entry, so both shells write the same thing. The
desktop keeps the entries in a file in the settings folder; the web prints them to the
browser's console. Nothing leaves the computer (SCP-1, architecture 10.4).
"""
from __future__ import annotations

import os
import time
import traceback
from pathlib import Path

import mapcore

FILE_NAME = "problems.log"
MAX_BYTES = 256 * 1024          # when the file is larger, it becomes problems.old.log and a new one starts
LAST_COMMANDS = 5


def doing(session) -> str:
    """What was being done: the command still being carried out, the last commands finished and where you
    were. It is read from another thread while the window's thread is busy, so it never fails."""
    if session is None:
        return "No session yet."
    lines = []
    try:
        running = getattr(session, "running", None)
        lines.append(f"Command being carried out: {running}" if running else "No command being carried out.")
        trace = [e for e in list(session.trace) if e.get("command") != "draw"][-LAST_COMMANDS:]
        if trace:
            lines.append("Last commands finished: " + ", ".join(
                f"{e['command']} ({time.strftime('%H:%M:%S', time.localtime(e['at']))})" for e in trace))
        w = session.world
        lines.append(f"Location {w.lat:.5f}, {w.lon:.5f}; zoom {w.zoom_m:g} m; step {w.step_m:g} m")
    except Exception as e:   # the session was half made, or changing under us
        lines.append(f"(what was being done could not be read: {e!r})")
    return "\n".join(lines)


def error_text(exc_type, exc, tb) -> str:
    return "".join(traceback.format_exception(exc_type, exc, tb)).rstrip()


def stack_text(frame) -> str:
    return "".join(traceback.format_stack(frame)).rstrip()


def entry(kind: str, detail: str, session=None, thread: str | None = None, now: float | None = None) -> str:
    """One entry: when, what kind, which thread, what was being done, then the traceback or stack."""
    now = time.time() if now is None else now
    head = f"=== {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))} {kind}"
    head += f" in thread {thread}" if thread else ""
    platform = getattr(session, "platform", "") if session is not None else ""
    return "\n".join([head, f"TobyMap {mapcore.version()} {platform}".rstrip(), doing(session), detail, ""]) + "\n"


class ProblemLog:
    """The file the entries are added to, kept below MAX_BYTES by moving the full file aside."""

    def __init__(self, path, max_bytes: int = MAX_BYTES):
        self.path = Path(path)
        self.max_bytes = max_bytes

    def add(self, text: str) -> None:
        """Add an entry. A log that cannot be written never stops the program."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() and self.path.stat().st_size + len(text) > self.max_bytes:
                os.replace(self.path, self.path.with_name(self.path.stem + ".old" + self.path.suffix))
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
