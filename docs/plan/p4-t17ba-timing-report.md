# P4-T17ba: timing the report of a long list

Written 2 December 2026. The task says the report is timed first, before the desktop and web dialogs are written, and that work stops if the timing fails. It failed on the desktop by a small margin, so the dialogs were not written. This note says what was measured, why it is slow, and the choices.

## What was measured

The Baltic Sea's shores in the world pack, read cold (no feature record read before), with tools\time_report.py. The world pack now lists 30,285 features on the Baltic's shores, not 29,972.

* Building the report, nearest first: 1.07 seconds. Over the limit of 1 second.
* Sorting by bearing: 0.003 seconds.
* Sorting by name: 0.11 seconds.
* Sorting by distance again: under 0.001 seconds.
* Filtering by the letter a: 0.003 seconds (23,147 of 30,285 shown).

Sorting and filtering are fast. Only the building is slow. The browsers were not timed: Pyodide is slower than the desktop, so they would be further over.

## Why building is slow

Building the report has three parts:

* Finding each feature's feature number and its bounding box in the feature table: 0.14 seconds.
* Reading the feature records, for their names: 0.82 seconds.
* Choosing each name as the Names setting says: 0.02 seconds.

A feature record is stored in a feature group chosen by its identifier, not by where it is. So the Baltic's islands are spread across every one of the world pack's 2,394 feature groups, and every group must be read and unpacked to find their names. That is most of the pack's feature records. Unpacking them alone takes about 0.3 seconds.

The search index does not help: it is filed by the first letters of names, so reading every name from it means reading the whole index.

## The choices

### 1. Names read only when needed (recommended)

The report opens with distance and bearing only, which need no feature record: about 0.15 seconds. The rows in view read their own names, about 25 at a time. The rest of the names are read while the dialog is open, in the background on the desktop and while the worker is idle on the web, so they are usually ready before you choose name order or type in the filter. If you choose name order or filter before then, you wait for the rest to be read: about 1 second on the desktop, and more in a browser. The timing rule would become: open, and sort by distance or bearing, each under 1 second; sort by name and filter under 1 second once the names are read.

### 2. A names record in the pack

The build writes each feature's names into a small record of their own, in feature number order, so the report reads a few megabytes instead of every feature record. This should meet the 1 second rule in every case, but needs a change to the build and the rebuilds, so it would wait for them.

### 3. Both

Choice 1 now, and choice 2 with the rebuilds.

## What was kept

The parts that do not change what you hear were kept and committed, so either choice can build on them:

* mapcore/report.py: the report's items, their order and filter.
* Pack.features_of in mapcore/packs/pack.py: many feature records read at once, each feature group once.
* Store.names_and_boxes in mapcore/store/store.py.
* tools/time_report.py: the timing above, or with --made-up N for made-up items.

Nothing is changed in the Information panel, and the limit of 500 items is still in place.

## After choice 1 (P4-T17ba1, 2 December 2026)

The same Baltic, cold, on the desktop, with names read only when needed:

* Opened, nearest first, no name read: 175 milliseconds.
* The first 25 rows' names: 5 milliseconds.
* Bearing order: 3 milliseconds.
* Every name, read in the background: 805 milliseconds.
* Name order, once the names are read: 112 milliseconds.
* Filtered by a: 3 milliseconds.

Each is under 1 second. The browsers are timed in P4-T17ba3.

## Web times, Baltic Sea, 3 December 2026 (P4-T17ba3)

Taken with tools/time_report_web.py on the world pack of 27 November (E:\osmdata\tobymap\output\world\world.pack), largest Run report line under the Baltic Sea: 29,972 items. The world pack installed in the PO's TobyMap packs folder (8 November) has no search index, so searching in it finds nothing; that was the cause of "Nothing found". The tool had also looked for row 0 after Page Down; row numbers are absolute, so that is fixed.

Chromium:

* Opened, with its first rows: 209 milliseconds.
* Two presses of Page Down, straight after opening: 3,209 milliseconds. Over 1 second.
* Order by name: 4 milliseconds. Filter by a: 84 milliseconds.

Firefox:

* Opened, with its first rows: 225 milliseconds.
* Two presses of Page Down, straight after opening: 2,454 milliseconds. Over 1 second.
* Order by name: 6 milliseconds. Filter by a: 75 milliseconds.

Cause: with REPORT_PAUSE=60000 (a minute's wait before Page Down) Chromium's Page Down takes 31 milliseconds. The slow Page Down is the worker busy reading the names in one call (report_names_now, run when idle), which cannot be interrupted, so the request for new rows waits behind it. The desktop reads names on a thread, so it does not have this.

Choices: read the names in the worker in small steps (for example 500 items at a time, each call returning so rows can be asked for in between); or leave names to be read only when the order by name or the filter needs them. The first keeps the 1 second rule everywhere.
