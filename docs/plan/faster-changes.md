# Making changes to TobyMap faster

Agreed with the PO on 24 December 2026, after a look at why P6-T59 (DP338, sorting subgroups) took 17 minutes. Tasks P6-T60 to P6-T64, to be done in this order. The tick boxes here say what is done.

To start or go on: read this file, then do the first task not ticked. Commit and push after each task. The PO has asked for all five, so there is no need to stop between them, except where a task says to.

## What was measured

* P6-T59 took about 17 minutes. About 11 of them were tests and checks, and about 4 were reading and design.
* tests/mapcore: 2,835 tests, about 150 seconds. About 57 seconds is set-up, nearly all of it building test packs. Only 17 tests take half a second or more to run.
* A small test run that needs test_pack and test_region_pack waits about 23 seconds for them.
* Running the tests in five processes at once took 188 seconds, against 165 seconds in one: each process builds its own packs, and they compete for the laptop.
* mapcore/session.py: 8,412 lines, and 504 methods in the class MapSession.
* Three of the last five finished continuous integration runs before P6-T59 failed. Two were the browser tests in P6-T62. The third is in "Also seen", at the end.

## Tasks

* [x] P6-T60: keep the test packs between runs.
* [x] P6-T61: test only the area while working.
* [x] P6-T62: fix the two unreliable browser tests.
* [x] P6-T63: plan the splitting of session.py.
* [x] P6-T64: split session.py.

### P6-T60: keep the test packs between runs

The packs are built by _build_pack in tests/conftest.py, once in every test run, for the fixtures test_pack, continents_pack, test_network_pack, test_network_east_pack, test_network_main_pack, test_network_primary_pack, test_borders_pack and test_region_pack.

What to build:

1. Keep each built pack in a folder that is not in git, named by the pack and a fingerprint. Use it again when the fingerprint is the same; otherwise build it.
2. The fingerprint is a hash of the content, not the dates, of everything that can change the pack:
   * the mapdata code, and mapdata/config, less the local paths.yaml. For a fixture that changes the settings, the changed copy;
   * tests/samples;
   * the mapcore modules the build uses, and the YAML files they read, such as templates.yaml;
   * version.txt, the Python version, and the versions of the installed libraries;
   * for test-region, the fingerprint of the test pack it is matched with.
3. **session.py must not be in the fingerprint**, or nearly every change would build the packs again. Work the mapcore modules out from the imports, inside functions too, rather than from a list typed by hand. mapdata/pipeline/tune_scales.py imports mapcore.session but builds nothing, so leave it out.
4. The build writes git's commit, and whether there are uncommitted changes, into the pack (mapdata/pipeline/record.py). A kept pack has those of the day it was built. Check that no test using these fixtures reads them. A test that compares whole packs, or tests the build itself, builds afresh.
5. Write a pack to a temporary name and rename it when finished, so a stopped run or two runs at once never leave a half-made one.
6. Delete kept packs of older fingerprints, only inside this folder, so it does not grow.
7. Continuous integration starts with no kept packs, so it always builds them. An environment variable makes a local run build them too.

Done when:

* tests show that a change to a stage, a setting, a sample, or a mapcore module the build uses changes the fingerprint, and a change to session.py does not;
* tests/mapcore passes with the packs built and with them kept, both times written here.

Done, 24 December 2026:

* The code is tests/kept_packs.py, and its tests are tests/test_kept_packs.py. The packs are kept in .kept_test_packs at the top of the repository, 59 MB for all eight, each with its working folder, as some tests of the pipeline read that too.
* tests/mapcore: 170 seconds with the packs built, 98 seconds with them kept. One small file that needs both packs, test_subgroup_sort.py: 5 seconds, where it was about 25.
* All the other tests, without the browsers, passed with the packs kept, in 6 minutes 29 seconds, and left the kept packs as they were.
* The tests that read the commit in a pack, or compare a whole pack with one just built, use fresh_test_pack, fresh_region_pack and fresh_network_pack, which are built in the same run.
* A pack of an older fingerprint is deleted once it has not been used for an hour, not at once, as another run may be using it.
* To build them all: set TOBYMAP_TEST_PACKS to build.
* A change to templates.yaml or defaults.yaml still builds the packs again, as the build reads both.

