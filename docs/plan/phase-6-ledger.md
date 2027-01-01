# Phase 6: progress ledger

The record of work on docs/plan/phase-6.md. The plan's tick boxes say what is done; this ledger says how, and where things stand.

## Current state

1 January 2027: P6-T122 done, at the PO's word (PLT-3, PCK-5): TobyMap 2027.1.0 is released on GitHub (tag v2027.1.0) and the website is published, both from commit 5ae3191, with continuous integration green on every job, the Mac too. It reads pack format 6, and no pack changed. Everything noted below as waiting to be published is now published.

* Checked: both files downloaded again from GitHub and their checksums compared; the self-test of the built program and of the unzipped portable version, with the World pack; the live website in Chromium and Firefox, which starts with no errors, offers the World pack and the guide, and lists the four packs.
* Not checked: a pack installed from the live website this time, the installer run on the PO's laptop, listening with NVDA, and Edge, Safari and VoiceOver (P6-T125).
* The release page explains the Windows warning, as the installer is not signed. The fuller guide (P6-T116) is still to do.

1 January 2027: P6-T117 changed at the PO's word (SCP-1, DP345): Report a problem opens a GitHub issue form, .github/ISSUE_TEMPLATE/problem.yml, with the version and the packs in use filled in by field id. GitHub's send button cannot be renamed and no Cancel button can be added. The published website and released desktop version open the older page until they are next published.

1 January 2027: P6-T118 (PCK-4) and P6-T121 (DAT-9, SCP-4) done; P6-T119 dropped at the PO's word. navigator.storage.persist is called from the page, as a worker cannot (web/js/main.js, keepPacks); nothing waits for its answer. packStatus gives "kept", and the pack manager says it after the space left. packaging/THIRD_PARTY_NOTICES.txt is now also the source of web/help/licences.html, by tools/make_help_pages.py, so run that after changing it. P6-T127, one copy of the packs for every browser, was dropped at the PO's word. P6-T117 (DP345) done: Report a problem in Help opens GitHub's new issue page, with no email address; the questions in it are in templates.yaml, dialogs.report_body. Pushed at the PO's word on 1 January 2027; the website itself is not published again.

1 January 2027: the search half of P6-T123 done, at the PO's word (SRB-1): a kind word typed, such as "island", puts features of that kind first among those of the same name (Query.same and Store._also_island). No pack changes. Louisville in Kentucky is still to do. Of the searches tried on the World pack, "mont blanc" still gives other places first, as the mountain is named "Mont Blanc / Monte Bianco".

1 January 2027: a place held as a point in one pack and an area in another is listed once in a search, as the area (P6-T123, SRB-1; SearchCommands._one_place). Rule agreed with the PO: same name, same Wikidata number, point inside the area. Tried on 34 names with the World, England, Louisville and San Diego packs: every pair with the same number was one place. With a number missing, name and position alone would have joined a post office to Louisville, so the two must then be of the same type.

1 January 2027: P6-T123 done (INF-4): Contained by lists an area's cities and towns whatever the view, by population (ContainsGroup._places_inside, Store.largest_places). Kentucky is fitted in a view of 1,000 kilometres, and towns are shown only at 500 or closer, so it did not say it held any; 17 of 24 states and countries tried were the same. At the PO's word, hierarchy mode's Down offers the same first 25: "Cities and towns: first 25 of 110, by population".

What is next, 1 January 2027, none of it started and each waiting for the PO's word:

* Suggested next: P6-T126, two or three blind people who have never used TobyMap try it, before any wider announcement.
* P6-T124, slow redrawing: it was parked until after the full release, at the PO's word, 1 January 2027, and 2027.1.0 is now out. The PO still thinks performance can be improved. Timings are in phase-6.md.
* Reporting a problem stays on GitHub, now with a form. The PO turned down the other ways; do not suggest them again.
* Firefox's question about keeping the packs: the PO installed a pack in Firefox, 1 January 2027, and was not asked. The cause was not looked for; the PO is not worried about it.
* For the PO to try: the Report a problem form on the real GitHub page, with NVDA.
* Not done for P6-T114 to P6-T121: the installer built, the guide's first journey walked with the World pack, and listening with NVDA.
* tests/desktop/test_window.py, test_a_slow_drawing_never_delays_the_clicks_of_a_held_key, can fail when other test runs load the laptop; alone it passes.

1 January 2027: P6-T115 done (ACC-3, ACC-7): the welcome. help.welcome gives a question box with a check box, "check" in the dialog, and help.welcome_answer is told of either button. It is asked at each start until "Do not show this again" is ticked, which switches off the setting offer_guide (Movement tab, "Offer the Getting started guide on start"); Reset all settings brings it back. One question at a time: with no World pack it follows that question, by "then" in the dialog, and the offer of a newer pack waits for its answer. Next by the plan's order is P6-T118.

1 January 2027: P6-T114 done (ACC-3, NAV-2, NAV-13). The PO read the draft, changed it, and approved the wording after a review. The words are in docs/user/getting-started.md; tools/make_help_pages.py makes web/help/getting-started.html from it, kept in git, and a test holds the two together. Help, Getting started opens it: the website's own copy, or on the desktop the copy installed with TobyMap, so no connection is needed. At the PO's word TobyMap now first starts in London, in place of near Buckingham, with a view of 1,000 km and a step of 100 km, in place of 10 km and 100 metres (mapcore/defaults.yaml); only a new installation or Reset all settings meets them. The journey, London to Germany, was walked through the core with the World pack alone; it has not been walked in the window or a browser. The published website and released desktop version have none of this until they are next published. Next is P6-T115, the welcome on the first start.

1 January 2027: next is P6-T114, the Getting started page, at the PO's word: draft it for the PO to read first. The whole list for first-time users, P6-T114 to P6-T126, is in phase-6.md, "First-time users". DP345, how people report a problem, is open. The PO said no to publishing the website again for P6-T113 alone; it waits for a later publish.

1 January 2027: P6-T113 done, a fault the PO found (PCK-2): after removing one pack, every button of the pack manager said "Choose a pack first." Removing a pack makes the session afresh, and the new pack manager had no lines; PackManager.keep now makes them. In the core, so both versions have it. The published web page and the released desktop version have the fault until they are next published.

1 January 2027: P6-T112 done, at the PO's request (PLT-3, PCK-4, SON-3): the web version is published at https://chessel85.github.io/TobyMap/, from commit 07de560, with the spatial voice and no pack. It changes only when pages.yml is started by hand; the steps are in docs/developer/releasing.md.

* Checked on the live page in Chromium and Firefox: it starts with no errors, offers the World pack, lists the four packs, and installs Louisville from Hugging Face in 3 seconds. The World pack was installed in Chromium from a copy of the site on the laptop, in 36 seconds.
* Not checked: Edge, Safari, and the spatial voice by ear on the live page.
* The page says TobyMap 2026.2.0, though it holds the Phase 6 work since that release.

1 January 2027: P6-T111 done, at the PO's request (PCK-2, PCK-4, DAT-9): the web version's packs are on Hugging Face, in the public dataset Chessel85/TobyMap, and the web catalogue address in mapcore/defaults.yaml points there. No pack changes.

* The World, England, Louisville and San Diego packs, the same files as on GitHub: each size and checksum compared on Hugging Face before catalogue.json was put there. Its web addresses are Hugging Face's; the desktop ones are still GitHub's. The dataset's page gives the licence and every credit held in the packs.
* Done by hand, as `mapdata publish` is still to do. The key that can write is the PO's user environment variable TOBYMAP_HF_TOKEN. HF_TOKEN is another key, which can only read.
* The browser tests empty the web catalogue address in their staged copy of the core, so they use no network.
* The PO installed from Hugging Face in Firefox, with the page served on the laptop, and it worked. Not tried in Chromium from Hugging Face; the pack manager's own browser tests pass in both.

31 December 2026: P6-T110 done, by the PO's decisions (NAV-2, NAV-13, SCP-7, USR-3, VIS-1): the scale is said as the view, the distance across, twice the stored zoom_m, from one place, words.view_text; zoom in and out are what you do; Minimum view and Maximum view in the layer and bookmark range dialogs; map views are map types. The Alt key of the bookmark manager's range button went from C to V, with its new name, View range. Nothing stored changed, and nothing measured. The data manager's settings, tools and reports still use the scale, half the view. The commit before it, to go back to, is d1accbd.

31 December 2026: P6-T109 done, at the PO's request (SCP-7): in a layer's settings, the scale range is "Closest scale shown" (No limit, then the smallest distance up) and "Farthest scale shown" (No limit, then the largest distance down), on the desktop and in the browser. The core sends the second list as "zooms_farthest". The bookmark manager's scale range dialog keeps "Show from" and "Show up to", both from the smallest distance up. The PO wants to discuss scale more later. No pack changes.

31 December 2026: P6-T108 done, at the PO's request (NAV-1, NAV-14): with Num Lock on, the number pad's digits step over the map in eight directions in north-fixed, on the desktop and in the browser. A diagonal step is one step size long along a constant bearing, so the opposite digit comes back. In cardinal and free facing, hierarchy mode and network mode, 8, 2, 4 and 6 are the arrow keys and the corners do nothing. A drive in north-fixed can go diagonally, and any of the digits stops a drive. Shape mode's own digits are as before. No pack changes.

31 December 2026: P6-T107 done, at the PO's request (NAV-12): Type a bearing opens with the bearing you face now in the box, in whole degrees as H says it, all of it chosen, in both versions. No pack changes.

31 December 2026: P6-T106 done, at the PO's request (SRB-1): a continent's search result says its name and "continent" only. The packs hold up to three countries partly in it after its name; Store.search leaves them out, so both versions have it with no new packs. A continent is also no longer found by typing one of those countries after its name. The build's correction is fourth on the list for pack format 7 (phase-6.md). No pack changes.

31 December 2026: P6-T105 done, at the PO's request (INF-10): Ctrl+S in Within does nothing and says nothing; and Contained by, Overlapping, Passed over and Bookmarks have no order of their own, so their headings say none and Ctrl+S on them does nothing. Each subgroup always says its own order. Bordering keeps an order for its neighbours, apart from its Shores and Coast. The PO also asked why Overlapping Asia showed only Run report: it is DP231, which lists only what is in the map window; the PO decided to keep it so (DP344). No pack changes.

31 December 2026: P6-T104 done, at the PO's request (INF-10, NFR-1), after P6-T103: Within is always smallest first, and Ctrl+S there says so; areas can be sorted smallest first and lines shortest first, in the panel and in Run report; and a subgroup of more than 25 items closes when what it lists or its order changes, unless the panel's focus is in it. The core now keeps which subgroups are open (MapSession.open_subgroup), so a closed one in Contained by, or in the shores of a lake or sea, is not read or measured. In Overlapping, Passed over and Bookmarks a closed one lists nothing, but the work is as before. A move with Asia's Contained by open by name, on the desktop: 1.4 seconds with every subgroup open, 0.85 with one, 0.15 with the long ones closed. No pack changes.

31 December 2026: P6-T103 done, at the PO's request (INF-10, INF-4): every group of the Information panel starts nearest first, and a list of more than 25 is sorted whole before its first 25 are shown. The PO found Malaysia missing from Asia's countries by name: the nearest 25 were picked first and only then put in name order. The order chosen is kept for the session and forgotten by Reset all settings. Two orders were left: a bookmark list marked as a route starts in route order, and Left and Right in hierarchy mode go round neighbours clockwise. On the PO's laptop, by name on the desktop: Asia 1.3 to 2.2 seconds, the Baltic Sea's shores 1.5 to 3.2, England 0.1. Not timed in a browser. In the core, so both versions have it. No pack changes.

