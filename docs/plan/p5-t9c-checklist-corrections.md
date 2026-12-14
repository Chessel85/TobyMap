# P5-T9c: corrections to the Phase 4 web checklist

These are the three mistakes in the Phase 4 web checklist (docs/checklists/phase-4-web.md), found in your results of 7 December 2026. The steps below are worded as they must be in the Phase 5 web checklist (P5-T12b). The Phase 4 file is left as it was, as the record of what you tested.

## Step 3.6: be at 25 kilometres first

A town is one point, so going to it keeps the scale you have. The step failed because the scale was not 25 kilometres. In the Phase 5 checklist, the search section starts with its own step, before any search:

* Go to 51.06,-1.31 with Ctrl+G, then set the scale to 25 kilometres and check you hear "Scale 25 kilometres".

The step then reads:

* Press Enter on the first result. You hear "Winchester, England, United Kingdom. Scale 25 kilometres."

## Step 4.4: Guernsey's wording

Guernsey is said as "crown dependency of the British Crown", not "country". That is the approved wording, held in the tests. The step reads:

* The third item is "Guernsey, crown dependency of the British Crown, centre 2.2 kilometres west".

Step 4.5 names the same item, so it reads:

* Press Enter on "Guernsey, crown dependency of the British Crown", then F4 for Details. Details has "Official name: Bailiwick of Guernsey, OpenStreetMap".

## Step 3.10: why it repeats step 3.9

Step 3.10 is not the same check as 3.9. Step 3.9 closes the Search dialog with its Cancel button. Step 3.10 closes it with Escape, to check that a dialog closed that way also leaves the Search group as it was. Escape is never required (ACC-7), so the button is the main way, and Escape is the second.

In Firefox, the first Escape leaves focus mode in the screen reader, and the second Escape closes the dialog. The step says so:

* Press Ctrl+F, type hampshire, wait, and press Escape. In Firefox with NVDA the first Escape leaves focus mode, so press Escape a second time if the dialog is still open. Then press Shift+7: the Search group still has the Winchester results.