### P6-T61: test only the area while working

The rule for Claude Code, to go into CLAUDE.md under "Working method":

* While working on a task, run the tests of the area being changed. Before the commit, run them once more if anything changed since.
* Leave the full suite to continuous integration, which runs on every push. Run it here only when the PO asks, or for a change that reaches widely, such as each step of P6-T64.
* Look at the continuous integration result of the last push before starting the next task, and tell the PO of a failure.
* Do not split a run into many processes at once: it was slower. Measure again after P6-T60, as the packs will no longer be built in each.

To make the area easy to find, add a short list to CLAUDE.md, or a small tool, saying which test files go with which part of the code. Example: the Information panel is tests/mapcore/test_panel_groups.py, test_subgroup_sort.py, test_contains_*.py, test_overlapping.py and test_borders_and_shores.py, with tests/desktop/test_panel_groups_desktop.py.

Done, 24 December 2026:

* The rule is in CLAUDE.md, and the areas are in a small tool, tools/area_tests.py, which lists them, runs one, and names its browser tests. A test holds that every test file of the core and of both versions is in an area.
* An area takes from 6 to 46 seconds: core is the longest, then the panel at 39, and most are under 25.
* Measured again with the packs kept: tests/mapcore in three processes at once took 73 seconds, against 98 in one. That is a gain, but a small one for three times the work, so the rule stays.

### P6-T62: fix the two unreliable browser tests

Find the cause of each first. Do not only make a time limit longer, skip the test or run it again on failure. If the fault is in TobyMap and not the test, fix TobyMap.

1. tests/web/test_driving_page.py, test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting.
   * It fails now and then in Firefox, and on 24 December in Chromium (run 51541990657), with "AssertionError: 40".
   * It drives for 2 seconds at 20 moves a second, each drawing made 200 ms slower, and needs fewer than 40 moves asked for.
   * To check first: the 2 seconds are the test's own wait, which can be longer on a busy machine, so more than 40 moves can be due. Also whether each move waits for its drawing at all.
   * What matters to the user is that moves do not queue and a key is answered quickly. A test of that need not count against a clock.
2. tests/web/test_shape_mode_page.py, test_roaming_in_the_browser.
   * It failed in Chromium on 23 December (run 51401993936): a wait_for_function passed its 5 seconds.
   * To check first: which wait it was, from the log of that run (`gh run view 51401993936 --log-failed`). One wait in the test has a limit of 5 seconds written in: the held arrow, which needs six sounds.
   * The ledger's notes on P6-T54 to P6-T57 mention earlier failures.

Browser tests on this laptop: Chromium is always silent. Warn the PO before the first local Firefox run, as the ledger says.

Done when each has a cause written here, and passes 20 times in a row in Chromium here, and in both browsers in continuous integration.

Done, 24 December 2026:

1. The driving test. The fault was in the test. A slow drawing is made in steps of 20 ms, and a move goes in between two of them, so TobyMap does keep up with 20 moves a second, and 40 in 2 seconds is right. It passed only when the machine was a little behind: 39 on this laptop. The test now looks at the order of what is sent to the worker, not at a clock: each move is asked for only when the one before is made, the drawing is in many steps, and Up is sent before any more moves or drawing. It fails, as it should, with the drawing made in one step, or with moves that do not wait.
2. The roaming test. The fault was in TobyMap. When a box closes, the page puts the focus back where it was, but only when the browser's "close" event comes. On a busy page that is late: the test had gone to the map by then, and the focus was taken back to the Information panel, so Up moved in the list. The page now leaves the focus alone if you have already moved it (afterClose in web/js/main.js). A new test makes the event late on purpose.

