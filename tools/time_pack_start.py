"""What a larger pack means for you: start-up, the first place said, memory and storage (P3-T1a).

    .venv\\Scripts\\python.exe tools\\time_pack_start.py pad <pack> --mb 300 --out <padded.pack>
    .venv\\Scripts\\python.exe tools\\time_pack_start.py desktop <pack> [<pack> ...] [--runs 3] [--json FILE]
    .venv\\Scripts\\python.exe tools\\time_pack_start.py parts <pack or folder> [--runs 2] [--json FILE]
    .venv\\Scripts\\python.exe tools\\time_pack_start.py web <pack> [<pack> ...] [--browser chromium] [--json FILE]
    .venv\\Scripts\\python.exe tools\\time_pack_start.py web <world.pack> <england.pack> --together

pad: a copy of a pack made larger with padding records, which the
application never reads, of the same average size as the pack's own pack
tiles, so the copy has as many records as a real pack of that size would.
The padding is random, so it does not compress, as map shapes hardly do.
Its manifest and every real record are the pack's own, so it opens and
works as the pack does. Used to stand in for the world pack at the size the
trial estimates, before it is built.

desktop: starts the desktop application with each pack, with no window on
the screen and no sound (QT_QPA_PLATFORM=offscreen, stand-in announcer and
sounds), each run in a new process. Measures the time from starting the
process to the window being made, and to the first place being said (the
start, which names the map with the place, read as the window appears); the
memory then; and the memory
after a held key walk of 30 steps, each drawn.

parts: starts the desktop application with a pack, or every pack in a folder open together, as the program starts, with
the real sounds and spatial voice (the sound device is opened, nothing is played) and no window on the screen,
and times each part of the start (P4-T17r): Qt and TobyMap's code imported, each pack opened, the store and
session made, the sound device opened, each feature table read, the first place found, the first place said
(the window shown with the map named), the Information panel and Details made, the first drawing on the
screen and the spatial voice loaded. Each part is said with the thread it ran on. Run it first after the
pack files have not been read for a while, or on fresh copies made with robocopy /J (which bypasses the file
cache), for a cold start; again at once for a warm one.

web: serves the web version with each pack and opens it in Chromium and
Firefox, each with a new, empty profile, so the first visit downloads the
pack into the browser's private storage as it would from the internet (here
from this computer, so far faster). Measures the first visit (download
included), the storage used, and a second visit, when the pack is read from
storage: the time until the map is ready and names the place, and the memory
of the browser's processes. Then a walk of 30 steps east, each drawn, and the
memory again. With --together, the packs are served and opened together, as
the world pack and a regional pack are (P4-T3d), in place of one at a time.

With --long ROUNDS (desktop and web, P4-T7b): in place of the walk of 30 steps, the set walk (SET_WALK), ROUNDS
times over: from Winchester with the step linked to the scale, 240 steps about the city at 500 metres, 320 about
Hampshire at 5 kilometres, 200 over southern England at 25 kilometres, 180 over Europe and Asia at 250 kilometres,
88 round the world at 2,500 kilometres, and 200 at 5 kilometres. Each step is drawn and, on the desktop, the
Information panel made, as with the panel open. The memory is said after each part, so a rise that keeps going
from round to round shows. With two packs, give the folder holding both as the one pack (desktop) or use --together
(web).

The download time at 10 and 50 megabits a second is worked out from the
pack's size, not measured.

Every result is plain lines for a screen reader (DMT-2).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

START_AT = "51.06,-1.31"   # Winchester, in Hampshire: inside the trial pack and the world pack

# The set walk (P4-T7b): parts of (name, [(command, key, presses), ...]). It starts at 5 kilometres, the step linked
# to the scale, so each scale steps a fifth to a tenth of the map's width. The keys are the Windows keys, the same in
# the desktop and the browser.
SET_WALK = [
    ("Winchester at 500 metres", [("step.link", "s", 1), ("zoom.in", "PageDown", 3), ("move.east", "ArrowRight", 60),
                                  ("move.west", "ArrowLeft", 60), ("move.north", "ArrowUp", 60),
                                  ("move.south", "ArrowDown", 60)]),
    ("Hampshire at 5 kilometres", [("zoom.out", "PageUp", 3), ("move.east", "ArrowRight", 80),
                                   ("move.west", "ArrowLeft", 80), ("move.north", "ArrowUp", 80),
                                   ("move.south", "ArrowDown", 80)]),
    ("Southern England at 25 kilometres", [("zoom.out", "PageUp", 2), ("move.north", "ArrowUp", 60),
                                           ("move.south", "ArrowDown", 60), ("move.east", "ArrowRight", 40),
                                           ("move.west", "ArrowLeft", 40)]),
    ("Europe and Asia at 250 kilometres", [("zoom.out", "PageUp", 3), ("move.east", "ArrowRight", 60),
                                           ("move.west", "ArrowLeft", 60), ("move.south", "ArrowDown", 30),
                                           ("move.north", "ArrowUp", 30)]),
    ("Round the world at 2,500 kilometres", [("zoom.out", "PageUp", 3), ("move.east", "ArrowRight", 40),
                                             ("move.west", "ArrowLeft", 40), ("move.north", "ArrowUp", 4),
                                             ("move.south", "ArrowDown", 4)]),
    ("Back at 5 kilometres", [("zoom.in", "PageDown", 8), ("move.east", "ArrowRight", 100),
                                ("move.west", "ArrowLeft", 100)]),
]
UNLINK = ("step.link", "s", 1)   # the step unlinked again at the end of a round; each part goes and comes back, so
# each round starts at Winchester at 5 kilometres


# Padding ------------------------------------------------------------------------

def pad(source: Path, target_mb: float, out: Path) -> dict:
    """A copy of the pack padded to about target_mb megabytes (see the notes above)."""
    from mapcore.packs import pack as packmod

    with packmod.Pack(source, check_app=False) as p:
        directory = dict(p.directory)
        tile_sizes = [v[1] for k, v in directory.items() if k.startswith("tile/")]
        average = max(1024, sum(tile_sizes) // max(1, len(tile_sizes)))
        records = {k: bytes(p.source.read(v[0], v[1])) for k, v in sorted(directory.items(), key=lambda kv: kv[1][0])}
    have = sum(len(b) for b in records.values())
    want = int(target_mb * 1e6) - have
    rng = random.Random(1)
    out.parent.mkdir(parents=True, exist_ok=True)
    new_dir = {}
    with open(out, "wb") as f:
        f.write(bytes(packmod.HEADER_SIZE))
        for k, b in records.items():
            new_dir[k] = [f.tell(), len(b), packmod.check_number(b)]
            f.write(b)
        n = 0
        while want > 0:
            size = min(want, max(256, int(rng.expovariate(1 / average))))
            b = rng.randbytes(size)
            new_dir[f"pad/{n}"] = [f.tell(), size, packmod.check_number(b)]
            f.write(b)
            want -= size
            n += 1
        import zlib

        directory_bytes = zlib.compress(packmod._json({"records": new_dir}), 9)
        offset = f.tell()
        f.write(directory_bytes)
        head = packmod._HEADER.pack(packmod.MAGIC, packmod.FORMAT, 0, 0, offset, len(directory_bytes),
                                    packmod.check_number(directory_bytes), 0)
        head = head[:-4] + struct.pack("<I", packmod.check_number(head[:-4]))
        f.seek(0)
        f.write(head)
    packmod.write_checksum(out)
    with packmod.Pack(out, check_app=False) as p:   # it opens as a pack
        assert p.manifest["name"]
    return {"file": str(out), "bytes": out.stat().st_size, "padding_records": n, "records": len(new_dir)}


# Memory, from Windows ----------------------------------------------------------

def own_memory_mb() -> dict:
    """This process's memory: working set, its peak, and private bytes, in MB (Windows only)."""
    if sys.platform != "win32":
        return {}
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                    ("PrivateUsage", ctypes.c_size_t)]

    c = Counters()
    c.cb = ctypes.sizeof(c)
    psapi = ctypes.WinDLL("psapi")
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return {"working_mb": c.WorkingSetSize / 1e6, "peak_working_mb": c.PeakWorkingSetSize / 1e6,
            "private_mb": c.PrivateUsage / 1e6}


