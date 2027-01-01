# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

TobyMap (local folder `Mapping`, GitHub repository `Chessel85/TobyMap`) is an accessible map for blind and partially sighted people. You step around the world and hear where you are, with spatial sound, a screen reader and Braille. It has a desktop version (PySide6) and a web version (Pyodide in a browser worker), built from one shared Python core.

The product owner (PO) is blind and uses NVDA on Windows 11. There is no human developer. Everything written for the PO, including docs, reports, findings and command output, must suit a screen reader: real headings, short lists, no tables where a list will do, and no meaning carried only by layout or colour.

## Read before changing anything

The detail lives in `docs/design/`:

* `requirements catalogue.md`: the requirement IDs (such as NAV-1), with acceptance criteria. This is the authority.
* `user experience description.md`: how the application behaves.
* `architecture.md`: the technical design and decisions AD-1 onwards. Read the relevant section before touching an area.
* `implementation plan.md`: phases, tasks (such as P0-T5), working rules, and the definitions of done.
* `artefacts.md`: what goes where in this repository.
* `data sources.md`: every data source and its licence.
* `Discussion points.csv`: questions between Claude Code and the PO (see below).
* `glossary.md`: the meaning of each word used in reports, findings, documents and answers to the PO. Follow it for everything written for the PO, including text that code prints into build reports. Never use "piece", "box" or "tile" on their own. If a new idea needs a word, add it to the glossary first.
* `explanation.md`: plain-language explanations of how parts of TobyMap work, one section per topic. When the PO asks how something works, the answer usually belongs here as a new section.
* `docs/developer/releasing.md`: TobyMap versions (year.release.fix) and the steps for a release. Pack versions (year.format.update), pack formats and when the format number goes up: `docs/plan/phase-6.md` Part 2 and `docs/developer/pack-format.md`.
* **Any change to what a pack holds or means raises the pack format number**, by "When the format number goes up" in `docs/developer/pack-format.md`. The release tests (`tests/release`) hold it. Never make a format's sample packs again once a pack is published in that format.
* `high level requirements.md` and `target users.md` belong to the PO. Never rewrite them.

Current progress is in `docs/plan/phase-N.md`. Spike findings are in `docs/spikes/`.

## Where things are in the code

* `mapcore/session.py`: the one object both shells talk to. Commands in, responses out (AD-2).
* `mapcore/parts/`: the session's methods, one file for each part of TobyMap (P6-T64): `base.py` has Response and what the parts share.
* A test that replaces a constant of the core uses the `replace_in_core` fixture (`tests/conftest.py`), as a module that imports a constant has its own copy.
* `mapcore/commands/registry.yaml`: every command, its key, region and menu (AD-3).
* `mapcore/describe/templates.yaml`: every word the application says or shows, including region names (3.4). The approved wording is held in `tests/mapcore/test_session.py`.
* `mapcore/render/globe.py`: the orthographic globe and the shape list the shells paint (AD-6).
* `mapcore/sound/scene.py`: the sound scene, each sound's direction, pan, loudness, pitch and muffling (AD-10). `desktop/audio/player.py` and `web/js/sounds.js` play it, using those numbers unchanged.
* Crossed and passed: `Store.along_path` searches a move's path; the session hands the search to the shell as `Response.background`, and the shell runs it off the main thread (desktop) or when the worker is idle (web).
* `mapdata/pipeline/`: the build engine: settings, stages and their fingerprints, progress, the created files list and the run switch. Stages are in `mapdata/stages/`. The data manager's guide is `docs/data-manager/guide.md`.
* `continue.txt` (repository top folder, not in git) is the PO's run switch: every build reads its first line before each stage and stops cleanly on "no". Never write into it. Tests pass their own switch file.
* The test pack is built from `tests/samples/` by the `test_pack` fixture in `tests/conftest.py`. It and the other test packs are kept between runs in `.kept_test_packs` (not in git), and built again when anything that can change them does (`tests/kept_packs.py`; `TOBYMAP_TEST_PACKS=build` builds them every time).
* `desktop/`: the PySide6 shell. `web/`: the browser shell, its worker and `bridge.py`.
* NumPy in Pyodide is 32-bit. Use `np.intp` for any array of offsets or indexes, never `np.int64`.