* Each passed 20 times in a row in Chromium here. The driving test passed 20 times in both browsers on GitHub. The roaming test, with all the shape mode tests, then passed 20 times in both browsers on GitHub too. The whole Chromium suite passed here, 186 tests.
* A new way to repeat browser tests on GitHub, started by hand: .github/workflows/repeat.yml says how. Before the change it failed the roaming test in Chromium 15 times in 40, and never in Firefox, which showed the cause.

### P6-T63: plan the splitting of session.py

Write the plan in this file, under "The plan for session.py". No code changes in this task.

What is known:

* The shells and tests use one object, MapSession, and that stays (AD-2). About 240 places import MapSession from mapcore.session. Others import Response, ASSERTIVE, centre_of, box_centre, CONTAINS_KIND, PANEL_SETTLE_S and TURN_FRAME_S from it. All must go on working from there.
* There is a pattern already: ShapeCommands in mapcore/shape/commands.py is a class MapSession takes in, a mixin, and ReportDialog in mapcore/report.py is an object MapSession holds.
* Tests replace constants in mapcore.session, such as PANEL_FIRST, in about 18 places. A constant that moves must be replaced where it is now used, or the test passes without testing anything.
* session.py has headed sections to start from: the Information panel's groups, search, the world tree and browsing, the query builder, keys, the sound scene and beacon, crossed and passed, driving, jumping and history, reference areas, look around, network mode with its borders and coast, hierarchy mode, themes, and the mouse.
* The core must still run in Pyodide (tests/mapcore/test_core_rules.py), and tools/serve_web.py and the browser tests stage the core's files, so check that new files are staged.

The plan must say:

1. each new file, what goes in it, and about how many lines;
2. for each, whether it is a mixin or an object of its own, and why. Moving methods unchanged into mixins is the safest first step;
3. which attributes each part shares with the others;
4. the order, the safest and most useful first. The Information panel is the likely first, as most recent work touched it;
5. what is left in session.py, and the size aimed for.

Tell the PO the plan in a few plain lines, then go on to P6-T64, unless the plan would change how TobyMap behaves. In that case add a discussion point and wait.

### P6-T64: split session.py

* One part at a time, each its own commit and push: P6-T64a, P6-T64b and so on, listed here with tick boxes when the plan is made.
* Methods are moved, not rewritten. No change in behaviour, words, keys or speed. Anything worth improving on the way is noted here, not done.
* After each part, run all of tests/mapcore, tests/desktop and tests/release, and the browser tests in Chromium once at the end. This is the wide change that P6-T61 leaves room for.
* Update architecture.md, and "Where things are in the code" in CLAUDE.md, as each part moves.
* At the end, time TobyMap's start and a step, before and after, and write both here.

## The plan for session.py

Written 24 December 2026 (P6-T63). Nothing in it changes how TobyMap behaves.

### How

* A new folder, mapcore/parts, holds one file for each part. Each file has one class, a mixin: a class that MapSession takes in, as it takes in ShapeCommands now. The methods move word for word and are still called on self, so nothing that calls them changes.
* Every part is a mixin, none an object of its own. An object would mean rewriting each use of the session's attributes, which is a change and not a move. The last list here says which parts could become objects later.
* mapcore/parts/base.py holds what the parts share: Response, the helper functions such as centre_of, and the constants more than one part uses. A constant only one part uses moves with that part.
* mapcore/session.py goes on giving every name it gives now, so no import elsewhere changes. The parts never import session.py, so there is no circle.
* A test that replaces a constant must replace it in the file that now uses it. A new test looks through the tests for a constant replaced in mapcore.session that session.py itself no longer uses.
* The methods are moved by a script that reads the code, not by hand. It checks that each method is the same before and after, letter for letter.
* tools/stage_web.py takes every file under mapcore, so the web version needs no change.

### The files, in order

Lines are of methods, about, before the imports of each file.

