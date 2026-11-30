"""Time each part of a tap of Right on the desktop (P4-T16a): the step itself, and the Information panel made once
the keys stop, at several zooms.

    .venv\\Scripts\\python.exe tools\\time_tap.py <packs folder or pack> [--at 50.95,-1.40] [--taps 8]

The window is made off the screen, with no sound or speech. Each zoom is timed with taps back to back, as quick
tapping is, then the panel is made once, as it is half a second after the last tap.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ZOOMS_M = (25000, 10000, 5000, 2500)


def nearest(values, target) -> int:
    return min(range(len(values)), key=lambda i: abs(values[i] - target))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", help="a folder of packs, or one pack file")
    ap.add_argument("--at", default="50.95,-1.40", help="where to start, lat,lon (default: near Southampton)")
    ap.add_argument("--taps", type=int, default=8)
    args = ap.parse_args(argv)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TOBYMAP_PACKS"] = args.packs
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow

    app = QApplication.instance() or QApplication([sys.argv[0]])
    with tempfile.TemporaryDirectory() as folder:
        w = MainWindow(announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=Path(folder),
                       start_at=args.at)
        w.show()
        app.processEvents()
        s = w.session
        for zoom in ZOOMS_M:
            s.world.zoom_index = nearest(s.world.zoom_list, zoom)
            s.world.step_index = nearest(s.world.step_list, zoom / 4)
            taps = []
            for _ in range(args.taps):
                t = time.perf_counter()
                w.handle(s.press("Right", "map"))
                app.processEvents()
                taps.append((time.perf_counter() - t) * 1000)
            t = time.perf_counter()
            w.flush_regions()
            panel_ms = (time.perf_counter() - t) * 1000
            taps.sort()
            print(f"Zoom {s.world.zoom_m:,.0f} metres, step {s.world.step_m:,.0f} metres: a tap took a median of "
                  f"{taps[len(taps) // 2]:.0f} ms, at most {taps[-1]:.0f} ms; the panel once the keys stopped "
                  f"{panel_ms:.0f} ms.", flush=True)
        w.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