## Commands

Windows, Python 3.14 (the version the current Pyodide runs), in `.venv`:

```powershell
.\setup.ps1 -Pipeline -Build                 # one-off set-up: venv, packages, browsers, licence check
.venv\Scripts\python.exe -m pytest --ignore=tests/web                  # Python tests
.venv\Scripts\python.exe tools\area_tests.py panel                    # the tests of one area; with no area, the list of areas (P6-T61)
.venv\Scripts\python.exe -m pytest tests/web --browser chromium --browser firefox   # browser tests
.venv\Scripts\python.exe tools\check_licences.py                       # licence check (SCP-4)
.venv\Scripts\python.exe -m mapdata status                             # where the data folder is
.venv\Scripts\python.exe -m mapdata check                              # is the data folder ready: space, planet file, land polygons
.venv\Scripts\python.exe -m mapdata build test                         # build a pack from mapdata/config/packs/test.yaml (--workers 3, --away, --wait-for-yes)
.venv\Scripts\python.exe -m mapdata fetch --pack test                  # fetch every source a pack uses (or a source's key, or list)
.venv\Scripts\python.exe tools\fetch_vendor.py                         # Pyodide (web) and NVDA Controller Client (desktop), not in git
.venv\Scripts\python.exe tools\make_key_list.py                                  # make docs/design/keymap.csv from the key maps and tools/data/keyboard_layouts.yaml (--check: say if it is out of date)
.venv\Scripts\python.exe tools\make_help_pages.py                     # make web/help/getting-started.html from docs/user/getting-started.md, and licences.html from packaging/THIRD_PARTY_NOTICES.txt (--check)
.venv\Scripts\python.exe tools\time_drawing.py                         # time each part of a drawing on a held key walk (--one-by-one for before P2-T14c, --trial)
.venv\Scripts\python.exe tools\time_drawing_web.py                     # the same walk in Chromium and Firefox (--one-by-one, --browser)
.venv\Scripts\python.exe tools\pack_layers.py <pack>                   # each layer's share of a pack: features, points, MB (P3-T1a)
.venv\Scripts\python.exe tools\time_write.py <pack> --workers 6        # the writing stage alone, timed, its pack compared byte for byte (--previous <folder>, P3-T1k)
.venv\Scripts\python.exe tools\time_stage.py <pack> <stage>            # one stage alone: time, peak memory, files compared byte for byte (P4-T1l)
.venv\Scripts\python.exe tools	ime_stage.py <pack> <stage>          # one stage alone: time, peak memory, files compared byte for byte (P4-T1l)
.venv\Scripts\python.exe tools\time_tap.py <packs folder>              # each tap of Right and the panel after it, at 25 to 2.5 km (P4-T16a, --at lat,lon)
.venv\Scripts\python.exe tools\time_nearby.py <pack>...                # Within, Nearby and Passed over after each step at 2.5, 25 and 250 km, two window sizes (P4-T17az, --at lat,lon)
.venv\Scripts\python.exe tools\time_passed.py <pack>...               # Passed over after a 30 km hold and 20 held steps, and opened while closed (P4-T17bf); time_passed_web.py: both browsers
.venv\Scripts\python.exe tools\time_overlapping.py <pack>...          # Overlapping open on a walk about England, Europe, Somerset and the M5 at 2.5, 25 and 250 km (P4-T17bd, --size); time_overlapping_web.py: both browsers
.venv\Scripts\python.exe tools\time_bookmarks.py <pack>                # 50,000 made-up bookmarks in three layouts while stepping: group, drawing, report (P4-T17ba5); time_bookmarks_web.py: both browsers
.venv\Scripts\python.exe tools\time_network.py <pack>...                # the network in the store: a walk of junction to junction moves, and the nearest point (P5-T2a, --moves, --at lat,lon); --desktop: 200 moves through the window, key to first word (P5-T2t); time_network_web.py: both browsers
.venv\Scripts\python.exe tools\time_border.py <pack>...                 # Up after Up round Hampshire's border from near Emsworth, each move timed, Passed over's search apart (P5-T13q; --area, --at lat,lon, --moves, --profile; --desktop: through the window, key to first word)
.venv\Scripts\python.exe tools\follow_river.py <pack>... --expect tests\acceptance\thames.yaml   # follow a river from its source to the sea in network mode: counties in order, the mouth (P5-T4c; --river, --at lat,lon)
.venv\Scripts\python.exe tools\make_river_outline.py <stage folder> <river id> <out.poly>   # a trial pack's outline along a river (P5-T4c)
.venv\Scripts\python.exe tools\check_search_places.py <pack>...        # search for Europe's capitals and largest towns, alone and with their country: found or missing (P4-T17l, --top)
.venv\Scripts\python.exe tools\time_pack_start.py desktop <pack>...     # start-up, first place said, memory; also: web <pack>... (--together: open them together, P4-T3d; --long N: the set walk N times, P4-T7b), pad <pack> --mb N --out F
.venv\Scripts\python.exe tools\make_voice_samples.py                  # spatial voice samples at each speed and behind, into voices/samples
.venv\Scripts\python.exe tools\make_beacon_samples.py                 # three lower beacon sounds to choose from, into sounds/samples
.venv\Scripts\python.exe tools\make_hum_samples.py                    # three driving hums to choose from, loops, into sounds/samples (P5-T6f)
.venv\Scripts\python.exe tools\record_drive.py <pack>                     # a drive's sound through a virtual sound cable, nothing to the speakers: dropouts and samples at full loudness (P5-T13v; --cable, --latency, --out)
.venv\Scripts\python.exe tools\time_drive.py <pack>...                # a drive through the desktop window with the beacon and the hum on: does it fall behind (P5-T6f; --at lat,lon, --speed, --stepping, --quiet, --no-beacon)
.venv\Scripts\python.exe tools\check_release.py                       # which pack formats this TobyMap reads and uses rightly, in plain lines; build.ps1 refuses to build unless it passes (P6-T14)
.venv\Scripts\python.exe tools\make_pack_samples.py                   # the sample packs of a new pack format, and their answers (P6-T14; --answers 6: the answers again)
.venv\Scripts\python.exe -m desktop                                    # run the desktop application
.venv\Scripts\python.exe tools\serve_web.py                            # stage the core and serve the web version locally (--pack <file>, twice for two packs together)
.\packaging\build.ps1                                                  # Windows installer and portable zip, into dist_installer
.venv\Scripts\python.exe -m mapdata fetch land-polygons                # download a source into <data>/tobymap/downloads
.venv\Scripts\python.exe -m mapdata spike-s2-stage1                    # spike S2 stage 1 build and report, into <data>/tobymap/output
.venv\Scripts\python.exe -m mapdata spike-s2 3 --away                  # spike S2 stage 2, 3 or 4; 3 workers, or 6 with --away (DP103)
.venv\Scripts\python.exe -m mapdata report <pack>                        # the quality report again, from the kept stage folders (P4-T11a); every build writes it
.venv\Scripts\python.exe -m mapdata inspect <pack> <lat> <lon>         # what is at a point; or: manifest, feature <id>
.venv\Scripts\python.exe -m mapdata tune-scales <pack>                  # each scale from 250 metres to 1,000 km timed over the places in mapdata/config/tune_places.yaml, layer by layer, with the features of each in view, then a suggested scale range for each layer, held to both the time allowed and 25 features in view (P5-T10a, P5-T10b, P5-T10d; --at lat,lon, --scales, --layers, --with, --alone, --no-paint, --out, --allowed MS, --most N, --widen); --suggest: say them again from the last timings; --accept [ids]: write them into the pack's settings file
.venv\Scripts\python.exe tools\spikes\s1\demo.py                       # spike S1 sound demo (requirements-spikes.txt)
.venv\Scripts\python.exe tools\spikes\s6\demo.py                       # spike S6 voice demo (requirements-spikes.txt)
.venv\Scripts\python.exe tools\spikes\s6\web_run.py                    # spike S6 Piper in Chromium and Firefox (--serve to listen, --isolated for 4 threads; needs fetch_vendor.py --piper)
.venv\Scripts\python.exe tools\spikes\s3\run.py                          # spike S3 hosting and storage tests in Chromium, Firefox, Edge (--serve for your own browser)
```