31 December 2026: P6-T102 done, at the PO's request (NAV-5, INF-1): in Details at a junction in network mode, the line for the way you came says where it leads, as the other lines do. Only the words changed, in the core, so both versions have it. No pack changes.

31 December 2026: P6-T101 done, at the PO's request (NAV-5): in network mode, the way you came says its distance and where it leads, as the other links at a junction do. Only the words changed, in the core, so both versions have it. No pack changes.

31 December 2026: P6-T81 done, at the PO's request (INF-1, NAV-5, DMT-1): the World, Louisville and San Diego packs built again, so each country's own words for its levels are in them. Pack version 2026.6.2, format 6. Tried by the PO and published the same day, at the PO's word.

* Published by hand, as `mapdata publish` is still to do: each pack uploaded under a temporary name, downloaded again and its checksum checked, then swapped with the old one; the swap and the new catalogue.json took 5 seconds. England stays at 2026.6.1. The release notes say what is new.
* The three packs are in the PO's desktop packs folder too. browseAll.bat opens browse-2026.6.2 in the data folder's tobymap folder, which has these three and England; browse-format-6 is removed.
* Times, 3 workers: World 4 hours 35 minutes, Louisville 3 minutes, San Diego 5 minutes. No restarts.
* World: 119 of 119 check places and 7 of 7 other checks passed. No feature added or lost; 227 areas of land in no county are renamed with their country's word, such as "Part of Sabah in no district".
* Looked up: Kentucky and New South Wales are states, Alberta a province, Guam a territory, Louisville a city.
* 9,016 of the World's 64,722 areas are in levels with no known name, so are first-level or second-level divisions. They are listed in "world quality names of levels.csv".
* The World pack's "What's new" text now tells of the level names.
* The writing stage logs nothing for up to 50 minutes while it measures the areas, and for 100 minutes while it makes the feature records. That is not a stall if the workers are busy.

30 December 2026: P6-T100 done, at the PO's request: the design for rivers with width, docs/plan/p6-t100-river-width-design.md, after two trial packs. Nothing in TobyMap or its published packs has changed.

* Decided by the PO: a river is one feature, however it is drawn, so search finds one river. Saying that you have left a river comes later.
* It goes into pack format 7, third on the list in phase-6.md, as a feature with both a line and an area is new.
* The trial packs, trial-river-areas-england (7.51 MB) and trial-river-areas-world (2.39 MB), are in the output folder, not published. Their short cut is a second feature in the Lakes layer.
* New stages for trials: kept-features and river-areas. Tests: tests/mapdata/test_river_areas.py, and the pipeline, coverage, paths and OpenStreetMap reading tests, 101 passed.
* Open for the PO: DP342 and DP343.
* The one failure in continuous integration, on P6-T98, was GitHub having no Mac runner to give, not a test.

30 December 2026: P6-T99 done, at the PO's request (SCP-6, SCP-7): "Settings for this layer" is unavailable on a group's heading in the Layers list, except on Bookmarks. The words "Choose a layer first" are gone, as nothing says them now.

30 December 2026: P6-T98 done, at the PO's request (SCP-6): the Layers list opens on the heading of its first group, Boundaries, and no longer on Countries. A small change in each shell, as each builds its own tree.

30 December 2026: P6-T97 done, at the PO's request (TCH-5): what a line's main route passes, said on the drives and the trace and listed in the Measures group. All in the core, mapcore/shape/along.py: look() finds it in the background after the measures, plan() chooses what there is time to say.

* Tried on the England and World packs together (South West Main Line, M3, Thames, M60) and the World pack alone (Danube, Mississippi, Trans-Siberian Railway).
* Ready about 1 to 2 seconds after Ctrl+I with the World pack alone, and about 5 seconds with both packs, on the laptop.
* Weak spots in the data, not in shape mode: some districts in Russia have no English name, so they are said in Russian; a county can be named for a town and hold others, such as "Bournemouth, Christchurch and Poole".
* The PO was asked about thinning the scan's cells where a line runs along a row boundary, and said not to worry about it.

30 December 2026: P6-T96 done, at the PO's request (TCH-5): shape mode on a road, a railway or a river. The main route is found in mapcore/shape/line.py; a line's own words are under shape_mode, line in templates.yaml, used in place of an area's words of the same name.

* Checked on the England and World packs. Main routes: M3 93 kilometres, M4 188, M60 a ring of 56, M25 183 and nearly a ring, South West Main Line 229, Thames 335 (Wikidata says 334), Danube 2,794, Mississippi 3,655.
* Ready in 0.2 to 0.4 seconds for the M3, M4 and M60, and in about a second for the Thames and the South West Main Line, which are worked out in the background. The slowest to work out, once read, was the Trans-Siberian Railway, about a second.
* With a line as the current feature, Ctrl+I used to show the area there. Now it shows the line; Enter on the area in Within first gives the area.
* The equator and other lines round the globe are left out: Ctrl+I there shows the area, as before.
* Weak spots in the data, not in shape mode: the West Coast Main Line has 19 gaps, one of 39 kilometres, where its tracks have other names; the Kennet and Avon Canal is at least six features.

30 December 2026: P6-T95 done, at the PO's request (SON-3): the setting voice_also_speak is now named "Speak spatial labels through screen reader". Also mended: the browser test of Home and End in every number box, which failed in continuous integration for P6-T93 and P6-T94, as the beacon's number boxes are disabled while it is off. The test now ticks the beacon first; TobyMap itself was right.

30 December 2026: P6-T94 done, at the PO's request (SON-3, SON-10): the setting voice_panel, "Spatial voice: say each item in the Information panel", off at first. All in the core: panel.select gives Response.voice, which both shells already play.

* The words are those of Space, without the item's sound before them, and nothing extra goes to the screen reader or Braille, which read the item themselves.
* Items with no place, such as headings, are not said. Shape mode is left as it was.
* While the voice is still starting, moving through the panel does not say so; Space still does.
* The web version sends panel.select twice for each item, as it is moved to and as it takes the focus, and the second stopped the voice. A repeat of the same item now leaves the voice alone.
* "Orientation beacon on" in Settings is now "Orientation beacon".

30 December 2026: P6-T93 done, at the PO's request (SON-10): in the Sound tab, the orientation beacon's volume, interval and file controls are disabled while it is unticked, and Tab goes straight to where it comes from. The settings file says so with "needs", which both shells follow, beside "under", which keeps a control in the Tab order.

30 December 2026: P6-T92 done, from the PO's report (SON-8, ACC-1): NVDA said "Orientation beacon, file grouping" before the beacon's file box. The label was given to what holds the box and its buttons, so Qt named that too; it is now given to the box alone. The Earcons tab already did so. Desktop only, and to be heard by the PO with NVDA.

30 December 2026: P6-T91 done, at the PO's request (SON-10): the orientation beacon's settings in the Sound tab have short names, "Orientation beacon, volume", "Orientation beacon, interval" and "Orientation beacon, file". Only the words changed.

30 December 2026: P6-T90 done, at the PO's request (SON-6, SON-8): short names in the Earcons tab, "Moved, volume", "Moved, file" and "Moved, default". The words "The default sound" in an empty file box are gone. The orientation beacon's file in the Sound tab uses the same controls, so its button is now "Orientation beacon, default" and its empty box says nothing more; its other labels are as they were.

30 December 2026: P6-T89 done, at the PO's request (SON-6): in the Earcons tab, an earcon that is off has its volume and file controls disabled, so Tab goes from the list straight to OK, on the desktop and the web. This reverses P4-T17p for this tab only. The kinds of stop in the Network tab, and buttons elsewhere, still stay in the Tab order, said "unavailable". The number box and text box kinds in desktop/unavailable_button.py had no other use and are gone.

30 December 2026: P6-T88 done, at the PO's request (INF-2): the first item of a neighbour opened in Bordering is "Nearest point", not "Its border". Only the words changed.

30 December 2026: P6-T87 done, at the PO's request (NAV-5, NAV-6): the distance moved in network mode starts with "Moved", on Up and on Down.

* The answers of the format 6 sample packs were made again for the new words. They also take in the extra lines of the drawing at 500 metres, from bridges (P6-T85) and tunnels (P6-T86), which had failed continuous integration since P6-T85. The sample packs are unchanged.

30 December 2026: P6-T86 done (DP340, VIS-1): tunnels and culverts on the drawn map, in mapcore/render/tunnels.py. No change to the packs or the shells.

* Networks.bridges is now Networks.sections, with each stretch's category. What fits a stretch onto the drawn line moved to mapcore/render/fitting.py, for bridges and tunnels both.
* A tunnel can be longer than the map, so its shape is first cut to the same area as the lines. Without that its ends are nowhere on the drawn line.
* The network ends a tunnel at each junction. Stretches that meet are joined, and an end with another tunnel just beyond it has no bracket.
* At eight places on the England pack, 2 of about 700 wholly in view were not within 20 metres of their drawn line, and stay ordinary lines.
* Some railway tunnel links have no feature in the pack (132 near Bank, in London), so nothing says which drawn line they belong to.
* Seen on pictures from the England pack: King's Cross, Winchester, Hindhead and Southampton. Not looked at in a browser.
* Time: about 10 to 115 milliseconds more for a drawing at a scale of 2.5 kilometres or closer, the most at Bank. It is in short steps, so a key is not held up.
* A test must ask Networks.sections for a small area only: the whole world is millions of network records.

30 December 2026: P6-T85 done, at the PO's request (VIS-1): bridges on the drawn map, in mapcore/render/bridges.py.

* From the network's bridge stop points, which have a length; a river's stop point under a bridge has none. The crossings list was not used, as it never has a feature crossing itself.
* The network's line is up to tens of metres from the drawn one, and some slip roads have the motorway's identifier though the map does not draw them. At first 34 of 86 bridges at Spaghetti Junction were over 5 metres out. Each is now fitted onto the drawn line, or left out beyond 20 metres: 1 of 197 at four places is over 5 metres out.
* Seen on pictures from the England pack: Bitterne Road West, Spaghetti Junction, Winchester, and the M27 and M3. Not looked at in a browser.
* Time: about 10 to 40 milliseconds more for a drawing at a scale of 2.5 kilometres or closer.
* Not cured: which of two bridges is higher. The pack does not keep OpenStreetMap's layer tag; keeping it is on the list for format 7 (phase-6.md, "For a future format 7").


29 December 2026: P6-T84 done, from the PO's notes on the layers list (SCP-6, SCP-7, USR-3): a check box for each group, and the bookmark lists in the Bookmarks group.

* A group's switch is kept among the layers' changes, and in a view of your own, as {"group:Water": {"on": False}}. Choosing a view clears it, as it does the layers' changes. Layer.on is whether the layer is shown; Layer.ticked is its own switch.
* The Bookmarks group's box is the Bookmarks layer's own switch, so choices already saved still work. Its settings open from the heading.
* A bookmark list changed there goes to the bookmarks file, by layers.set with "bookmark_list:0".
* In a browser, a click on a heading's words now ticks its box; a click on its arrow opens or closes it.
* Not tried with NVDA.

29 December 2026: P6-T83 done, from the PO's review of the Information panel (INF-10, TCH-5, VIS-1): highlight and activate are separate, as in a Windows tree.

