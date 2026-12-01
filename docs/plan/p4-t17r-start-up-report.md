# P4-T17r: start-up, part by part

## In short

* With the world pack and the England pack open together, the first place is now said about 1.4 to 1.8 seconds after TobyMap is started. Before, it took about 4.7 to 5.9 seconds.
* Most of the wait was not the packs. It was the spatial voice: Piper's onnxruntime, as it is imported, stops all of TobyMap's Python for about 2.4 seconds, and it did so while the window was being made.
* The voice now begins loading 1.5 seconds after the window appears, once NVDA has the first place. The feature tables are read, and the sound device opened, on threads of their own while the window is made. The Information panel and Details are made half a second after the window appears, as after a move.
* Nothing said has changed. The start sentence is the same, word for word.

## How it was timed

* The tool: `.venv\Scripts\python.exe tools\time_pack_start.py parts <pack or folder> --runs 2`. It is new in this task. It starts the desktop program as it starts for you, with the real sound device and spatial voice, and no window on the screen. It times each part of the start and says which thread each ran on.
* The packs: the world pack and the England pack, in `E:\osmdata\tobymap\output\two-packs`, open together. The start place was Winchester (51.06 north, 1.31 west).
* The first place said: the moment the window has been shown with the map named with the start sentence, which is what NVDA reads as the window appears.
* Warm: the pack files had been read a moment before, so Windows held them in memory.
* Cold: Windows' file cache cannot be emptied without administrator rights or a restart, and neither was used. Instead the two packs were copied with `robocopy /J`, which copies without the file cache, into a new folder inside `E:\osmdata\tobymap\output`. The first start from the copies read the packs from the disk. The copies were deleted afterwards.
* Only the pack files were cold. Python, Qt and onnxruntime were in memory in every run. After a restart of the laptop they are read from the disk too, and that is the likely reason a first start took you about 9 seconds. The largest of them, onnxruntime, is now loaded after the first place is said.
* Times are seconds from the moment the program was started.

## Before: where the time went

Warm, three runs; then cold, one run.

* Python started: at 0.1 seconds.
* Qt imported: at 0.2 seconds.
* TobyMap's code imported: at 0.4 to 0.6 seconds.
* The session made, with the packs opened, the store, the settings and the layers: 0.24 to 0.31 seconds. Opening both packs took under 0.1 seconds of it.
* The sound device opened: 0.13 to 0.29 seconds, while the window waited.
* The spatial voice: its loading began on its own thread at about 1 second. Its first step, importing onnxruntime, stopped all of TobyMap's Python for about 2.4 seconds, so the window was not made again until about 3.5 to 4.2 seconds. This was the largest part of the start.
* The first place found: 0.98 to 1.43 seconds. Of that, reading the England pack's feature table took 0.76 to 1.11 seconds, and the world pack's 0.08 to 0.12 seconds.
* The Information panel and Details made: 0.20 to 0.35 seconds, before the window was shown.
* First place said: warm at 4.71, 5.54 and 5.81 seconds; cold at 5.42 seconds.
* First drawing on the screen: 7.3 to 9.3 seconds.
* Spatial voice ready: 6.5 to 8.4 seconds.

The search index was not read at the start, before or after. A search reads only the search records for the words typed, when it is made.

## What was changed

* The spatial voice waits (desktop/window.py, desktop/audio/voice.py). It begins loading 1.5 seconds after the window appears, so NVDA has read the first place first. A label asked for before then, as in look around, begins it at once, and you are told the voice is starting, as before while it loads.
* The feature tables are read on threads (mapcore/session.py, desktop/window.py). The core gives the shell its start-up jobs (`MapSession.warm_up_jobs`), one for each pack's feature table, and the desktop runs each on a thread as soon as the session is made. Reading and unpacking them leaves Python free, so the window is made at the same time. When the first place needs a table not yet read, it waits for it under the pack's own lock, so the result is the same whether the jobs ran first, ran alongside, or never ran.
* The sound device is opened on a thread (desktop/audio/player.py). Anything that needs the device, or needs to know it is missing, waits until it is open, so no sound is lost and no device is wrongly called missing.
* The Information panel and Details wait (desktop/window.py). At the start they are treated as after a move: made half a second later, or at once when the focus goes to them or a key is pressed in them.
* The core's YAML files are read with libyaml (mapcore/__init__.py, `load_yaml`), about ten times as quick. It gives the same values for every one of the core's files; this is tested. Where PyYAML has no libyaml, as may be the case in the web version, the Python reader is used as before.
* Only the program asks for all this (`MainWindow(quick_start=True)` in desktop/app.py). The tests' windows start as before unless a test asks for a quick start.