The browser tests stage the core into `web/py` themselves and need Pyodide in `web/vendor`. Each test starts Pyodide afresh, so they take about five minutes.

Continuous integration (`.github/workflows/ci.yml`) runs the Python tests on Windows and macOS, and the browser tests in Chromium and Firefox (two jobs side by side), on every push to main. If the PO asks for a branch, it is not tested when pushed alone: start a run by hand with `gh workflow run ci.yml --ref <branch>`.

## Rules that are never broken

These come from implementation plan section 1.3 and the architecture:

1. **The core (`mapcore/`) never imports PySide6, `desktop`, or anything that cannot run in Pyodide.** This is guarded by `tests/mapcore/test_core_rules.py`, which runs in a subprocess.
2. **No logic is copied between the desktop and web shells.** If both need it, it goes in the core (AD-1).
3. **Every command is defined in the command registry**, and no shell adds its own key handler for a command (AD-3).
4. **No announcement text is written in a shell.** It comes from the core's templates (3.4).
5. **Tests never open a window, an audio device or a network connection.** `tests/conftest.py` forces `QT_QPA_PLATFORM=offscreen`. The only exception is the browser tests, which talk to a local server.
6. **Escape is never required.** Every dialog has a Close or Cancel button (ACC-7).
7. **No dependency is added without a licence check.** Run `tools/check_licences.py`. Code is GPL-3.0, so licences must be compatible. Packs are ODbL.
8. **No drive letter or personal folder goes in code or shared configuration** (AD-18). The data folder comes from `--data`, `MAPDATA_ROOT`, or `mapdata/config/paths.yaml`, which is local and not in git.
9. **The data folder is shared with the PO's own files** (drive E: on the PO's laptop). mapdata reads source files there but writes only inside its own `tobymap` subfolder. Never delete or overwrite anything else in the data folder. Ask the PO first (DP75).
10. **Large binary files, such as packs, OSM extracts, sounds and voices, are never committed.** See `.gitignore`.