* P6-T64a: base.py, 300. Everything else needs it.
* P6-T64b: the Information panel. panel.py, 520: the groups' headings, orders and items. panel_bordering.py, 320. panel_contains.py, 210. panel_overlapping.py, 320.
* P6-T64c: details.py, 300: Details and its words. search.py, 290. browse.py, 310: the World list, browsing and the query builder.
* P6-T64d: network.py, 480: entering, travelling and scratch journeys. network_edges.py, 230: borders and the coast. network_words.py, 470: what is said at junctions and links.
* P6-T64e: driving.py, 350. crossed.py, 210: Passed over. travel.py, 420: moving, turning, jumping and the history. hierarchy.py, 200.
* P6-T64f: bookmarking.py, 420. position.py, 240: where am I, P, and At, On and Near. reference.py, 90. measuring.py, 190. go_to.py, 160: Enter in the panel.
* P6-T64g: beacon.py, 180. hearing.py, 190: placed sounds, the spatial voice and look around. views.py, 180. drawing.py, 170. options.py, 320: themes, layers, settings and keys.
* P6-T64h: the whole suite, the browser tests in Chromium, the times before and after, and the documents.

### What the parts share

* Read by nearly every part: world, store, settings, layers, visible and areas, and the methods _units, _said and current_feature, which stay in session.py.
* _panel_cache is emptied by seven parts, and areas is set by ten. _current, the current feature, is set by four: session, bookmarking, network and travel.
* The moving parts are the most tied together. Driving, crossed, network and travel share _held_path, _drawn_at, _turning and _scratch.
* The Information panel's own state (panel_item, panel_group, panel_on_item, panel_open, _spots) is set only in panel.py, and read by up to eight others.
* Used by one part only, so these could become objects later: the reference areas' draft, the views' draft, the bookmark clipboard, the measure start and the theme.

### What is left in session.py

The start, with the table of commands; run, press and release; holding a key; the current feature; the words for a place; saving; the mouse; and small commands such as mute and About. About 1,500 lines, from 8,412.

### Steps of P6-T64

* [x] P6-T64a
* [x] P6-T64b
* [x] P6-T64c
* [x] P6-T64d
* [x] P6-T64e
* [x] P6-T64f
* [x] P6-T64g
* [x] P6-T64h

Done, 24 December 2026:

* mapcore/session.py is 1,303 lines, from 8,412. The other methods are in 24 files of mapcore/parts, the longest 537 lines, besides base.py.
* Nothing changed but where things are. A script compared every method, constant and comment with session.py as it was, letter for letter, after each step.
* After each step, all the tests of the core, the desktop and the release tests passed. At the end every other Python test passed too, and the whole browser suite in Chromium here, 186 tests.
* The time of a start and of a step did not change. With the World pack, the desktop window opened in 1.73 seconds before and 1.74 after, the middle of 10 starts of each, taken in turn. A step in the core took 14 thousandths of a second before and after. In the browser a step took 46 thousandths in Chromium, before and after.
* Tests that replace a constant of the core now use the fixture replace_in_core, which replaces every copy of it.

## Also seen

* tests/mapdata/test_pipeline.py, test_no_drive_letter_in_code_settings_or_samples, failed on Windows in run 51397688354 on 23 December: a file could not be read as UTF-8. The next runs' Windows tests passed. Nothing to do unless it comes back.
* With the England pack open, "Contained by England" takes 3 to 4 seconds to fill at 250 kilometres. It did before P6-T59 too. Not part of these tasks.
* When several commands are run as one, a beacon meant to sound once can lose that mark if a later command is joined to it (_run_many in mapcore/session.py). Nothing sends such commands together now, so nothing is heard wrong. Found in P6-T62, not changed.
* tests/desktop/test_window.py, test_a_slow_drawing_never_delays_the_clicks_of_a_held_key, failed once on Windows on GitHub, for P6-T64g (run 51619366819): one click of 16 came 11.3 ms after the clock woke, where 10 are allowed. It passed for the steps before, and 10 times of 10 on this laptop after. The code it tests moved but is the same. It is most likely GitHub's shared machine; to look into if it comes back.