## After: where the time goes

Cold, one run; warm straight after, one run; then warm, three runs.

* TobyMap's code imported: at 0.4 to 0.5 seconds, as before.
* The session made: 0.15 to 0.18 seconds, from 0.24 to 0.31.
* The feature tables read on their threads: the world pack's 0.11 to 0.15 seconds; the England pack's 0.73 to 0.89 seconds, ready at 1.3 to 1.7 seconds.
* The sound device opened on its thread: 0.19 to 0.60 seconds, while the window was made.
* The first place found: 0.70 to 0.92 seconds, most of it waiting for the England pack's feature table.
* First place said: cold at 1.56 seconds; warm at 1.43, 1.83, 1.65 and 1.82 seconds.
* The Information panel and Details made: 0.16 to 0.23 seconds, about half a second after the window appears.
* The spatial voice: loading begins at about 3 seconds; ready at 8.2 to 12.1 seconds.
* First drawing on the screen: warm 4.6 to 4.9 seconds; cold run 7.0 seconds and the warm run after it 7.4 seconds, as the voice's import, at about 3 seconds, holds the drawing for its 2.4 seconds too. Before: 7.3 to 9.3 seconds.

## Before and after, side by side

* First place said, cold: 5.42 seconds before; 1.56 seconds after.
* First place said, warm: 4.71 to 5.88 seconds before; 1.43 to 1.83 seconds after.
* First drawing on the screen: 7.3 to 9.3 seconds before; 4.6 to 7.4 seconds after.
* Spatial voice ready: 6.5 to 8.4 seconds before; 8.2 to 12.1 seconds after.

## What to know

* The 2.4 second wait for onnxruntime has moved, not gone. It now comes 1.5 seconds after the window appears, while NVDA is still saying the start sentence, which takes some 5 seconds. A key pressed in that time waits until it is over; it is not lost. Before, the same wait came before the window appeared. It cannot be shortened inside TobyMap: onnxruntime does that work as Python imports it, and nothing else in the program can run meanwhile.
* The England pack's feature table, about 0.8 seconds, is now the longest part before the first place. It could begin earlier still, while Qt is imported, by opening the packs before the window is made. That would save up to about 0.4 seconds, but changes how the program starts, so it was left.
* The first drawing still takes about 3 seconds after the first place with both packs. It is not said, so it was not part of this task.
* The pack files on the Samsung T7 disk read quickly: cold, they added at most about 0.3 seconds. The 9 seconds of a first start after a restart is most likely Python, Qt and onnxruntime being read from the disk, and checked by Windows' virus protection, which this method could not reproduce. Try a first start after a restart to hear the difference.

## The web version

* Not changed. The feature tables are needed for the first place, and the browser worker has no threads to read them on beforehand. The web version already loads its spatial voice and sounds after the start. Its search reads only the records of the words typed, as on the desktop.
* The YAML change is in the shared core, so the web version uses it where Pyodide's PyYAML has libyaml, and the Python reader otherwise, with the same values.

## Tests

* tests/mapcore/test_start_up.py: the start-up jobs read each feature table once; the start says the same with the jobs run first, alongside, or not at all; a search straight after start finds the same while the jobs still run; `load_yaml` gives the same values as before for every core YAML file, with and without libyaml.
* tests/desktop/test_quick_start.py: a quick start names the map as a plain start does; the panel and Details are made after the window is shown, the same as a plain start makes them; Tab to the panel straight after start makes it first; search straight after start works; the voice waits until the window has been shown a moment, or begins at once when a label is asked for; closing straight after a quick start waits for the reading.
* tests/desktop/test_spatial_player.py and test_voice.py: the sound device opened on its thread, found or missing; a voice made not to start loads only when told.
* tests/desktop/test_app_start.py: the program asks for the quick start.