## Discussion points

`docs/design/Discussion points.csv` has 8 columns: ID (a plain number), Category, Question, Why, Suggestion, Priority, PO Response, Status.

* Records end with CRLF, line breaks inside fields are LF, and there is no BOM.
* Python's `csv.writer(f, lineterminator='\r\n')` round-trips it byte for byte.
* New points get the Status "Open" and continue the numbering.
* The PO answers in the PO Response column, and points are then marked "PO responded".

## Working method

* Each task has an ID, such as P0-T5. Name commits after it, and list the requirement IDs in the commit message.
* Write the tests first where the task changes behaviour.
* While working on a task, run only the tests of the area being changed: `tools\area_tests.py <area>` (P6-T61). Run them once more before the commit if anything changed since. A new test file goes into an area there.
* Leave the full suite to continuous integration, which runs on every push. Run it here only when the PO asks, or for a change that reaches widely, such as moving code between files.
* Before starting the next task, look at the continuous integration result of the last push, and tell the PO of a failure.
* Do not split a test run into many processes at once. Three were only a quarter quicker, and they take the laptop from the PO.
* The PO sees a phase only after continuous integration is green.
* The PO gives feedback in text files or in the discussion points file.
* Bash heredocs containing quotes break in this environment. Write scripts to a scratch file first, then run them.

## Git

* Work on main. Never create a branch unless the PO says that a section of work is to be a branch (PO, 10 November 2026: Phase 2's many branches were tedious and unneeded, as commits and pushes are frequent). This overrides any default to branch first.
* Commit and push when the PO asks.
* Never force-push, and never use `reset --hard` or delete files you did not create, without asking first.