* Enter opened and closed items at first, with "Go to West Sussex" and "All of the Hebrides" as first items. The PO found that poor, so Enter now only activates; it is silent on an item that only opens.
* A double click in either shell is panel.go with click=True, which also opens or closes an item that only opens: Response.toggle_items names each, so what a browser joins while busy does not open the wrong item.
* By touch, a neighbour, a stretch of coast, a line in Overlapping, and a group of islands open only with the arrow drawn beside them, which a phone's screen reader may not reach.
* MapSession.selected is gone. Details, W and the map are about the current feature. The renderer can still draw a highlight (scene.steps' highlight), but nothing asks for one.
* Windows 11's own highlight is #f5f5f5 on white, so desktop/panel_tree.py draws its own, in the palette's colours. The Layers list and the World list use the same tree, so they have it too; their keys and clicks are as before.
* The web's bold used to mark the highlighted item. It now marks only the active one, and the highlight keeps a pale blue when the focus is elsewhere.
* The answers of the format 6 samples were made again for the word Active; the sample packs were not.
* Not tried with NVDA or on a touch screen.

29 December 2026: P6-T79 and P6-T80 done, at the PO's word (DP301; INF-1, NAV-5): each country's own words for its levels, and the territories that keep left. The packs are not built again yet (P6-T81), so nothing sounds different until they are.

* The fallback words are given by the writing stage, not the application, so the installed England pack still says "county of England".
* `mapdata tier-names world --again` makes the names section of tiers.yaml again; names put right by hand are in corrected_names, which it never writes.
* The next build of any pack runs its network stage again, as network.yaml and network.py changed, and its writing stage, as tiers.yaml changed.

29 December 2026: TobyMap 2026.2.0 is released, from commit aa2a00e, with continuous integration green on every job, the Mac too. The World, England, Louisville and San Diego packs, pack version 2026.6.1, took the place of the format 5 ones in their releases, and catalogue.json was made from their manifests. `mapdata publish` (Part 2, section 5) is still to do: this was done by hand, each pack uploaded under a temporary name, then renamed as the old one was deleted, so the packs and the list changed within 9 seconds. The GitHub releases of 2026.1.0 and 2026.1.1 were then removed, at the PO's word, as neither can read format 6 packs; their tags stay in git.

29 December 2026: P6-T78 done, at the PO's word (PCK-5): format 5 is gone. Only format 6 is read; the prefix search records' code, the format 5 samples and answers, and 18 old packs on drive E (15 GB) are removed.

* A pack in an older format is refused with packs.older_format. It is not set aside as damaged: its file stays until the new pack takes its place, so no one upgrading keeps gigabytes of .damaged files. The World pack is offered as TobyMap starts, as when there is none.
* pack.py and mapcore/search.py changed, so the next build from the same planet file runs again from match in a regional pack, and from official-names in the World.
* Kept: the lookups of fields that a format 6 record leaves out when a feature has nothing to say in them.
* The PO's problems log of 24 December: the slow searches (over 5 seconds) were on the old World pack, which had no word list; the errors on Ctrl+Up in shape mode were cured by P6-T66.
* Seen, not cured: a search for Norfolk Island gives Norfolk in England and in Virginia first, as island is a word for the kind of feature.

29 December 2026: P6-T58b and P6-T58c done (DP335; LOC-6, DAT-10). The World pack 2026.6.1, format 6, was built on 24 December, with San Diego, Louisville and England after it.

* The quality report was read: 280 countries for 288 before, both correction rules applied, no feature without a name. The 14 parts left out of Countries are parts that the rule puts inside their country, such as Hawaii, Madeira and the Canary Islands.
* 18 places of the review were looked up in the pack, and each is where the PO's answers put it.
* The World and Louisville packs in the desktop packs folder are now format 6, their checksums checked. The PO wants no pack older than format 6 kept, so the four older files there were removed.

24 December 2026: P6-T77 done, at the PO's request (TCH-5, VIS-2): shape mode takes any colours, however close together, as the user can cope without a rule. T still opens all six together, to change several with one OK.

24 December 2026: P6-T76 done, from the PO's notes on the View group (TCH-5, VIS-2).

* shape_edge_thickness replaces shape_thick: each step is the theme's outline width again, so 1 is as before and 3 is the old thicker outline, which a saved shape_thick becomes. At 0 a line of 1 pixel in the foreground's colour stays, so that specks of islands show.
* shape_edge_colour and shape_edge_brightness are new. Settings saved before take them from the foreground, so nothing looks different until changed.
* shape.view_apply replaces shape.colours_apply, for one value or all.
* The slice lines, S and Measures.slice_lines are gone.

24 December 2026: P6-T75 done, at the PO's request (TCH-5): the optimised bounding box's ratio is the same way round as the words of Tall or wide, width to height for a wide area and height to width for a tall one, so it is never under 1. Continuous integration of P6-T71 passed on Windows and in both browsers; GitHub had no Mac free.

24 December 2026: P6-T74 done, at the PO's request (TCH-5): the box with north at the top decides which side of the optimised bounding box is its height, so both are tall or both are wide. Checked on the World pack: Micronesia 10 degrees east of north, ratio 0.032; mainland Italy unchanged. A nearly round area can still have an angle over 45 degrees, as Micronesia's largest part does, at 61.

24 December 2026: P6-T73 done (TCH-5): P6-T72 took away one measure too many, as the PO meant only those below Shape and outline. Tall or wide is back on 1, with the optimised bounding box's numbers, and is what is said on entering; Shape and outline is on 2. The other five and M stay gone.

24 December 2026: P6-T72 done, at the PO's request (TCH-5): the PO finds the ways of listening to the shape much more useful than the measures, so six of the seven went, with M. Shape and outline stays, on 1, and is what is said on entering. The slice lines (S) stay, though the tapering measure they showed is gone.

24 December 2026: P6-T71 done, agreed with the PO (TCH-5): shape mode's second measure is named Shape and outline, as its old name, Compact, solid and smooth, sounded like a finding and could contradict the words after it. What it says has not changed. Continuous integration of P6-T70 passed on Windows and in both browsers; its Mac job never started, as GitHub had no Mac free, so P6-T66 to P6-T70 still need a pass on a Mac.

24 December 2026: P6-T70 done, at the PO's request (TCH-5): the optimised bounding box's angle, width, height and ratio are always under the height in Tall or wide. Its height is its long side. The PO chose this over a measure of its own. The sentence about a slant went. Continuous integration of P6-T69 passed on Windows and in both browsers; its Mac job was cancelled.

24 December 2026: P6-T69 done, from the PO's notes on P6-T68 (TCH-5, TCH-1): shape_roam_speed went from the Sound tab to the Listen group, and the slant's words changed. The PO confirms the taskbar is covered. Continuous integration of P6-T66 to P6-T68 passed on Windows and in both browsers; the Mac jobs were cancelled, so they still need a pass on a Mac.

24 December 2026: P6-T68 done, from the PO's notes on P6-T67 (TCH-5, TCH-1, VIS-2).

* The PO found the taskbar still showing. Plain full screen left it showing in a trial on this laptop too, with a window that was not the active one. Held above every other window, it was covered (desktop/on_top.py). It is let go whenever another window, or one of TobyMap's own dialogs, is active, so the taskbar shows then.
* NVDA says "Shape mode" and "Left shape mode" on the way in and out: the PO says that is fine.
* shape_scan_rows left the Sound tab; shape_scan_columns is new; "multiple" is a new property of a number setting.
* Measures has width_m and height_m; its numbers are a list of lines.

24 December 2026: P6-T67 done, from the PO's answer to DP339: shape mode on its own (TCH-5, VIS-2, ACC-7).

* One window, exchanged, not a second one: the PO left the choice open. ShapeCommands._shape_has is the one place that says what works in shape mode; session.run refuses the rest, in both shells.
* The shells fill the screen before shape.toggle is sent (window._shape_first; enterShape in main.js), as the scale said depends on the map's size.
* F3, Mute and Settings do not work in shape mode, as the PO's list left them out.
* Still to be tried by the PO: the same in Chrome and Firefox.
* The PO has work in mind for a touch screen in shape mode. Touch and the mouse on the map do nothing there yet, and a user with touch alone has no way to leave.

24 December 2026: P6-T66 done, from the PO's notes: shape mode's panel (TCH-5, INF-10). Ctrl+Up, Ctrl+S and Ctrl+Shift+S failed with an error there, and Ctrl+Down never got past Measures, as they read the main map's groups. Details went from shape mode: it said "No area here." on every item of the panel.

24 December 2026: P6-T65 done, at the PO's request: the Run report's orders by size (INF-10). No pack change and no change in either shell: the core gives the Order list one more choice, and the order is worked out by the job that reads the names (ReportDialog in mapcore/report.py, Store.size_order).

* Up to 1,000 areas are sorted at once. More areas, and any lines, are done in the background: on the desktop's thread, and in the browser in slices of a quarter of a second.
* Only the 1,000 lines that reach farthest are measured (Store.MEASURED); the rest follow by how far they reach. Measuring all of England's 1.5 million streets would take some 50 minutes.
* Timed on this laptop with the World pack: 30,000 islands 0.7 seconds, 13,056 lakes 0.8, 12,993 rivers 4.1, 39,677 roads 7.8. The longest slice was 0.4 seconds. Not timed in a browser.

24 December 2026: P6-T60 to P6-T64 done, docs/plan/faster-changes.md. Test packs are kept between runs, tools/area_tests.py runs one area's tests, the two unreliable browser tests are cured (one was a real fault: a box's late close event took the focus back from the map), and session.py is split into mapcore/parts. **Next: "To pick up next" below.** Look first at the continuous integration result of the last push of P6-T64: several Mac jobs did not start on 24 December, as GitHub had no Mac free, so the split still needs a pass on a Mac.

24 December 2026: P6-T59 done, from the PO's answer to DP338 (sorting by subgroup and by size, and totals in Contained by's headings; INF-4, INF-10, SRB-4). No pack change: a line's length is measured from its shapes when it is asked for (Store.length_km), an area's is in its record. The Run report's own orders do not have size yet. panel_sorts holds a subgroup's order under "group/heading id".

23 December 2026, night: pack format 6 done (P6-T14 to P6-T18), at the PO's request, before the World build, so the World comes out in it. TobyMap reads formats 5 and 6; version.txt is 2026.2.0, the first to read format 6. World stages 1 to 4 are still finished and are skipped. Next: the PO starts `.\buildWorld.bat` (P6-T58b), then P6-T58c. "About this pack" (P6-T19), `mapdata publish` and section 6 are still to do. Do not change mapcore/packs, mapcore/search.py, mapcore/store/contents.py or any stage's code while the build runs, or its later stages start again.

23 December 2026, evening: P6-T58a done (DP335, which land belongs inside its country), and the World pack is ready to build again from stage 5: the PO starts it with buildWorld.bat (P6-T58b), and P6-T58c checks it. Rehearsed on the World's own data: the distant-parts stage took 4 minutes, the United States holds Hawaii, 33 areas of their own, 23 countries with a main land. Greece is now wholly in Europe. continents.groups stops when nothing is left to join, which took 60 seconds off every test pack build.

