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
* [ ] P6-T62: fix the two unreliable browser tests.
* [ ] P6-T63: plan the splitting of session.py.
* [ ] P6-T64: split session.py.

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

Not written yet: P6-T63.

## Also seen

* tests/mapdata/test_pipeline.py, test_no_drive_letter_in_code_settings_or_samples, failed on Windows in run 51397688354 on 23 December: a file could not be read as UTF-8. The next runs' Windows tests passed. Nothing to do unless it comes back.
* With the England pack open, "Contained by England" takes 3 to 4 seconds to fill at 250 kilometres. It did before P6-T59 too. Not part of these tasks.
