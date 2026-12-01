"""Starting the desktop application."""
from __future__ import annotations

import argparse
import sys
import time


def main(argv: list[str] | None = None) -> int:
    started = time.perf_counter()
    parser = argparse.ArgumentParser(prog="desktop")
    parser.add_argument("--pack", help="a pack file, or a folder of packs, to use instead of your packs folder")
    parser.add_argument("--out", help="with --self-test, write the result to this file (the program has no console)")
    parser.add_argument("--at", metavar="LAT,LON",
                        help="start at this place, such as 43.08,-79.08, instead of the last place (for testing)")
    parser.add_argument("--self-test", action="store_true",
                        help="open the packs, announce where you are, print it and exit (the installer's check)")
    args, rest = parser.parse_known_args(argv if argv is not None else sys.argv[1:])

    from PySide6.QtWidgets import QApplication

    from desktop import storage
    from desktop.window import MainWindow

    app = QApplication.instance() or QApplication([sys.argv[0], *rest])
    app.setApplicationName("TobyMap")
    if args.pack:
        import os

        os.environ[storage.PACK_ENV] = args.pack
    if args.self_test:
        return self_test(args.out)
    from desktop import problem_watch

    window = None
    watch = problem_watch.start(lambda: window.session if window is not None else None)   # P4-T17b
    window = MainWindow(start_at=args.at, offer_world=True, quick_start=True)   # P4-T17r
    window.session.startup_took((time.perf_counter() - started) * 1000)
    # The waiting Windows messages are read just before the window is shown. A first start after
    # an install can take more than 5 seconds without reading them, and Windows then calls the
    # program "not responding". A window that first appears then is answered for by Windows as
    # having no UI Automation, and NVDA hears none of TobyMap's announcements in that run
    # (PO report, 8 Nov 2026; tests/desktop/test_app_start.py).
    app.processEvents()
    window.show()
    watch.start_watch()
    try:
        return app.exec()
    finally:
        watch.stop()


def self_test(out: str | None = None) -> int:
    """Open the packs and ask "where am I", without a window (P1-T14: the installer's self-test).
    The result goes to a file when asked, because the installed program has no console."""
    from desktop import storage
    from desktop.sounds import SOUNDS
    from mapcore.session import MapSession

    lines: list[str] = []
    packs = storage.find_packs()
    code = 0
    if not packs:
        lines.append("No pack found.")
        code = 1
    else:
        from desktop.keys import system

        session = MapSession(platform="desktop", system=system(), packs=packs)
        lines.append(session.start().announcements[0]["text"])
        lines.append(session.run("where.am_i").announcements[0]["text"])
        lines.append("Sounds: " + ", ".join(sorted(p.name for p in SOUNDS.glob("*.wav"))))
    text = "\n".join(lines) + "\n"
    if out:
        from pathlib import Path

        Path(out).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return code