23 December 2026: P6-T57 done, at the PO's request (a trace keeps sounding through a change of scale; TCH-5, TCH-1). The PO says tracing the edge is done. Before it, P6-T56 done, from the PO's notes on P6-T55 (no long pause before a trace, closer in from one going; TCH-5, TCH-1, NFR-1), to be tried by the PO. Before it, P6-T55 done, from the PO's notes on P6-T54 (closer in from a paused trace, one speed at every scale, the blocked sound at a side of the grid; TCH-5, TCH-1, SON-6), to be tried by the PO. Before it, P6-T54 done, at the PO's request (tracing only the edge in the grid cell in view; TCH-5, TCH-1), to be tried by the PO. Before it, P6-T53 done, at the PO's request (Space stops and Ctrl+Space pauses all through shape mode). Before it, P6-T52 done, from the PO's first try of P6-T51 (Space stops and Ctrl+Space pauses when tracing, no beeps, a quieter fanfare). Before it, P6-T51 done, at the PO's request (tracing the edge by pan and pitch, and Roaming moved up the Listen group; TCH-5, TCH-1), which the PO says works really nicely. Before it, P6-T50 done, at the PO's request (with beeps too, the blocked sound at a side, once for each press; TCH-5, TCH-1), to be tried by the PO. Before it, P6-T49 done, from the PO's notes on P6-T48 (the blocked sound at a side with pulses, no part named after an area holding the whole), which the PO says works well. Before it, P6-T48 done (low beeps off the land, a wait of 0.2 seconds, 12 moves a second). Before it, P6-T47 done (the pulse's low sound off the land, a held key's wait gone). Before it, P6-T46 done, from the PO's first try of P6-T45 (shared cells in threes, the choices of sound, the pulse, P). Before it, P6-T45 done (roaming: a cursor moved about the screen). Before it, P6-T44 done (the beacon's gap and the units of directions set, a shorter start, the voice never over itself). Before it, P6-T43 done (the voice to the left, the bearing after 2 seconds, the time to go round in place of the speed). Before it, P6-T42 done (every crossing of an hour said). Before it, P6-T41 done, from the PO's first try of P6-T40 (slower turning, the hours said, the spatial voice). Before it, P6-T40 done (following a beacon, no hum in shape mode). Before it, P6-T39 done (continuous beacons); the PO says a continuous sound works better. Before it, P6-T38 done (12 and 6 o'clock, a sound for each beacon). Before it, P6-T37 done (the drive round the edge). Before it, P6-T36 done (row pitch, the working click). Before it, P6-T35 done, from the PO's notes on P6-T34 and answers to DP336 and DP337. Before it, P6-T34 done, from the PO's notes on P6-T33; DP336 and DP337 asked. Before it, P6-T33 done, from the PO's notes on P6-T32. Before it, P6-T32 done, the shape grid in thirds, as the PO chose. P6-T30 and P6-T31 done before it, asked for by the PO from docs/design/areaSonification.md. The parts chosen in shape mode are drawn, scanned and measured alone. The PO abandoned the batch 3 checklist as too confusing, so its results will not come; the work goes on one feature at a time from areaSonification.md.

### To pick up next

1. Decided, do not ask again: the raster scan gets no softer click where a row crosses from one subdivision into the next. The PO answered no on 29 December 2026.
2. Continuous integration: P6-T54, P6-T55 and P6-T56 passed on Windows and in both browsers. P6-T57 (run 51358835940) passed on Windows and in Firefox, and failed one test in Chromium, below. All four Mac jobs were cancelled, as GitHub had no Mac machine free, so P6-T54 to P6-T57 still need a pass on a Mac. The two unreliable browser tests, test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting and test_roaming_in_the_browser, are cured (P6-T62); the causes are in docs/plan/faster-changes.md.
3. The Firefox browser tests have not been run on this laptop since they were set to no sound (tests/web/conftest.py). The PO heard them before that, so warn the PO before the first local run. Chromium is always silent.
4. The PO has still to try P6-T53, Space and Ctrl+Space all through shape mode, and the quieter fanfare.
5. Nothing waits on following a beacon: the PO judged it good enough for now (22 December 2026). What is left for later is in docs/design/areaSonification.md, which now also covers the scan, the view and the measures. The numbers to change are at the top of mapcore/shape/drive.py.
6. The other features in docs/design/areaSonification.md: "Proposed: a Currently visible group", then the rest of "Option to look into: internal features", one at a time. For "Currently visible": _shape_view_box() gives the grid position's box, and _shape_show_tree the items.
7. The to-do list in the same document: the measures review, and which land belongs inside its country (DP335). The second is done but for its World build, P6-T58b and P6-T58c.

### What P6-T57 built

* _shape_trace_into() carries a trace, going or paused, through Page Down, Page Up, End and Home. Shift and an arrow still stops it.
* The PO wants words, not the blocked sound, where Page Up and Page Down can go no further.
* The Mac job in continuous integration was cancelled for P6-T54 and P6-T55, as GitHub had no Mac machine free (its own message), so these changes are not yet tested on a Mac.
* Requirements: TCH-5, TCH-1.

### What P6-T56 built

* The pause before a trace was _shape_trace_rings() joining every island in view, as finely as the scan reads, and looking for the nearest part of each. P6-T54 and P6-T55 were timed on small areas only, so it was missed; time large countries, Norway above all.
* It now reads at READ_PIXELS, 4, uses the measures' outline one step in, keeps only the pieces that are the part's own, and cuts them to the view before joining them. From Space to the first sound, on the desktop's core with the world pack, at the first four steps in: Norway at most 0.33 seconds (20 before), the United Kingdom 0.15 (10 before), Canada about 0.13 (5.5 before) and Chad 0.01. Not timed in the browsers.
* The cells of Highland, Batha and Umbria still agree with the scan on whether there is an edge.
* _shape_trace_reached() took the place of _shape_trace_paused(), for a trace going as well as one paused.
* Requirements: TCH-5, TCH-1, NFR-1.

### What P6-T55 built

* When tracing, Drive.along is in views, not metres: the way across and up the sound, each 1 from end to end. _shape_drive_speed() is then CIRCLE (pi) over the setting shape_trace_lap_s. _shape_trace_reckon() works it out afresh when a whole edge is turned.
* _shape_trace_paused() and _shape_trace_into() take a paused trace closer in. End goes a scale at a time, finding the nearest edge at each, as the finer outlines are a little apart.
* A short stretch of edge is never skipped, however little of it there is.
* _shape_pan() plays the blocked earcon at a side; the words are left for when it cannot be heard.
* Continuous integration for P6-T53's last commit failed only on test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting in Firefox (40), the third time; still not looked into.
* Requirements: TCH-5, TCH-1, SON-6.

### What P6-T54 built

* _shape_trace_make() in mapcore/shape/trace.py makes the drive for one grid cell: the outline in view, read as finely as the scan's, cut to ShapeMode.frame by stretches(), and put in order by where each stretch starts on the whole edge. At the scale on arrival the drive is made as before. Driving and Following a beacon still go round the whole edge at any scale.
* Drive.view is the grid cell, None for the whole edge. _shape_trace_check(), after every command, drops a trace whose cell is no longer in view.
* Between stretches the tone is sent twice with no loudness, first where it was and then where it goes, so it is not heard to glide across.
* An island all in view that is not on the part's own land is left out.
* On the world pack, for Batha in Chad and Umbria in Italy, every cell of 3 by 3 and 9 by 9 agreed with the scan on whether there is an edge, and the slowest took 59 ms. The Highland council area, with 1,552 parts, agreed in every cell of 3 by 3, and its slowest took 1.1 seconds, once only pieces of the outline in view were joined (15 seconds before).
* Requirements: TCH-5, TCH-1, AD-10.

### What P6-T53 built

* _shape_drive_stop() in mapcore/shape/commands.py took the place of P6-T52's _shape_trace_stop(), for tracing and both drives. Drive.jump() sets Drive.began_m, where it goes back to.
* _shape_scan_at() says whether a scan is playing: Space then stops it, one row or every row. The roaming pulse stops with the cursor where it is.
* Requirements: TCH-5, TCH-1, AD-3.

### What P6-T52 built

* _shape_trace_stop() in mapcore/shape/trace.py: Space while tracing goes back to Drive.began_m, 12 or 6 o'clock. Driving and Following a beacon keep Space as their pause.
* The beeps are gone, with BEEP_S and the setting shape_trace_sound, which P6-T51's notes below still name.
* The fanfare is 0.75 of VOLUME in tools/make_placeholder_sounds.py. A shape-finished.wav made before must be deleted from a sounds folder for the new one to be made.
* The browser tests are silent in Firefox too: tests/web/conftest.py sets its volume to nothing, as the PO heard the tracing tone from a test run.
* test_roaming_in_the_browser failed on GitHub in Chromium from P6-T47 on. The likely cause: the test went to the map before the closing dialog had given the focus back, so its next keys went to the panel. It now waits for that.
* Requirements: TCH-5, SON-6.

### What P6-T51 built

* mapcore/shape/trace.py, TraceCommands, a mixin of ShapeCommands. It is a third kind of drive: _shape_drives() is true for it, so Space, the pause, Ctrl+Home, Ctrl+End, one part and the shells' driving clock are the drive's own. No shell code changed.
* It moves by the time gone since the last move (Drive.then), not by a fixed step, so late beats in a browser do not make the lap longer.
* Pan and pitch come from the edge projected on the view on arrival (_shape_arrival_view, shared with roaming), as shares of its own box there, so they do not depend on the grid position. The numbers to change are at the top of the file: SPAN_OCTAVES 1.5, TONE_S, BEEP_S. BEEP_S must not be shorter than the lowest beep lasts, 119 ms, or beeps are cut off.
* The tone is a Response.tones placed sound with the pitch and brightness falling to the side taken out. The earcon trace_edge is from tools/make_shape_beacons.py. Not heard by anyone yet.
* On the world pack at 10 seconds: Chad said Libya, Sudan, the Central African Republic, Cameroon and Niger, leaving out Nigeria, and all six at 20 seconds. The slowest move took 1 ms.
* The PO turned down the outline in words.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T49 built

* A response's beacon can have "once", a placed sound played whole in place of the next pulse; the pulse after it waits for its end, as the blocked sound lasts 0.29 seconds and pulses can be 0.12 apart. The desktop's mixer (beat_once) and the web page's beacon each do this. A later response before it is played does not take it away.
* Once for each press: held into a side, the first blocked move plays it and the pulses then go on. A press at a side with the pulses paused starts them.
* name_parts (mapcore/shape/mode.py): an area more than NAME_WHOLE, 1.1, times the whole one never names a part. England's largest part took Great Britain, 1.69 times its size and within NAME_SIZE. On the world pack the same rule stops Hispaniola for the Dominican Republic, New Guinea for Papua New Guinea, Viti Levu for Fiji's Western division and the island of Ireland for the country Ireland, whose largest parts are now "the mainland". The islands that are the area, such as Iceland, Sicily and Tasmania, came to 1.01 or less and keep their names. Indonesia's largest part is still Borneo, though only some of that island is Indonesia's.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T48 built

* The low tone plays off the land for every choice of what is heard and of sound. At a side, see P6-T49 and P6-T50.
* The wait from a press to the first repeat is HOLD_WAIT_S in mapcore/shape/roam.py, 0.2 seconds, or one move where the rate set is slower than 5 a second. The rate is the setting shape_roam_speed, 12 at first; it was shape_roam_rate in P6-T47, renamed so that a saved 8 does not hide the new 12. This replaces what P6-T47 says below on both.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T47 built

* The low tone off the land, for "point" and "cell", only when the sound is the pulse; beeps stay silent there. The two choices lost "land or silence" from their names, as it was no longer true of the pulse.
* Roaming's 12 keys are held keys in the registry, so both shells move them by the hold clock (DP129), not the system's key repeat. The wait before the first repeat is one move long: _shape_roam_every_s() in mapcore/shape/roam.py. To bring a longer wait back, change the press's part of _shape_roam_key and delay_ms in _shape_roam_hold.
* The rate is the setting shape_roam_rate, 8 a second at first. Windows' own repeat on the PO's laptop was a wait of half a second, then about 30 a second; at 30 with no wait, a tap would move several cells.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T46 built

* ShapeMode.extent is the land's box on the screen on arrival, and ShapeMode.frame() the part of the window cut into cells, the same size at every grid position. The grid, the scan and roaming all use it, so a cell is 3 by 3 cells one step closer in. scan.SAMPLES is 33; _shape_rows() rounds the setting to a multiple of 3.
* ShapeMode.place widens a position's scale where the globe's curve would leave land between two positions (WIDEN_FROM, WIDEN_MOST). On the world pack, before it, the cursor lost its place in 14 of 60 steps closer in for Canada and 17 of 60 for Russia; after it, none of 40 in either.
* ShapeMode.roam is the cell, what the cells were cut on, and the cursor's (lat, lon), which is kept exactly through a change of view.
* The pulse is given by MapSession.beacon(), so the shells play it as the orientation beacon, the one beat. Its numbers are PULSE_FAR_S, PULSE_NEAR_S and PULSE_REACH in mapcore/shape/roam.py. The web page's beacon now counts a new interval from the last sound, as the desktop's mixer does.
* The click on a held key: each sweep cut the one before it off part way. Both players now fade it out.
* scan.join mends outlines that cross themselves once projected. Canada's shape failed on one in the world pack, in the grouping of its islands; the fault was older than this task.
* On the world pack a move took 0.4 to 5 ms at the median (Chad, Canada, Russia, the United Kingdom), and 10 ms at most.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T45 built

* mapcore/shape/roam.py: RoamCommands, a mixin of ShapeCommands. Its cursor and moves were remade in P6-T46.
* A key region of its own, shape_roam, before shape mode's keys (registry.FALLS_TO). shape_view()["keys"] tells the web page which region's keys the map has.
* The number pad's digits have key names of their own, Num 0 to Num 9. Where no command is on one, it is the same digit's key, as before. The key maps can use them for any command.
* The cursor is drawn with network mode's junction ring, so neither shell paints anything new.
* Requirements: TCH-5, TCH-1, AD-3, AD-10.

### What P6-T44 built

* Settings shape_follow_gap_s and shape_bearing. The Listen group's time, gap and directions share one command, shape.drive_set_apply.
* Drive.aim: within NEAR_S of the beacon it is heard from the way the edge goes on, so a gap of 0 works. Drive._ease: a car that has overtaken the beacon waits.
* Response.voice["queue_s"]: a label that stops no other. Each shell's voice starts it when the last label ends, and queue_s later, on the sound card's clock. The core still paces them by their length, so few ever wait in the shell. Every other label works as before.
* A spatial voice still loading, or missing, no longer loses the label asked for on a drive: the screen reader says it with the reason.
* Requirements: TCH-5, SON-3, ANN-3, ANN-5.

### What P6-T43 built

* Settings shape_drive_lap_s (60) and shape_follow_lap_s (150) in place of shape_drive_speed, which is passed over if saved. The desktop's whole number box now uses a setting's step.
* Drive.travelling: the car's true bearing, once QUIET_S has passed since it was steered, set off or went on after a pause, asked only when the voice is free, so it is never out of date.
* drive.VOICE_DEG: where the voice comes from, 11.5 degrees left, a pan of 0.2 in stereo.
* Requirements: TCH-5, SON-3.

### What P6-T41 built

* FULL_LOCK_DEG_S 37.5 (was 75), FOLLOW_LAP_S 150 (was 120), FOLLOW_LEAD_S 3.5 (was 2.5), chosen with the simulated drivers again: they follow Chad, Italy and Fiji's largest island as well as before, Great Britain a little less well.
* Drive.hour_crossed: the bearing from the part's middle, on the ground, and the line crossed since the last look; every crossing is said since P6-T42, but for the line started from while within 1 degree of it.
* Drive.to_say and voice_free: what waits for the spatial voice, and when the last label will have been heard, reckoned from its length (WORDS_START_S, WORDS_LETTER_S). SHAPE_TALKS_ON: the commands whose responses do not stop the voice. voice_problem now keeps that the voice is missing or failed (_voice_lacking), and the screen reader then says them.
* When following, the border said is where the car is, not the beacon ahead of it.
* Requirements: TCH-5, SON-3, ANN-3.

### What P6-T40 built

* drive.Car and Drive.follow: the beacon is at_m and the car has a place, a heading and a lock, on the flat of the shape's projection, moved in steps of 20 ms up to the session's clock. A key down or up moves them first, so a hold counts to the moment, not to the beat of 0.1 seconds.
* The keys are shape.steer_left and shape.steer_right, held commands with no repeats, as hold_due gives none in shape mode. Letting go is each shell's own release, which session.release turns into shape.steer_straight. The web page looked for a released key among the map's keys only; it now looks among shape mode's in shape mode.
* The numbers were chosen with simulated drivers, with a reaction time of a quarter to a third of a second, on Chad, Italy, Great Britain and Fiji's largest island in the world pack. A lead of 2.5 seconds followed much better than 1.5, and an edge at 24 pixels of the scale much better than 8.
* Session.hum no longer knows of shape mode's drive.
* The earcon beacon_follow, from tools/make_shape_beacons.py. Not heard by anyone yet.
* Requirements: TCH-5, SON-6, SON-10.

### What P6-T39 built

* Response.tones: {"glide_s", "placed"}, sounds that never stop, known by name; the shells loop each and glide to its new numbers. None changes nothing; the core sends an empty one once when the drive stops or sound is muted (_shape_tones).
* scene.place_tone: pitch 0.6 ** back, cut-off 9,000 to 1,200 Hz, gain 1.35 ** back, where back goes from 0 ahead to 1 behind as (1 - cos) / 2.
* Desktop: Mixer.set_tones and _mix_tones, one filter for each ear (spatial.tone_response, 384 long) faded from the old to the new over the glide, so the pan, the KEMAR responses and the muffling all glide. Web: sounds.playTones, ramps on the Web Audio nodes.
* BEAT_S 0.2 in place of 0.4; the heading is taken over the next two moves.
* tools/make_shape_beacons.py makes four 5 second loops. The files made for P6-T38 must be deleted from a sounds folder for the new ones to be made.
* Tests: the loops never silent and with no click at the join; a tone taken right round in both sound modes with no gap or click; one loop in the browser, never started again.
* Why: on Chad's drive the PO took the beacon near Niger, ahead on the left, for one behind on the left, as stereo puts both in the same place. Claude Code suggested a second sound for behind; the PO asked for one continuous sound instead, with variation, audible at all times.
* Measured on the whole of Chad's drive through the desktop's mixer, 59 seconds. North alone: the quietest tenth of a second is 4.7 dB below the average in stereo and 5.4 dB in HRTF, never silent. All four: up to 1.6 ms to mix a block of 5.8 ms, and in stereo the limiter turns the sound down to 0.74 at its lowest.
* Not checked by ear by anyone, and the web version's loudness is not measured.
* An edge is said once it is the same for two moves, which is now 0.4 seconds and was 0.8.
* Seen in continuous integration on P6-T38, not looked into: test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting failed once in Firefox, 40 against under 40. It passed on P6-T39's run.
* Requirements: TCH-5, SON-6, AD-10.

### What P6-T38 built

* drive.clock_points: where the meridian through the part's geometric centre meets the ring furthest north and south; Drive.six_m; Drive.jump. A meridian met once, as round a pole, makes 6 o'clock half way.
* _shape_drive_jump for shape.row_first and shape.row_last with driving chosen. A drive not going is a new start (beat 0), so Space says where from, how far and how fast.
* Earcons beacon_north and the other three, made by tools/make_shape_beacons.py through make_placeholder_sounds.py. BEACONS holds bearings only.
* Requirements: TCH-5, SON-6.

### What P6-T37 built

* mapcore/shape/drive.py: Drive (points clockwise from the most northerly, metres along on the ground, heading from latitude and longitude, not the projection), make, edge_at, auto_speed_kmh, BEACONS (bearing and pitch), BEAT_S 0.4, LAP_S 60, DETAIL_PIXELS 8.
* The clock is driving's own: Session.drive_due answers for shape mode, and drive.step becomes shape.drive_step through SHAPE_INSTEAD, so neither shell changed. Session.hum and beacon know of the drive.
* Settings, under elsewhere: shape_listen, shape_beacon_north and the other three, shape_drive_speed (0 automatic). The panel's group shape_listen is Shift+1; the others moved on by one.
* Shape.neighbour_names, beside the neighbours' STRtree, for "Border with France.". An edge is said once it is the same for two beats.
* The earcon shape_finished, shape-finished.wav, from tools/make_placeholder_sounds.py.
* Checked on the world pack: Chad 5,460 km, 150 beats, its six neighbours in order; Italy's mainland, France, Switzerland, Austria, Slovenia and coast; Great Britain; Fiji's largest island. A beat takes under 1 ms, starting under 0.1 s.
* Continuous integration had failed since P6-T34 on one browser test, test_shape_mode_in_the_browser, which looked for "Position 2 across" at the start of the words, where the scale comes first. The test was wrong, and is put right.
* Tests: test_shape_drive.py, and one each in the desktop's and the browser's shape mode tests.
* Requirements: TCH-5, SON-6, SON-10.

### What P6-T36 built

* scan.row_pitch(number, rows): 2 ** (ROW_SPAN_OCTAVES (0.5) * (0.5 - (number - 1) / (rows - 1))), times every land and outside tone; notes takes rows.
* shape_view()["busy"]: {"every_ms", "earcon"} while ShapeMode.working and the earcon shape_working is on; the desktop's QTimer (_busy_timer, in _apply_shape) and the page's setInterval (busyTimer, in applyShape) play it. shape-working.wav from tools/make_placeholder_sounds.py: two 12 ms 1,400 Hz clicks.

### What P6-T35 built

* scan.row: cells, corners from globe.from_screen along the row's top and bottom, projected; share = land area / cell area, the land's parts in an STRtree (scan._tree, kept for the last land), cut first to the row's box (clip_by_rect), then each piece to its cell's box, and exactly to the cell only when the cell is under RECT_SHARE (0.95) of its box, as in a turned view. Row.share; inside is share > SPECK. notes give a fourth value, the pitch, pitch_of(share) = 2 ** (share - 1). The UK: 20 rows 0.36 s (3.2 s at first). A cell off the globe takes its middle point.
* Pause: _shape_play keeps ShapeMode.playing (notes, started by self.clock(), offset, rows, frame, length); shape.pause (Ctrl+Space; Alt+Space on Macs) stops the sweep (sweep []) and keeps paused with at; Space (shape.row_again) resumes the notes after at; _shape_paused_ninth gives the window ninth from the row and the time within it, and Page Down goes into it. Another key stopping a sweep forgets playing (session.run).
* The Show tree: every part; each level's largest PANEL_FIRST (25), then ReportDialog.line with points (lats, lons, names, extras); Report takes extras, the sort "size" (given order) first, rows "{name}, {extra}"; report.go in shape_choice calls _shape_panel_go. The tree is kept in ShapeMode.tree until the shape, the groups or the choice change. Shape.area_km2 added up once (30 s for the UK's 9,890 parts when added each time); _shape_part by place.
* mode.group_rest: each group's outline read once, the parts beyond the named 200 tested at their points.
* "Selected, {what}", item["bold"]: desktop setFont bold; web class "bold", CSS in app.css.
* _shape_item_beep: from the chosen parts' box; the chosen item at the middle; clamped at the edges.
* Words: row_top "Top row.", row_bottom "Bottom row.", paused, nothing_playing, group_extra, report item_extra, sort_size, title_shape. The Parts group, PARTS_LISTED and parts_listed removed.

### What P6-T34 built

* The United Kingdom's 10 seconds of silence: prepare's union_all of 20,684 pieces (exact tiles, as no drawing level is fine enough at READ_SHARE) took 12 s inside the press, in one generator step. work() now yields HEAVY after reading an outline of more than HEAVY_POINTS (20,000) points, and _shape_work hands the rest to the background at once: the press takes 0.2 s. measures._join joins only pieces within 4 metres of another (STRtree dwithin), the rest snapped alone: 7.4 s against 13. A plain union without grid_size took 2.3 s but left the 180 degree line's pieces apart, so the snap stays. scan.land_of puts the parts together (multipolygons) instead of union_all: 10.4 s, done on the desktop's main thread in shape_job_finish, now nothing. measures._simplified_alone for more than 200 parts. The UK's background work is about 17 s in all.
* Keys: Space shape.row_again; Ctrl+Home and Ctrl+End (shape.row_first, row_last) set the row to None or rows + 1 and say row_top or row_bottom, with no sweep.
* map_resized in shape mode fits the view again keeping the grid, and asks for a redraw. H hides the side splitter (panel and Details) on the desktop, #side on the web.
* BEEP_GAIN 2.0 on the panel's tone; shape:choice:whole plays from the middle (_shape_beep_at).
* share_small "under {below} percent", from 0.1 to 0.000001.
* Checked on the world pack: the UK's top two rows hold Shetland, 42 and 14 samples of 2,000, which the scan's 32 samples miss; row 3 has none (DP337). Great Britain chosen fills the window from top to bottom (it is tall, so there is room either side).

### What P6-T33 built

* measures.Group (number, name, area_km2, parts, children, parent) and Shape.groups; make_groups(parts, found, outside): groups of islands at each part's point, less those at the largest part's point and those of one part; of two with the same parts, the wider by area (Hawaiian Islands over Southeastern Hawaiian Islands); parent the smallest group holding all its parts. chosen_parts and measure take choice "group", part the group's number.
* mode.name_parts reads the island-groups layer in the same store.at call: 0.28 s for Scotland's 200 parts against 0.25 s without.
* The Show group (_shape_show_tree): one item, shape:choice:whole, children at level 2 and down: shape:group:N ("{name}, {count} parts, {share}") and shape:tree:N (a part, in its smallest group), largest first, and the "largest 200 of" note. panel.select plays the part's tone, a group's its largest part's (_shape_item_beep).
* C, shape.choice and CHOICE_CYCLE removed; "largest" stays in measures for its tests.
* Words: shape_mode.position "Position {across} in and {down} down in grid {size} by {size}."; moved "{across} in, {down} down."; group_item.
* Keys: End shape.closest; Ctrl+Home shape.row_first; Ctrl+End shape.row_last. The scan's row is None on entering and at each new grid position, and the first Up or Down plays row 1.
* Found on the world pack: Scotland opens to the mainland, Hebrides (Inner, Outer), Shetland, Orkney Islands; the United States to the mainland, Alaska, Alexander Archipelago, Aleutian Islands. Hawaii is not yet in the United States' shape (DP335's review).
* Tests: test_shape_mode.py (the tree, groups from make_groups, End, the words), test_shape_scan.py (the top row first, Ctrl+Home and Ctrl+End, a new grid position), test_shape_view.py.