def browser_memory_mb() -> float:
    """The working set of every process of Playwright's own browsers, in MB: never your own browsers."""
    cmd = ("Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like '*ms-playwright*' } | "
           "Measure-Object -Property WorkingSetSize -Sum | ForEach-Object { $_.Sum }")
    done = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
    try:
        return float(done.stdout.strip() or 0) / 1e6
    except ValueError:
        return 0.0


# The desktop ---------------------------------------------------------------------

def desktop_set_walk(session, rounds: int) -> list[dict]:
    """The set walk on the desktop, rounds times: each step drawn and the Information panel made; the memory, the
    median and slowest step after each part."""
    out = []
    for n in range(rounds):
        for name, presses in SET_WALK:
            took = []
            for command, _key, count in presses:
                for _ in range(count):
                    t = time.perf_counter()
                    session.run(command, held=True) if command.startswith("move.") else session.run(command)
                    session.scene(900, 760)
                    session.panel()
                    took.append((time.perf_counter() - t) * 1000)
            took.sort()
            out.append({"round": n + 1, "part": name, "steps": len(took), "median_ms": took[len(took) // 2],
                        "max_ms": took[-1], "memory": own_memory_mb()})
            print(json.dumps({"progress": out[-1]}), flush=True)
        session.run(UNLINK[0])
    return out


def desktop_child(pack: str, started: float, rounds: int = 0) -> None:
    """One start of the desktop application, in its own process. Prints one line of JSON."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TOBYMAP_PACKS"] = pack
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow

    said: list[tuple[float, str]] = []

    class Stamped(RecordingAnnouncer):
        def speak(self, text, priority="polite"):
            said.append((time.time(), text))
            super().speak(text, priority)

    app = QApplication.instance() or QApplication([sys.argv[0]])
    with tempfile.TemporaryDirectory() as folder:
        window = MainWindow(announcer=Stamped(), sounds=RecordingSounds(), data_folder=Path(folder),
                            start_at=START_AT)
        made = time.time()
        app.processEvents()
        window.show()
        app.processEvents()
        # The start is not spoken: the map is named with it, and the screen reader reads that name as
        # the window appears (P2-T17d). So the first place is said when the window is shown.
        first = (time.time(), window.map.accessibleName())
        at_first = own_memory_mb()
        session = window.session
        walk_ms = []
        long_walk = desktop_set_walk(session, rounds) if rounds else None
        for _ in range(0 if rounds else 30):
            t = time.perf_counter()
            session.run("move.east", held=True)
            session.scene(900, 760)
            walk_ms.append((time.perf_counter() - t) * 1000)
        after_walk = own_memory_mb()
        window.close()
    print(json.dumps({"window_s": made - started, "first_place_s": (first[0] - started) if first[0] else None,
                      "first_said": first[1], "memory_at_first": at_first, "memory_after_walk": after_walk,
                      "walk_ms_median": sorted(walk_ms)[len(walk_ms) // 2] if walk_ms else None,
                      "long_walk": long_walk}))


def parts_child(packs: str, started: float) -> None:
    """One start of the desktop application timed part by part (P4-T17r), in its own process, as the program
    starts: real sounds and the spatial voice (the sound device is opened, nothing is played), a stand-in for
    the screen reader only. Prints one line of JSON: each part's start and end, in seconds from the process start,
    and the thread it ran on."""
    import functools
    import threading

    marks: dict[str, float] = {"Python started": time.time() - started}
    spans: list[dict] = []

    def timed(owner, attr: str, label, once: bool = True):
        """owner.attr timed. label is a text, or a function of the call's arguments giving one; with once, only
        the first call under each label is kept, and only calls that took over a millisecond."""
        f = getattr(owner, attr)

        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            t = time.time()
            try:
                return f(*args, **kwargs)
            finally:
                end = time.time()
                name = label(*args) if callable(label) else label
                thread = threading.current_thread().name
                if end - t > 0.001 and not (once and any(s["part"] == name and s["thread"] == thread for s in spans)):
                    spans.append({"part": name, "from": t - started, "to": end - started, "thread": thread})
        setattr(owner, attr, wrapper)

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TOBYMAP_PACKS"] = packs
    from PySide6.QtWidgets import QApplication
    marks["Qt imported"] = time.time() - started
    import inspect

    import desktop.map_widget as map_widget
    import desktop.window as window_mod
    import mapcore.packs.pack as pack_mod
    import mapcore.session as session_mod
    import mapcore.store.store as store_mod
    from desktop.announcer import RecordingAnnouncer
    from desktop.audio import player as player_mod
    from desktop.audio import voice as voice_mod
    marks["TobyMap's code imported"] = time.time() - started

    timed(pack_mod.Pack, "__init__", lambda self, source, *a: f"pack opened, {Path(str(getattr(source, 'name', source))).name}")
    timed(store_mod.Store, "__init__", "store made")
    timed(session_mod.MapSession, "__init__", "session made (packs, store, settings, layers)")
    timed(player_mod.SpatialPlayer, "_open", "sound device opened")
    timed(pack_mod.Pack, "table", lambda self: f"feature table read, {self.name}")
    timed(session_mod.MapSession, "start", "first place found (session.start)")
    timed(window_mod.MainWindow, "preload_sounds", "earcons read")
    timed(window_mod.MainWindow, "flush_regions", "Information panel and Details made")
    timed(voice_mod.SpatialVoice, "_load", "spatial voice loaded")
    timed(map_widget.Drawer, "_paint", "first drawing painted")

    app = QApplication.instance() or QApplication([sys.argv[0]])
    marks["Qt application made"] = time.time() - started
    options = {"quick_start": True} if "quick_start" in inspect.signature(window_mod.MainWindow).parameters else {}
    with tempfile.TemporaryDirectory() as folder:
        window = window_mod.MainWindow(announcer=RecordingAnnouncer(), data_folder=Path(folder), start_at=START_AT,
                                       **options)
        marks["window made"] = time.time() - started
        app.processEvents()
        window.show()
        app.processEvents()
        marks["first place said (window shown, map named)"] = time.time() - started
        named = window.map.accessibleName()
        deadline = time.time() + 120
        while time.time() < deadline and (window.map.drawings_made == 0 or any(window._regions_waiting.values())
                                          or getattr(window.voice, "state", "ready") == "loading"):
            app.processEvents()
            time.sleep(0.005)
            if window.map.drawings_made and "first drawing on screen" not in marks:
                marks["first drawing on screen"] = time.time() - started
        marks["everything loaded"] = time.time() - started
        window.close()
    print(json.dumps({"marks": marks, "spans": spans, "named": named}))


def run_parts(packs: Path, runs: int) -> list[dict]:
    """The desktop started runs times with a pack, or every pack in a folder, timed part by part (P4-T17r)."""
    out = []
    for n in range(runs):
        started = time.time()
        done = subprocess.run([sys.executable, __file__, "parts-child", str(packs), repr(started)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT,
                              timeout=600)
        line = (done.stdout or "").strip().splitlines()[-1:] or [""]
        try:
            r = json.loads(line[0])
        except ValueError:
            raise SystemExit(f"The desktop run failed: {(done.stderr or done.stdout)[-2000:]}")
        r["run"] = n + 1
        out.append(r)
        print(f"Run {n + 1}, with {packs}:")
        for name, at in sorted(r["marks"].items(), key=lambda kv: kv[1]):
            print(f"* {name}: at {at:.2f} s")
        for s in sorted(r["spans"], key=lambda s: s["from"]):
            where = "" if s["thread"] == "MainThread" else f", on the thread {s['thread']}"
            if s["thread"] == "MainThread" and any(o["part"] == s["part"] and o["thread"] != "MainThread"
                                                   for o in r["spans"]):
                where = ", the main thread waiting for it or reading it too"
            print(f"* {s['part']}: {s['to'] - s['from']:.2f} s, from {s['from']:.2f} to {s['to']:.2f} s{where}")
        print(f"* Said: {r['named']}", flush=True)
    return out


def run_desktop(packs: list[Path], runs: int, rounds: int = 0) -> list[dict]:
    out = []
    for pack in packs:
        for n in range(runs):
            started = time.time()
            child = subprocess.Popen([sys.executable, __file__, "desktop-child", str(pack), repr(started), str(rounds)],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                     errors="replace", cwd=ROOT)
            lines = []
            for got in child.stdout:   # each part of the set walk said as it ends
                lines.append(got)
                if got.startswith('{"progress"'):
                    say_part(json.loads(got)["progress"], f"Desktop, {pack.name}")
            err = child.stderr.read()
            child.wait()
            done = subprocess.CompletedProcess(child.args, child.returncode, "".join(lines), err)
            line = (done.stdout or "").strip().splitlines()[-1:] or [""]
            try:
                r = json.loads(line[0])
            except ValueError:
                raise SystemExit(f"The desktop run failed: {(done.stderr or done.stdout)[-2000:]}")
            r.update(pack=str(pack), bytes=pack.stat().st_size, run=n + 1)
            out.append(r)
            print(f"Desktop, {pack.name}, run {n + 1}: window in {r['window_s']:.2f} s, first place said in "
                  f"{r['first_place_s']:.2f} s, memory {r['memory_at_first'].get('private_mb', 0):,.0f} MB private, "
                  f"{r['memory_after_walk'].get('private_mb', 0):,.0f} MB after the walk, its peak working set "
                  f"{r['memory_after_walk'].get('peak_working_mb', 0):,.0f} MB.", flush=True)
    return out


def say_part(part: dict, who: str) -> None:
    """One part of the set walk, said as it ends."""
    memory = part["memory"]
    mb = memory.get("private_mb", memory) if isinstance(memory, dict) else memory
    kind = "private" if isinstance(memory, dict) else "in the browser's processes"
    print(f"{who}, round {part['round']}, {part['part']}: {part['steps']} steps, a median of "
          f"{part['median_ms']:.0f} ms, the slowest {part['max_ms']:.0f} ms; memory {mb:,.0f} MB {kind}.", flush=True)


# The web version ------------------------------------------------------------------

def run_web(packs: list[Path], browsers: list[str], together: bool = False, rounds: int = 0) -> list[dict]:
    import functools
    import http.server
    import threading

    sys.path.insert(0, str(ROOT / "tools"))
    import serve_web
    import stage_web
    from playwright.sync_api import sync_playwright
    import quiet_browser

    stage_web.stage()
    out = []
    with sync_playwright() as p:
        for group in ([packs] if together else [[pack] for pack in packs]):
            serve_web.Handler.pack, serve_web.Handler.packs = None, []
            if len(group) == 1:
                serve_web.Handler.pack = group[0].resolve()
            else:
                serve_web.Handler.packs = [pack.resolve() for pack in group]
            names = " and ".join(pack.name for pack in group)
            handler = functools.partial(serve_web.Handler, directory=str(serve_web.WEB))
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_address[1]}/index.html?at={START_AT}"
            try:
                for name in browsers:
                    profile = tempfile.mkdtemp()
                    r = {"pack": " + ".join(str(pack) for pack in group),
                         "bytes": sum(pack.stat().st_size for pack in group), "browser": name}
                    context = None
                    try:
                        context = getattr(p, name).launch_persistent_context(profile, viewport={"width": 1200, "height": 800},
                                                                              **quiet_browser.launch_options(name))
                        for visit in ("first", "second"):
                            page = context.new_page()
                            t = time.perf_counter()
                            page.goto(url)
                            page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)",
                                                   timeout=1_800_000, polling=100)
                            took = time.perf_counter() - t
                            if page.evaluate("window.tobymap.error"):
                                # Recorded, and the next browser still tried (P4-T3d).
                                r["error"] = page.evaluate("window.tobymap.error")
                                r["error_memory_mb"] = browser_memory_mb()
                                break
                            label = page.evaluate("document.getElementById('map').getAttribute('aria-label')")
                            page.wait_for_timeout(3000)   # the spatial voice and sounds load after the start
                            r[visit] = {"ready_s": took, "named": label, "memory_mb": browser_memory_mb(),
                                        "storage_mb": page.evaluate(
                                            "navigator.storage.estimate().then(e => e.usage)") / 1e6}
                            if visit == "second":
                                r["walk"] = web_walk(page)
                                if rounds:
                                    r["long_walk"] = web_set_walk(page, rounds, f"{name.capitalize()}, {names}")
                            page.close()
                    finally:
                        if context is not None:
                            context.close()
                        remove_profile(profile)
                    out.append(r)
                    if "error" in r:
                        last = r["error"].strip().splitlines()[-1]
                        print(f"{name.capitalize()}, {names}: the map did not start. The last line of the error: "
                              f"{last}. Browser memory then {r['error_memory_mb']:,.0f} MB.", flush=True)
                        continue
                    print(f"{name.capitalize()}, {names}: first visit ready in {r['first']['ready_s']:.1f} s, "
                          f"second visit in {r['second']['ready_s']:.1f} s, storage "
                          f"{r['first']['storage_mb']:,.0f} MB, memory {r['second']['memory_mb']:,.0f} MB, "
                          f"{r['walk']['memory_mb']:,.0f} MB after the walk, its steps a median of "
                          f"{r['walk']['median_ms']:.0f} ms. Named: {r['second']['named']}", flush=True)
            finally:
                server.shutdown()
    return out


def remove_profile(folder: str) -> None:
    """A browser profile removed, tried again for a few seconds, as a browser may hold a file a moment after
    closing. Each holds a copy of the packs, so one left behind costs as much disk as they do."""
    import shutil

    for _ in range(10):
        shutil.rmtree(folder, ignore_errors=True)
        if not os.path.exists(folder):
            return
        time.sleep(1)
    print(f"A browser profile could not be removed: {folder}", flush=True)


def web_walk(page, steps: int = 30) -> dict:
    """A walk of steps east, each waited for until it is drawn; the browser's memory after it."""
    took = []
    for _ in range(steps):
        before = page.evaluate("window.tobymap.paints")
        t = time.perf_counter()
        page.keyboard.press("ArrowRight")
        page.wait_for_function(f"window.tobymap.paints > {before}", timeout=120_000, polling=20)
        took.append((time.perf_counter() - t) * 1000)
    page.wait_for_timeout(2000)
    return {"steps": steps, "median_ms": sorted(took)[len(took) // 2], "max_ms": max(took),
            "memory_mb": browser_memory_mb()}


def download_lines(size_bytes: int) -> list[str]:
    return [f"At {rate} megabits a second: {size_bytes * 8 / (rate * 1e6) / 60:.1f} minutes."
            for rate in (10, 50)]


def web_set_walk(page, rounds: int, who: str) -> list[dict]:
    """The set walk in a browser, rounds times, each key waited for until the map is drawn again; the browser's
    memory after each part."""
    out = []

    def press(key: str, drawn: bool) -> float:
        before = page.evaluate("window.tobymap.paints")
        t = time.perf_counter()
        page.keyboard.press(key)
        if drawn:
            page.wait_for_function(f"window.tobymap.paints > {before}", timeout=120_000, polling=20)
        else:
            page.wait_for_timeout(300)
        return (time.perf_counter() - t) * 1000

    page.focus("#map")
    for n in range(rounds):
        for name, presses in SET_WALK:
            took = [press(key, command != "step.link") for command, key, count in presses for _ in range(count)]
            took.sort()
            out.append({"round": n + 1, "part": name, "steps": len(took), "median_ms": took[len(took) // 2],
                        "max_ms": took[-1], "memory": browser_memory_mb()})
            say_part(out[-1], who)
        press(UNLINK[1], False)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "desktop-child":
        desktop_child(argv[1], float(argv[2]), int(argv[3]) if len(argv) > 3 else 0)
        return 0
    if argv and argv[0] == "parts-child":
        parts_child(argv[1], float(argv[2]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="what", required=True)
    pa = sub.add_parser("pad")
    pa.add_argument("pack", type=Path)
    pa.add_argument("--mb", type=float, required=True)
    pa.add_argument("--out", type=Path, required=True)
    de = sub.add_parser("desktop")
    de.add_argument("packs", type=Path, nargs="+")
    de.add_argument("--runs", type=int, default=3)
    de.add_argument("--json", type=Path)
    de.add_argument("--long", type=int, default=0, metavar="ROUNDS", help="the set walk, ROUNDS times (P4-T7b)")
    pt = sub.add_parser("parts")
    pt.add_argument("packs", type=Path, help="a pack, or a folder of packs opened together")
    pt.add_argument("--runs", type=int, default=1)
    pt.add_argument("--json", type=Path)
    we = sub.add_parser("web")
    we.add_argument("packs", type=Path, nargs="+")
    we.add_argument("--browser", action="append", choices=["chromium", "firefox"])
    we.add_argument("--json", type=Path)
    we.add_argument("--together", action="store_true", help="open the packs together, not one at a time (P4-T3d)")
    we.add_argument("--long", type=int, default=0, metavar="ROUNDS", help="the set walk, ROUNDS times (P4-T7b)")
    args = parser.parse_args(argv)
    if args.what == "pad":
        r = pad(args.pack, args.mb, args.out)
        print(f"Padded copy {r['file']}: {r['bytes'] / 1e6:,.1f} MB, {r['records']:,} records, of which "
              f"{r['padding_records']:,} are padding.")
        return 0
    if args.what == "parts":
        results = run_parts(args.packs, args.runs)
        if args.json:
            args.json.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
        return 0
    results = run_desktop(args.packs, args.runs, args.long) if args.what == "desktop" else \
        run_web(args.packs, args.browser or ["chromium", "firefox"], args.together, args.long)
    for pack in args.packs:
        print(f"Download of {pack.name}, {pack.stat().st_size / 1e6:,.0f} MB, worked out from its size:")
        for line in download_lines(pack.stat().st_size):
            print(f"* {line}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