### What P6-T32 built

* ShapeMode: arrival (lat, lon, zoom_m), the view fit left; level, grid_col, grid_row (from 0); grid_in, grid_out, grid_move; place() puts the camera's middle where the grid position's middle falls in the arrival view (globe.from_screen of view_for with heading_up, so a turned grid is on the screen), at zoom arrival / 3 ** level. GRID_STEP 3; GRID_CLOSEST_M 50, so the closest is between 50 and 150 metres. zoom(), pan(), ZOOM_FACTOR and PAN_SHARE are gone.
* ShapeCommands: _shape_fit_view sets arrival and resets the grid, or keeps it when the view turns (_shape_set_heading now always fits again, keeping the grid). PAN maps each arrow to a step across or down. Words: shape_mode.view "Scale {scale}. {position}", position, widest "All of the shape is in view.", edge "The {side} of the grid.", sides; entered, entered_turned, fit and fit_part say the scale; moved is gone.
* The scan: _shape_scan_land gives the coarse land at level 0 or where a pixel is no finer than READ_SHARE of the long side; else Store.outline(area, pixel, within=the view's box), projected, joined, cut to near the chosen parts, prepared, kept in ShapeMode.fine by grid position (27 kept). Store.outline takes within=, a box possibly across the 180 degree line; _drawn_parts takes boxes.
* Keys' labels in the registry say grid positions and scale; keymap.csv made again.
* Tests: test_shape_mode.py (thirds into the middle, moving and the edges, Page Up to the position it is in, Home, the closest scale, the finer scan outline, moving within a part), test_shape_view.py (a turned view's Up is the top of the screen), the desktop and browser tests' words.
* Docs: glossary "Shape grid" and "Grid position"; user experience description 0.85; release notes; phase-6.md; areaSonification.md.
* Requirements: TCH-5, TCH-1, VIS-2, NAV-13.

### What P6-T31 built

* The drawing: SceneBuilder._collect_steps, given isolate, decodes only that feature's own entries (store._holding gives its pack and number in each pack holding it), in its own layer, and skips packs not holding it. Before, isolating decoded every layer in view with no limit and then kept one feature: 8.5 seconds for the United States in the world pack at 1200 by 800, now 2 milliseconds. That was the "Still drawing the map" the PO heard (said after 2 seconds).
* The fit: ShapeCommands._shape_fit_view fits to the box first, then, once the land is known, moves and zooms three times on the land's own points on screen (_shape_land_screen), to FIT_TIGHT, 1.02. Done again when the background work finishes, and its response now redraws.
* The scan: scan.row takes frame=, the land's box on screen within the window, so the rows run from the land's top to its bottom and each sweep from its left edge to its right. The United States' rows went from 13 of 20 with land to all 20.
* Names: mode.name_parts, in the work after prepare, names the first 200 parts from store.at at each part's point, layers islands, regions and counties, other than the area itself, within NAME_SIZE (2) times the part's size either way, islands first, then the smallest. About 10 ms a part. Unnamed, the largest is "the mainland" and the rest "part 7".
* The Parts group: "{name}, {share}", the share of the whole area in percent, whole above 1, one decimal from 0.1, else "under 0.1 percent". The Show group and what C says use the name: "the largest part, the mainland"; Home "All of Kodiak Island again."
* The tone: panel.select on a part plays the scan's land tone as a one-note sweep, panned by where the part's point lies across the whole area's projected bounds, as the scan pans, and pitched two octaves from bottom to top. None when muted or that earcon is off.
* Found: Hawaii is not in the United States' shape, as the Countries layer keeps it as an area of its own, by the distant parts rule (DP199). Orkney's largest island is named "Mainland" in OpenStreetMap, so Scotland's list has "The mainland, 87 percent" and "Mainland, 0.7 percent".
* Tests: test_shape_mode.py (the fit to the land, the scan's frame, the drawing reading only the area, names, shares, the tone), test_shape_view.py (the turned scan test now reads the turn either way: 359.9 degrees had counted as turned).
* Requirements: TCH-5, TCH-1, VIS-2, SON-3.

### What P6-T30 built

* measures.chosen_parts has three choices, whole, largest and part; "near" and NEAR_SHARE are gone. measures.box_of gives the chosen parts' box in longitude and latitude, the short way round across the 180 degree line, from Projection.inverse_many.
* ShapeMode.box, and its bbox property, which fit and pan use: the chosen parts' box, or the area's for the whole area. Choosing fits the view again and redraws.
* The drawing: SceneBuilder.steps takes only=, a test of the filled shapes as cut. Shape mode's test (ShapeCommands._shape_keep) keeps a shape whose point inside lies within a few pixels, or three times the outline's read tolerance, of the chosen parts' land, in the shape's own projection, so the 180 degree line needs no care.
* The scan: scan.land_of takes the parts; the land is made again when the choice changes.
* Words: shape_mode.showing ("Showing the largest part.") in place of measuring; fit_part ("All of part 2 again. The view is ... across."); the group "Show". Key: C is shape.choice, from the whole area to the largest part, and from anything else to the whole area; shape.choice_back and Shift+C removed; keymap.csv made again.
* Tests: test_shape_mode.py (the choice, Shift+C gone, a part drawn alone and fitted, the scan, moving within the part), test_shape_measures.py (box_of).
* Docs: user experience description 0.83, explanation, requirements catalogue (TCH-5), glossary, release notes, phase-6.md.
* Requirements: TCH-5, VIS-2, TCH-1.

20 December 2026, midday: P6-T29 done: the batch 3 checklist, docs/checklists/phase-6-batch-3.md, with the words the core said with the World and Louisville packs from the PO's packs folder, at a 1200 by 800 map. The PO's results go in docs/checklists/phase-6-batch-3-results.md.

### To pick up next

1. Check continuous integration for the P6-T29 commit.
2. The PO's batch 3 results, when they come.

### Found while writing the checklist

* Fixed: counts in the parts bands and in "the parts near it" had no thousands comma ("6666 under 1 square kilometre", "the 2519 parts near it"); "the 1 parts near it" is now "the 1 part near it"; a tapering slice whose land is narrower than the measures' tolerance counts as no land, as Scotland said "narrowest in the south-west, about 0 metres" for slices holding only Rockall; Shift and an arrow in a turned view said "View moved north" when it moved north-east, and now say the way it really went. Tests in test_shape_measures.py, test_shape_mode.py and test_shape_view.py.
* Asked in the checklist, as possible faults: Scotland's "near" takes in 2,519 parts, nearly all rocks (2.11); "deep bays or gaps" below 85 percent solidity sounds too strong for Kentucky at 82 (5.3); the Kentucky Bend, 450 kilometres away, counts as near Kentucky (5.5).
* Places and scales: the United States at 39,-98, Italy at 42.5,12.5 and Norway at 61,9, at 2,500 kilometres (at 1,000 their regions come first); Scotland at 56.8,-4.2 and Kentucky at 37.5,-85, at 1,000 kilometres. In shape mode Right is not a key at all, so it says nothing.

### What P6-T28 built

* Settings kept with the rest but not in the Settings dialog: settings.yaml's new "elsewhere" list, read by settings.fields(), so saving, loading and Reset all settings treat them as any other. shape_colour and shape_background (the palette's colours; yellow and black at first), shape_brightness and shape_background_brightness (10 to 100 percent, themes.dimmed scales red, green and blue), shape_turned, shape_thick, shape_slices.
* The colours dialog: a new generic dialog kind, "fields", the core's fields as the Settings dialog shows them, with OK and Cancel. OK runs the submit command (shape.colours_apply) with every value; a refusal is Response.error, shown in a message box, the dialog staying open, as the typing box does. Desktop FieldsDialog (desktop/dialogs.py), web openFields (it reuses the input dialog element). Below 7 to 1 (themes.HIGH_CONTRAST) is refused.
* Turning (DP332): ShapeMode.heading is (long_bearing - 90) mod 360, the smaller turn; camera() gives orientation "free" when turned, and the shape drawing and the scan rows use view_for with heading_up, so both follow the turned view. Moving the view is relative to the top of the view. A view showing the whole area (ShapeMode.fitted) is fitted again, a turned one on the rotated rectangle's middle and its long and short sides (Measures.centre_lat, centre_lon). The heading is set again whenever the measures are worked out, so a new choice of parts turns by its own long side, and a turned view saved from last time turns once the measures are ready.
* The slice lines: Measures.slice_lines, 11 lines across the rotated rectangle (the 9 cuts and both ends), each 9 points inverse-projected, so a long one bows on the globe as it should. Drawn as network mode's marks, NaN between the lines, stroke in the background colour and halo in the shape's, so they show on the shape and off it.
* The thicker outline: 3 times the theme's current_width.
* Keys in shape mode: T colours, V turn (R was dropped from every key map by DP106, so not used), O thicker outline, S slice lines; and the panel's fourth group, View (Shift+4).
* Tests: tests/mapcore/test_shape_view.py (13); tests/mapcore/test_shape_mode.py's group lists; a desktop test of the dialog (the second opening is by the command, as the offscreen window has no focus after a dialog closes); a browser test, passed in Chromium and Firefox.
* Docs: user experience description 0.82 (section 11.3, "The view"), release notes, glossary "Slice line", keymap.csv made again.
* Requirements: VIS-2, TCH-5.

### Shape mode in the browsers (P6-T25c)

* Pyodide's shapely is 2.1.2 with GEOS 3.12.1; the desktop has shapely 2.2.0 with GEOS 3.14.1.
* Fault 1, at start-up on Canada: Nearby's window test (mapcore/render/window.py) hit "point array must contain 0 or >1 elements" from shapely.segmentize. The try round segmentize, added before, works: the page now starts there.
* Fault 2, the measures of Canada: GEOS 3.12.1's topology-preserving simplify refuses Canada's 295 parts taken together at a quarter of the tolerance ("encountered NaN/Inf numbers"), though each part alone is fine and every coordinate is finite. GEOS 3.13.1 on Windows does not. measures._simplified now tries the whole first, so the desktop's results are unchanged; on that fault it simplifies each part alone and joins any that then overlap (union_all, else make_valid). Joined they must be, as overlapping parts made the slice cuts fail ("side location conflict"). The browser's measures of Canada match the desktop's to within 0.1 percent.
* How it was found: the faults reproduce under Node with the vendored Pyodide, far quicker than the browser. The scratch scripts .scratch/node_repro.mjs and .scratch/node_measure.mjs (not in git) load web/py and a pickled shape.
* Times with tools/time_shape.py web, world pack, this laptop. Until shape mode is said, then until the measures are worked out:
  * Chromium: Canada 2.57 and 3.32 s; Russia 0.86 and 1.13; the United States 0.79 and 1.04; Norway 0.52 and 0.75.
  * Firefox: Canada 1.68 and 2.14 s; Russia 0.44 and 0.59; the United States 1.09 and 1.32; Norway 0.52 and 0.71.
* Test: tests/mapcore/test_shape_measures.py, a GEOS that refuses many parts together is stood in for, and the measures are the same.

### What P6-T26 and P6-T27 built

* mapcore/shape/mode.py: ShapeMode, the view's own camera (fit, zoom, pan within the area's box), the work generator (outline, neighbours, prepare, measure).
* mapcore/shape/commands.py: the ShapeCommands mixin of MapSession: Ctrl+I in and out, the "shape" key region that takes the map's place (the session translates map to shape in press and command_for_key, and refuses the map's own commands with "Not in shape mode"), zoom, pan, fit, the choice of parts, the measures, the panel's three groups, H, and the scan. A jump leaves shape mode. Large areas are worked out in the background through the Passed over job pipeline (crossed_job, crossed_search, crossed_finish, crossed_more), marked job["shape"].
* mapcore/shape/scan.py: the scan rows over the view as drawn (globe.from_screen on view_for of the shape camera), 32 samples a row, notes with their start times and directions. Response.sweep carries the placed notes, each with at_s; [] stops a sweep. Desktop: SpatialPlayer.sweep mixes them into one tagged sound. Web: sounds.playSweep starts each at its time.
* Earcons scan_land, scan_outside, scan_edge, made by tools/make_placeholder_sounds.py. Setting shape_scan_rows (Sound tab, 5 to 60, 20 at first).
* The key describer leaves out shape mode's keys outside shape mode, and the map's inside it.
* Desktop: the Close shape mode button above the map, the panel hidden by H (window._apply_shape). Web: #shape-close, applyShape, and the page reads registry.keymap.shape while the map has focus in shape mode (bridge out["shape"]).
* Isolate removed: its command, words and tests; VIS-2's isolate criterion marked retired.
* Desktop times on the world pack (tools/time_shape.py desktop): Canada 1.6 s to shape mode said, 1.9 s to the measures; Russia 0.4; the United States 0.4 and 0.44; Norway 0.46.
* Tests: tests/mapcore/test_shape_mode.py (20), test_shape_scan.py (15), tests/desktop/test_shape_mode_desktop.py (4), a sweep test in test_spatial_player.py, tests/web/test_shape_mode_page.py. All of tests/mapcore passed (2,627).
* Requirements: TCH-5, TCH-1, VIS-2, ACC-7, AD-10.

19 December 2026, late night: batch 3 begun (DP331 to DP334). P6-T24 (glossary) and P6-T25 (the measures) done.

* P6-T25b: mapcore/shape/measures.py, with Store.outline (an area's whole outline: the coarsest drawing level holding it whose tolerance is allowed, else the exact pack tiles). Each shape is measured in a Lambert azimuthal equal-area projection centred on the mean of its points on the sphere, so Fiji across the 180 degree line is one shape. Before projecting, points are added along edges longer than 0.1 degrees: a pack tile's edge is straight in longitude and latitude but bows when projected, which first left a slit 480 kilometres long and up to 9 kilometres wide inside Kansas. Holes under 20 metres wide on average (slits along tile cuts) and parts under 5 metres wide are dropped. The neighbours (relationships' "next", same layer) part the coast from the land border: a stretch of the evenly spaced outline within two tolerances of one is border. They are kept in an STRtree, never joined: joined, Argentina, Bolivia, Peru and the Southern Patagonian Ice Field made Chile "No coast".
* Wiggliness is a divider measure on the one outline: each stretch of coast or border, its points one tolerance apart, against every eighth point of it. A first try with a second, coarser outline classed more of that one as border, and gave land borders 0.6 times their smoothed length.
* P6-T25c, the simplification share, tried on Norway and Chile (the world pack's 1.5 kilometre drawing) and Wales and Kansas (exact pack tiles), from a twenty-fifth to a sixteen-hundredth of the long side. Kansas settles from a hundredth (Polsby-Popper 0.70, 0.69, 0.68 at 1/100, 1/200, 1/400). Coasts never settle, as a coast is longer the finer it is measured: Wales's largest part 0.16, 0.13, 0.11; Norway's 0.045, 0.027, 0.019; Chile's 0.069, 0.050, 0.037. One two-hundredth kept, as planned: Kansas is settled there, and it is a fixed share, so a small area and a large one are judged alike. At 1/200 the divider ratio is near its largest for Norway (1.72) and Chile (1.32).
* What is read: the outline at a thousandth of the long side (from its box), so the parts are counted on a finer outline than the measures use: the 1.5 kilometre drawing for Norway (95 parts), Canada (295) and Chile (180); the 8 kilometre drawing for Russia (30) and the United States (17); the exact pack tiles for anything under about 1,500 kilometres long, such as Kansas (1) and Wales (402, of which 395 are under 1 square kilometre).
* Times, desktop, world pack, this laptop, reading, joining and measuring together: Canada 2.0 seconds (1.5 of it joining 295 parts), Russia 0.4, the United States 0.4, Norway 0.45, Fiji 0.6 (905 parts, exact). Canada is too slow to wait for, so the measures are worked out in the background as Passed over's search is (P6-T26). Browsers: timed with shape mode in P6-T26.
* Tests: tests/mapcore/test_shape_measures.py (17). Requirements: TCH-5 new, VIS-2 changed (catalogue 0.27).

19 December 2026, night: batch 2 done (DP315): P6-T20 to P6-T22, and the checklist, P6-T23, docs/checklists/phase-6-batch-2.md, with the words the core said with the Louisville, World and England packs. Two possible faults in it, both in P on the M3: it names a junction where a slip road only joins, "Junction of M3 and Slip road", as network mode does; and at a junction it can give three junctions, as both carriageways leave it. The PO's results go in docs/checklists/phase-6-batch-2-results.md. Next: check continuous integration, then the PO's results.

A hard-link folder for timing, E:\osmdata\tobymap\timing\england (the World and England packs together, as time_tap.py takes one folder), is kept for the next timings; it costs no space.

* P6-T21, At, On and Near: describer.at_on_near replaces near_town and the town reach. From the visible points and lines (layers on, in their scale range, shown from scale held, the size rule): At, a point within HERE_M (1 metre); else On, a line within ON_LINE_M (3 metres) or a tenth of the step (ON_SHARE), whichever is more; else Near, within a fifth of the scale (NEAR_SHARE, about a tenth of the map's width). Most significant: the shown from scale, capped at the layer's widest scale (max_zoom_m; none counts as the layer's widest, no limit as every scale); then road class, among roads only; then population; then the nearer. Left out: a feature named only by its kind ("Tertiary road", "Unnamed ..."), one with the name of an area said, the current feature said as "here", a current bookmark, the graticule and bookmarks layers. Nothing at all in network mode, as what network mode says names the roads and the points beside them: first tried leaving only lines out, but network travel then said "Near" the stop it had just named. Road numbers and names starting "River" or "Canal" take "the" (words.name_after_at). The step's change check compares kind and feature, so "Near the M3" to "On the M3" is said. 19 December 2026, after CI failed on the River Itchen browser test: from At or On a feature to Near the same feature is not said, as it tells you nothing new and a river crossed is never spoken (ANN-2); the desktop test had been changed to expect "Near the River Itchen", the browser test had not.
* Why the cap (P6-T21c, tried on Louisville and Hampshire at 1, 2.5, 25 and 250 km): without it, at 25 km Louisville said "Near Louisville Terminal Subdivision" everywhere, as its few railways are all shown from 1,000 km. With it: downtown "Near the US 31W" at 1 km, "Near the I 64" at 25 km; south-west at 250 km "Near Louisville"; Hampshire open land at 25 km "Near the M3", at 250 km "Near Southampton"; Winchester at 25 km "On the River Itchen". Villages lose to rivers, railways and main roads at 25 km, as their layer stops at 25 km and those go to 250; rivers, railways and motorways tie at 250 km and the nearer wins. Left as the plan's rule for the PO to hear in the checklist. NEAR_SHARE 0.2 and ON_SHARE 0.1 kept as first set.
* P6-T21d, speed, England and World packs, desktop, this laptop with about 1 GB free: _at_on_near took 72 ms at 25 km at first, 30 ms of it Store._rows_within reading all 6.3 million boxes twice. _PackIndex.rows_within now keeps the short boxes (up to 0.05 degrees tall) in order of their 0.05 degree latitude band (a 16-bit radix sort, 350 ms once for England, at start-up; 4 bytes a feature), so a band is one slice; a band holding more than an eighth of the boxes uses the full look, which is already in order. Same rows, tested. _at_on_near then 25 ms at 1 km, 45 ms at 25 km. time_tap.py, median tap before and after: 25 km 79 and 119 ms, 10 km 40 and 78, 5 km 109 and 114, 2.5 km 50 and 83 (all under the 150 ms of PRF; the slowest about as before, 205 and 216 ms). The panel after the keys stop is quicker: 25 km 1,129 and 920 ms, 10 km 434 and 280, 5 km 321 and 206. time_nearby.py medians before and after, 800 by 600: 2.5 km 129 and 75 ms, 25 km 367 and 330, 250 km 112 and 89; 1600 by 900: 142 and 103, 292 and 268, 109 and 78. Browsers not timed: there is no browser tap tool; continuous integration's browser tests run the same core.
* P6-T22, P on a road: _position_on_road, in network mode on roads, railways and waterways, or outside it on the current feature when network_mode.entry finds you on it. The next junction each way by network_mode.ahead, named by _junction_words, its distance along the line and the direction straight to it; at a junction, "..., here." first and the next junction along the same road's links. Motorway junction numbers tested on made-up junctions, as test_network_motorways does: no test pack has numbered junctions.
* Tests: tests/mapcore/test_at_on_near.py (24, replacing test_near_town.py) and test_position_road.py (8). Changed for the new rule: test_crossed_passed (the step now says "Near the River Itchen"), test_panel_groups and test_tiers (the place after At, On or Near). Requirements: LOC-5 and INF-1 each gained an acceptance criterion. Glossary (P6-T20), user experience description 0.79, explanation.md ("At, On and Near" replaces "How TobyMap decides you are near a town"; "P on a road" new), release notes.
19 December 2026, afternoon: P6-T13e done, at the PO's word: Louisville built again and put in the PO's desktop packs folder. Not published.

* Built in 2 minutes 33 seconds: named-centres 2 seconds, write 2 minutes 6 seconds, checks 6 seconds; every other stage kept. 22.90 MB, sha256 7ccd6090...829679.
* named-centres' first real run on the planet file worked unchanged: 462 areas from relations, 32 named centres, 14 admin centres. Jefferson County: named centre "Jefferson" (38.1787, -85.6645) and admin centre Louisville (38.2542, -85.7594). Louisville the city: named centre Louisville, the same downtown point; no admin centre.
* Details for Jefferson County, from downtown: "Named centre: Jefferson, 12 kilometres south-east." and "Admin centre: Louisville, 190 metres north-west." Louisville: "Named centre: Louisville, 190 metres north-west." Louisville's own centre is its centroid, close to the county's named centre, 12 km from downtown, as the centroid is inside it; P at the county's named centre says "At the centre of Louisville."
* Areas whose centre is outside them: 294, every one with no named or admin centre, so none was put right by rule 2. By layer: 195 land use, 55 lakes (many ponds and two creeks mapped as water areas), 26 parks and public spaces, 10 schools and colleges, 4 cities (Crestwood, Hillview, Indian Hills, Watterson Park) and their 4 "Area with no neighbourhood" parts. Full list: louisville quality areas whose centre is outside them.csv in the output folder.
* The PO's old copy is kept beside the new one as louisville.pack.18dec-old in the desktop packs folder, which TobyMap does not open.

19 December 2026, later: the batch 1 checklist written, docs/checklists/phase-6-batch-1.md, with the words the core said with the rebuilt Louisville, World and England packs. One possible fault in it: 9.2, the quality report's "For 0, the named or admin centre..." reads awkwardly when the count is nothing. The PO's results go in docs/checklists/phase-6-batch-1-results.md.

19 December 2026, evening: the PO's batch 1 results read (docs/checklists/phase-6-batch-1-results.md): every step passed. Planned from them, in the plan's "Batch 1 results": P6-T13f ("the size of" after every fraction), P6-T13g (the quality report's section in plain words, with counts by layer and by distance outside), P6-T13h (explanation.md, "The centre of an area"), and DP330 (a last step for the centre rule: the nearest point inside). Checked first: Crestwood is one part with no holes, filling 59 percent of its convex hull, its centroid 58 metres outside; of the 294, 173 fill under half their hull and 263 are within 50 metres of the edge. Not a fault.

19 December 2026, late: P6-T13f, P6-T13g, P6-T13h and DP330 done.

* DP330 (PO: "Yes, move to the nearest point inside. Inside, not on the perimeter."): pack_write._nearest_inside, the nearest point of the largest part's inner buffer to the centroid, on the equal-area map; in by 25 metres, or a twentieth of the square root of the part's area for a small part, halved up to 6 times where the part is too thin, then a point on its surface. centre_from is now "nearest inside" or "nearest inside, outside too"; old packs' "neither" and "outside too" are still read. The record keeps "centroid" beside centre_from.
* Louisville built again (write 1 minute 27 seconds, checks 7 seconds; sha256 03d01649...d0db9f) and copied into the PO's packs folder, replacing the trial pack of the afternoon; louisville.pack.18dec-old is still there. All 294 centres checked inside their own area by Store.at. After Enter, P: "At the centre of Crestwood. Nearest edge 25 metres south-west."; "At the centre of Hillview. Nearest edge 25 metres north."
* Report: "Areas whose centroid is outside them: 294. None takes a named or admin centre; all 294 the nearest point inside." Centre to centroid: 225 within 50 metres, 60 from 50 to 200 metres, 9 from 200 metres to 1 kilometre (Hillview 896 metres, as it narrows near its centroid). The CSV file is now "areas whose centroid is outside them", with "metres from the centroid"; the old-named CSV removed from the output folder.
* P6-T13f: templates' reference ratios, fraction and fraction_least end "the size of".
* Glossary ("Centre (of an area)", new "Nearest point inside"), AD-21 (architecture 0.15), user experience description 0.78, pack-format.md, the data manager's guide.
* Tests: tests/mapcore and tests/mapdata, 3,740 passed.

Next:

1. Check continuous integration is green.
2. Part 4: the next batch, chosen with the PO. On 19 December the run for b44f218 (P6-T13e) passed; two runs each failed one different test that the commit did not touch: on the Mac runner, tests/desktop/test_window.py::test_tab_from_the_tabs_goes_straight_to_the_first_setting ("seek of closed file" in the Qt event loop, so probably something an earlier test left open), and in Chromium, tests/web/test_driving_page.py::test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting (a timing test). Both to be looked into if they fail again. The P6-T10 to P6-T12 runs failed on two test faults, fixed in a27e7a4: the browser pack manager tests pressed P (now position), and a desktop test expected Ctrl+Shift+P on the Mac runner, where it is Shift+Cmd+P.
   Also on the Mac runner, a different pack manager space test failed in two runs (the packs folder line read empty): the folder is filled in after the catalogue, so on a slow machine the line can still be empty. The two space tests now wait for the line, for up to 10 seconds.

19 December 2026: P6-T13a to P6-T13d done.

* The stage "named-centres" (mapdata/stages/named_centres.py), just before write in louisville, england, san-diego and world: for each area whose identifier is an OpenStreetMap relation, its first "label" and "admin_centre" node members, with name:en or name. Read from the planet file in its own process, by reading box, with the queries a[boundary] and a[place]; only the pack's own relations kept. Its GeoDesk part (relation members, their role, lon, lat and tags) is tested on a stand-in only: GeoDesk's member API is used as documented and has not yet run on the planet file. P6-T13e is its first real run.
* The test pack reads a sample file instead, tests/samples/named-centres.json (Hampshire with both, Kent with an admin centre and a nameless named centre), as the raw samples hold no relation members. Source sample-named-centres.
* The writing stage's rule (pack_write.centre_and_rule): the centroid of the largest part; if outside, the named centre, then the admin centre, each only if inside the area; else the centroid. The old "move it inside" (_inside_near) is gone. Each area whose centroid is outside is marked centre_from: named centre, admin centre, outside too, or neither. The pack keeps named_centre and admin_centre in the feature record (docs/developer/pack-format.md); no format number change yet, as the core does without them (format 6 is Part 2's).
* In the test pack 7 areas now keep a centroid outside them, all from coarse outlines: Natural Earth's Croatia, Haiti, Israel, Norway and Vietnam, and Fiji's Eastern region and Kadavu. Enter on them goes just outside, by the PO's rule.
* Details: "Named centre: Hampshire, 4.4 kilometres east." and "Admin centre: Winchester, 400 metres north-west.", after the width and height and the reference comparison; coordinates where there is no name; "here" within a metre.
* The quality report's new section, "Areas whose centre is outside them", with its CSV file; the short line counts those whose named or admin centre was used.
* AD-21 in the architecture (version 0.14).

19 December 2026: P6-T12 done: reference areas.

* Kept in Settings.reference_areas, saved with the settings as "reference_areas" ([{"id", "name", "km2"}]); a damaged entry is left out. Reset all settings keeps them, as it keeps bookmarks (decided by Claude Code: they are your own work, like bookmarks).
* Shift+R adds the area P is about (_position_area), so P and Shift+R always mean the same area.
* The comparison picks the reference area nearest in size by how many times one is the other (the log of the ratio). Its words are in templates.yaml, reference: the plan's list from a tenth to one and a half; "twice" for 2 (the plan said whole numbers; "twice" reads better than "2 times"); whole numbers above, rounded as distances are (14, 40, 120, 1,200); below a tenth, ordinals in words rounded to the ten and then the hundred ("a fiftieth", "an eighteenth", "a two hundredth", "a thousandth"), and "less than a thousandth of" below that. "Half" is "half of", and the larger ones end "the size of", so each reads as a sentence: "About 3 times the size of Hampshire."
* Keys: Shift+R everywhere; Ctrl+Shift+R on the desktop (Cmd+Shift+R on a Mac); Alt+Shift+R in browsers on Windows, Control+Shift+R in Mac browsers, as browsers reload on Ctrl+Shift+R (Cmd+Shift+R). Not tried whether a page can stop the reload: the safe choice was a key no browser uses. The key maps' guard on how many keys a derived key map lists went from 16 to 20.
* The dialog: kind "reference_areas", like the map views dialog: the core keeps a draft; reference.remove changes it and returns the list (Response.reference_areas); reference.apply keeps it; Cancel runs nothing. Desktop ReferenceAreasDialog, web openReferenceAreas. Tests: tests/mapcore/test_reference_areas.py (43), tests/desktop/test_reference_areas_desktop.py (5), and one browser test in tests/web/test_shell_page.py, passed in Chromium and Firefox on this laptop.

19 December 2026: P6-T11 done: Details' width and height, the line after the area line, from geodesy.box_size_m. Tests in tests/mapcore/test_width_height.py: a box at the equator, one at 60 to 62 north, Fiji's across the 180 degree line, and in Details Hampshire, Uganda, Norway, Fiji, Chukotka and in miles. Every test that reads Details still passes (13 files, 406 tests).

19 December 2026: P6-T10 done: P says where you are within an area.

* The command where.position, on P on the map, in the Orientation aids menu. Tests in tests/mapcore/test_position.py (not test_session.py, to keep that file to its own subjects).
* The area: the current feature when it is an area, otherwise the smallest area here (land in no parish left out, as Within does). The centre is centre_of, the one Enter goes to. Inside or outside is decided by Store.at, the exact test Space uses: Store.measure's own "inside" comes from the nearest part of the shape, which can be another pack tile's, and said "outside" at 51.3, -1.0 in Hampshire. Measure to (Shift+M) has the same quirk, so it can say "nearest point" where it should say "its border"; not changed here.
* "At the centre": within 2 percent of the larger of the area's width and height, and never more than 500 metres. Hampshire (86 km wide) gets 500 metres. To be tried on more sizes of area in the batch 1 checklist.
* The direction from the centre is always a compass direction, as it says where you are, not which way to go; the nearest edge's direction follows the relative directions setting, as Nearby's does.
* "the" before Ocean, Sea and Channel in names said after "of" (details.the_words): "the centre of the North Atlantic Ocean". It also changes the query builder's headings, such as "near the North Sea".
* Keys: the pack manager moved to Ctrl+Shift+P (Cmd+Shift+P on the Mac desktop). In browsers on Windows, Alt+Shift+P, as Firefox's private window is Ctrl+Shift+P and a page cannot stop it; on a Mac browser, Control+Shift+P, as Option+Shift+P types a character and Cmd+Shift+P is a private window in Firefox and Safari. Not tried in real browsers: chosen from the browsers' published key lists. The three first-start messages that said "press P" now say the key of the version in use.
* geodesy.box_size_m: a bounding box's width at its middle latitude and its height, for P now and Details' width and height (P6-T11).

19 December 2026: Part 1, batch 1 started. P6-T9 done: the five glossary words (Centre of an area, Named centre, Admin centre, Edge of an area, Reference area) are in docs/design/glossary.md under Places and shapes.
